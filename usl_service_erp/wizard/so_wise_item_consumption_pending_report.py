from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError
from collections import defaultdict



class ServiceOrderConsumptionPendingReportWizard(models.TransientModel):
    _name = "so.consumption.pending.report"
    _description = "Service Order Wise Item Consumption Report Wizard"

    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    service_order_id = fields.Many2many('field.service', string='Service Order')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def _safe_write(self, sheet, row, col, value, *args):
        """Wrapper around xlsxwriter.write that normalizes values (esp. dicts)."""
        value = self._to_cell_value(value)
        sheet.write(row, col, value, *args)

    def _to_cell_value(self, value):
        """Normalize values for xlsxwriter (especially translated dicts)."""
        if isinstance(value, dict):
            # Try common translation dict pattern first
            return (
                value.get('en_US')
                or (value.get(next(iter(value))) if value else '')
                or str(value)
            )
        return value

    def action_print_excel_report(self):
        for rec in self:
            # Build dynamic WHERE clause based on wizard filters
            where_clauses = [
                "rs.is_closed = false",
                "ap.stock_availability >= (ap.quantity - ap.request_qty)",  # Check stock availability
                "ap.consume_qty = 0",
                "fs.state = 'confirm'",
            ]
            params = []

            # Date range filter on Service Order Date
            if rec.date_from:
                where_clauses.append("fs.order_date::date >= %s")
                params.append(rec.date_from)
            if rec.date_to:
                where_clauses.append("fs.order_date::date <= %s")
                params.append(rec.date_to)

            # Company filter
            if rec.company_id:
                where_clauses.append("fs.company_id = %s")
                params.append(rec.company_id.id)

            # Service Order filter
            if rec.service_order_id:
                where_clauses.append("fs.id in %s")
                params.append(tuple(rec.service_order_id.ids))

            where_clause = " and ".join(where_clauses)

            query = """select 
                        rb.name as csc_name,                                -- 0  CSC Name
                        ou.name as department,                              -- 1  Department
                        ws.name as warranty_status,                        -- 2  Warranty Status
                        fs.order_no as service_order_ref,                  -- 3  Service Order no.
                        fs.order_date as order_date,                       -- 4  Service Order Date
                        pt.name as product,                                -- 5  Product
                        fs.imei_no AS serial_imei,                         -- 6  Serial/IMEI
                        regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_reported_problem, -- 7 Customer reported Problem
                        psl.possible_solution as solution_type,            -- 8  Solution Type
                        rs.repair_status as repair_status,                 -- 9  Repair Status
                        pt_part.name as part_product,                      -- 10 Parts Name
                        ltl.pq_create_by as purchase_approval_raise_by,    -- 11 Purchase Approval Raised by
                        ltl.pq_create_date as purchase_approval_raised_date, -- 12 Purchase Approval Raised Date
                        ltl.pq_approve_by_name as purchase_approval_approve_by, -- 13 Purchase Approval Approved by
                        ltl.pq_approve_date as purchase_approval_approve_date,   -- 14 Purchase Approval Approved Date
                        stl.part_claim_order_number as part_claim_order_number,  -- 15 Part Claim/Order Number
                        ltl.pq_create_by as parts_order_requester,         -- 16 Parts order requester
                        pco.date as parts_claim_date,                      -- 17 Parts Order/Claim Date
                        alg.approve_date as parts_stock_in_date,           -- 18 Parts Stock in Date and time
                        alg.approve_date as parts_received_date,           -- 19 Parts Received Date
                        stl.price_quotation_sent_by_dept_date as price_quotation_sent_by_dept_date, -- 20 Price Quotation sent by Department Date
                        stl.customer_consent_date_time as customer_approval_date, -- 21 Customer Approval Date
                        o_rb.name as current_position,                     -- 22 Current Position
                        rs.repair_status as transfer_status,               -- 23 Transfer Status
                        regexp_replace(fs.remark, '<[^>]*>', '', 'g') as remarks -- 24 Remarks
                    
                    from service_transaction_log stl
                    left join field_service as fs on fs.id = stl.service_order_id
                    left join warranty_status as ws on ws.id = fs.warranty_status
                    left join product_product as pp on pp.id = fs.product_id
                    left join product_template as pt on pt.id = pp.product_tmpl_id
                    left join operating_unit as ou on ou.id = fs.departments
                    left join res_branch as rb on rb.id = fs.branch_name
                    left join res_branch as o_rb on o_rb.id = fs.origin_branch
                    left join repair_status as rs on rs.id = fs.repair_status1
                    -- left join diagnosis_repair as ds on ds.id = stl.diagnosis_id
                    -- left join diagnosis_line_log_rels dllr on dllr.service_transaction_log_id = stl.id 
                    left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = stl.diagnosis_id
                    left join add_part as ap on ap.symptom_id = dsl.symptoms and ap.diagnosis_id = dsl.diagnosis_repair
                    left join product_product pp_part on ap.part_id = pp_part.id
                    left join product_template as pt_part on pt_part.id = pp_part.product_tmpl_id
                    
                    left join possible_solution_lines as psl on psl.id = dsl.possible_solution
                    left join line_transaction_log ltl on ltl.transaction_id = ap.id and ltl.transaction_type = 'price_query'
                    
                    left join usl_purchase_requisition as upr on upr.part_line_id = ltl.transaction_id
                    -- purchase approval user and datetime
                    left join purchase_order as po on po.requisition_id = upr.id
                    left join approval_log as alg on alg.origin = po.name and alg.type='purchase'
                    
                    --part claim
                    left join parts_claim_order_line as pcol on pcol.origin = fs.order_no
                    left join parts_claim_order as pco on pco.id = pcol.parts_claim_order_id
                    -- left join approval_log as ap_for_parts on ap_for_parts.origin = pco.name
                    where {where_clause}
                    """.format(where_clause=where_clause)

            self._cr.execute(query=query, params=params)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'Service Order Wise Item Consumption Pending Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            consumption_pending = workbook.add_worksheet(report_name)
            consumption_pending.merge_range('E1:K1', 'Service Order Wise Item Consumption Pending Report', wbf['header'])

            col = 0
            row = 5


            columns_consumption_pending = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Department ', 20, 1, 0),
                ('Warranty Status', 20, 1, 0),
                ('Service Order no.', 20, 1, 0),
                ('Service Order Date', 20, 1, 0),
                ('Product', 20, 1, 0),
                ('Serial/IMEI', 20, 1, 0),
                ('Customer reported Problem', 30, 1, 0),
                ('Solution Type', 20, 1, 0),
                ('Repair Status', 20, 1, 0),
                ('Parts Name', 20, 1, 0),
                ('Purchase Approval Raised by', 20, 1, 0),
                ('Purchase Approval Raised Date', 20, 1, 0),
                ('Purchase Approval Approved by', 20, 1, 0),
                ('Purchase Approval Approved Date', 20, 1, 0),
                ('Part Claim/Order Number', 20, 1, 0),
                ('Parts order requester', 20, 1, 0),
                ('Parts Order/Claim Date', 35, 1, 0),
                ('Parts Stock in Date and time', 15, 1, 0),
                ('Parts Received Date', 15, 1, 0),
                ('Price Quotation sent by Department Date', 20, 1, 0),
                ('Customer Approval Date', 20, 1, 0),
                ('Transfer Status', 20, 1, 0),
                ('Current Position', 20, 1, 0),
                ('Remarks', 30, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_consumption_pending:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                consumption_pending.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                self._safe_write(consumption_pending, row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1


            col = 0
            a = 1

            grouped_data = defaultdict(list)
            for row_data in result:
                grouped_data[row_data[3]].append(row_data)
            row = 6
            # Write grouped data to Excel
            for key, group in grouped_data.items():
                start_row = row  # Keep track of the starting row for merging

                # Write the first row of the group
                first_row = group[0]
                 # Row number
                self._safe_write(consumption_pending, row, col + 1, first_row[0])  # CSC Name
                self._safe_write(consumption_pending, row, col + 2, first_row[1])  # Department
                self._safe_write(consumption_pending, row, col + 3, first_row[2])  # Warranty Status
                self._safe_write(consumption_pending, row, col + 4, first_row[3])  # Service Order no.
                # Service Order Date
                if first_row[4]:
                    self._safe_write(consumption_pending, row, col + 5, first_row[4].strftime('%Y-%m-%d %H:%M:%S'))
                else:
                    self._safe_write(consumption_pending, row, col + 5, '')
                self._safe_write(consumption_pending, row, col + 6, first_row[5])  # Product
                self._safe_write(consumption_pending, row, col + 7, first_row[6])  # Serial/IMEI
                self._safe_write(consumption_pending, row, col + 8, first_row[7])  # Customer reported Problem
                self._safe_write(consumption_pending, row, col + 10, first_row[9])  # Repair Status

                # Write the rest of the group's rows
                for data in group:
                    # consumption_pending.write(row, col + 5, data[4])
                    # consumption_pending.write(row, col + 6, data[5])
                    # consumption_pending.write(row, col + 7, data[6])
                    # consumption_pending.write(row, col + 8, data[7])
                    self._safe_write(consumption_pending, row, col, a)               # SL
                    self._safe_write(consumption_pending, row, col + 9, data[8])     # Solution Type
                    self._safe_write(consumption_pending, row, col + 11, data[10])   # Parts Name
                    self._safe_write(consumption_pending, row, col + 12, data[11])   # Purchase Approval Raised by
                    self._safe_write(consumption_pending, row, col + 13, data[12])   # Purchase Approval Raised Date
                    self._safe_write(consumption_pending, row, col + 14, data[13])   # Purchase Approval Approved by
                    self._safe_write(consumption_pending, row, col + 15, data[14])   # Purchase Approval Approved Date
                    self._safe_write(consumption_pending, row, col + 16, data[15])   # Part Claim/Order Number
                    self._safe_write(consumption_pending, row, col + 17, data[16])   # Parts order requester
                    self._safe_write(consumption_pending, row, col + 18, data[17])   # Parts Order/Claim Date
                    self._safe_write(consumption_pending, row, col + 19, data[18])   # Parts Stock in Date and time
                    self._safe_write(consumption_pending, row, col + 20, data[19])   # Parts Received Date
                    self._safe_write(consumption_pending, row, col + 21, data[20])   # Price Quotation sent by Department Date
                    self._safe_write(consumption_pending, row, col + 22, data[21])   # Customer Approval Date
                    self._safe_write(consumption_pending, row, col + 23, data[23])   # Transfer Status
                    self._safe_write(consumption_pending, row, col + 24, data[22])   # Current Position
                    self._safe_write(consumption_pending, row, col + 25, data[24])   # Remarks
                    # Continue for all columns...
                    row += 1
                    a += 1

                # Merge cells for value[3]
                if len(group) > 1:
                    consumption_pending.merge_range(
                        start_row, col + 1, row - 1, col + 1,
                        self._to_cell_value(first_row[0]),
                        wbf['merge_content'],
                    )  # CSC Name
                    consumption_pending.merge_range(
                        start_row, col + 2, row - 1, col + 2,
                        self._to_cell_value(first_row[1]),
                        wbf['merge_content'],
                    )  # Department
                    consumption_pending.merge_range(
                        start_row, col + 3, row - 1, col + 3,
                        self._to_cell_value(first_row[2]),
                        wbf['merge_content'],
                    )  # Warranty Status
                    consumption_pending.merge_range(
                        start_row, col + 4, row - 1, col + 4,
                        self._to_cell_value(first_row[3]),
                        wbf['merge_content'],
                    )  # Service Order no.
                    if first_row[4]:
                        date_val = first_row[4].strftime('%Y-%m-%d %H:%M:%S')
                    else:
                        date_val = ''
                    consumption_pending.merge_range(
                        start_row, col + 5, row - 1, col + 5,
                        date_val,
                        wbf['merge_content'],
                    )  # Service Order Date
                    consumption_pending.merge_range(
                        start_row, col + 6, row - 1, col + 6,
                        self._to_cell_value(first_row[5]),
                        wbf['merge_content'],
                    )  # Product
                    consumption_pending.merge_range(
                        start_row, col + 7, row - 1, col + 7,
                        self._to_cell_value(first_row[6]),
                        wbf['merge_content'],
                    )  # Serial/IMEI
                    consumption_pending.merge_range(
                        start_row, col + 8, row - 1, col + 8,
                        self._to_cell_value(first_row[7]),
                        wbf['merge_content'],
                    )  # Customer reported Problem
                    consumption_pending.merge_range(
                        start_row, col + 10, row - 1, col + 10,
                        self._to_cell_value(first_row[9]),
                        wbf['merge_content'],
                    )  # Repair Status


                # Increment counter
                # a += 1


            # for value in result:
            #     row += 1
            #     consumption_pending.write(row, col, a)
            #     consumption_pending.write(row, col + 1, value[0])
            #     consumption_pending.write(row, col + 2, value[1])
            #     consumption_pending.write(row, col + 3, value[2])
            #     consumption_pending.write(row, col + 4, value[3])
            #     consumption_pending.write(row, col + 5, value[4])
            #     consumption_pending.write(row, col + 6, value[5])
            #     consumption_pending.write(row, col + 7, value[6])
            #     consumption_pending.write(row, col + 8, value[7])
            #     consumption_pending.write(row, col + 9, value[8])
            #     consumption_pending.write(row, col + 10, value[9])
            #     consumption_pending.write(row, col + 11, value[10])
            #     consumption_pending.write(row, col + 12, value[11])
            #     consumption_pending.write(row, col + 13, value[12])
            #     consumption_pending.write(row, col + 14, value[13])
            #     consumption_pending.write(row, col + 15, value[14])
            #     consumption_pending.write(row, col + 16, value[15])
            #     consumption_pending.write(row, col + 17, value[16])
            #     consumption_pending.write(row, col + 18, value[17])
            #     consumption_pending.write(row, col + 19, value[18])
            #     consumption_pending.write(row, col + 20, value[19])
            #     consumption_pending.write(row, col + 21, value[20])
            #     consumption_pending.write(row, col + 22, value[21])
            #     consumption_pending.write(row, col + 23, value[22])
            #     consumption_pending.write(row, col + 24, value[23])
            #     consumption_pending.write(row, col + 25, value[24])
            #     a = a + 1

            workbook.close()
            out = base64.encodebytes(fp.getvalue())
            self.write({'datas': out, 'datas_fname': filename})
            fp.close()
            filename += '%2Exlsx'

            return {
                'type': 'ir.actions.act_url',
                'target': 'new',
                'url': 'web/content/?model=' + self._name + '&id=' + str(
                    self.id) + '&field=datas&download=true&filename=' + filename,
            }

    def add_workbook_format(self, workbook):
        colors = {
            'white_orange': '#FFFFDB',
            'orange': '#FFC300',
            'red': '#FF0000',
            'yellow': '#F6FA03',
        }

        wbf = {}
        wbf['header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['merge_content'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': '#FFFFFF', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()


        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['orange'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_orange'].set_border()

        wbf['header_yellow'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['yellow'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_yellow'].set_border()

        wbf['header_no'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header_no'].set_border()
        wbf['header_no'].set_align('vcenter')

        wbf['footer'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})

        wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
        wbf['content_datetime'].set_left()
        wbf['content_datetime'].set_right()

        wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
        wbf['content_date'].set_left()
        wbf['content_date'].set_right()

        wbf['title_doc'] = workbook.add_format({
            'bold': True,
            'align': 'center',
            # 'valign': 'vcenter',
            'font_size': 11,
            'font_name': 'Georgia',
        })

        wbf['company'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
        wbf['company'].set_font_size(11)

        wbf['content'] = workbook.add_format()
        wbf['content'].set_left()
        wbf['content'].set_right()

        wbf['content_float'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0.00', 'font_name': 'Georgia'})
        wbf['content_float'].set_right()
        wbf['content_float'].set_left()

        wbf['content_number'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0', 'font_name': 'Georgia'})
        wbf['content_number'].set_right()
        wbf['content_number'].set_left()

        wbf['content_percent'] = workbook.add_format(
            {'align': 'right', 'num_format': '0.00%', 'font_name': 'Georgia'})
        wbf['content_percent'].set_right()
        wbf['content_percent'].set_left()

        wbf['total_float'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float'].set_top()
        wbf['total_float'].set_bottom()
        wbf['total_float'].set_left()
        wbf['total_float'].set_right()

        wbf['total_number'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['white_orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number'].set_top()
        wbf['total_number'].set_bottom()
        wbf['total_number'].set_left()
        wbf['total_number'].set_right()

        wbf['total'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total'].set_left()
        wbf['total'].set_right()
        wbf['total'].set_top()
        wbf['total'].set_bottom()

        wbf['total_float_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_yellow'].set_top()
        wbf['total_float_yellow'].set_bottom()
        wbf['total_float_yellow'].set_left()
        wbf['total_float_yellow'].set_right()

        wbf['total_number_yellow'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['yellow'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_yellow'].set_top()
        wbf['total_number_yellow'].set_bottom()
        wbf['total_number_yellow'].set_left()
        wbf['total_number_yellow'].set_right()

        wbf['total_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_yellow'].set_left()
        wbf['total_yellow'].set_right()
        wbf['total_yellow'].set_top()
        wbf['total_yellow'].set_bottom()

        wbf['total_float_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_orange'].set_top()
        wbf['total_float_orange'].set_bottom()
        wbf['total_float_orange'].set_left()
        wbf['total_float_orange'].set_right()

        wbf['total_number_orange'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_orange'].set_top()
        wbf['total_number_orange'].set_bottom()
        wbf['total_number_orange'].set_left()
        wbf['total_number_orange'].set_right()

        wbf['total_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_orange'].set_left()
        wbf['total_orange'].set_right()
        wbf['total_orange'].set_top()
        wbf['total_orange'].set_bottom()

        wbf['header_detail_space'] = workbook.add_format({'font_name': 'Georgia'})
        wbf['header_detail_space'].set_left()
        wbf['header_detail_space'].set_right()
        wbf['header_detail_space'].set_top()
        wbf['header_detail_space'].set_bottom()

        wbf['header_detail'] = workbook.add_format({'bg_color': '#E0FFC2', 'font_name': 'Georgia'})
        wbf['header_detail'].set_left()
        wbf['header_detail'].set_right()
        wbf['header_detail'].set_top()
        wbf['header_detail'].set_bottom()

        return wbf, workbook
