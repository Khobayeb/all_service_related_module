from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError


class ServiceOrderCancelReportWizard(models.TransientModel):
    _name = "service.order.cancel.report.wizard"
    _description = "Service Order Cancel Report Wizard"


    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    cancel_by = fields.Many2many("res.users", string="Cancel By")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    branch_id = fields.Many2one('res.branch', string='Branch')
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)


    def action_print_excel_report(self):
        self.ensure_one()

        # Build dynamic WHERE clause based on wizard filters.
        # Business requirement: any service order whose state is 'cancel'
        # should appear in this report (regardless of repair status).
        where_clauses = [
            "fs.state = 'cancel'",
        ]
        params = []

        # Date range filter on cancellation date
        if self.date_from:
            where_clauses.append("stl.diagnosis_cancel_date_time::date >= %s")
            params.append(self.date_from)
        if self.date_to:
            where_clauses.append("stl.diagnosis_cancel_date_time::date <= %s")
            params.append(self.date_to)

        # Company filter
        if self.company_id:
            where_clauses.append("fs.company_id = %s")
            params.append(self.company_id.id)

        # Branch filter
        if self.branch_id:
            where_clauses.append("fs.branch_name = %s")
            params.append(self.branch_id.id)

        # Cancel by (Many2many Users) filter
        if self.cancel_by:
            where_clauses.append("stl.diagnosis_cancel_by in %s")
            params.append(tuple(self.cancel_by.ids))

        where_clause = " and ".join(where_clauses)

        # NOTE:
        # The select list is ordered to match the Excel headers in ``column_so_cancel``
        # (after the ``SL`` column). If you change either, keep them in sync.
        query = """
            select 
                rb.name as csc_name,                                      -- 1  CSC Name
                ou.name as department,                                    -- 2  Department
                ws.name as warranty_status,                               -- 3  Warranty Status
                fs.order_no as service_order_ref,                         -- 4  Service Order No.
                '' as sub_service_order_no,                               -- 5  Sub-Service Order no. (not tracked yet)
                fs.order_date as order_date,                              -- 6  Service Order Date
                pt.name as product,                                       -- 7  Product
                fs.imei_no AS serial_imei,                                -- 8  Serial/IMEI
                rs.repair_status as repair_status,                        -- 9  Repair Status
                stl.diagnosis_cancel_by_name as cancel_by,                -- 10 Cancel by
                stl.diagnosis_engineer_location_name as cancel_location,  -- 11 Cancel Location
                stl.diagnosis_cancel_date_time as cancel_date,            -- 12 Cancel Date
                '' as cancel_approval_status,                             -- 13 Cancel Approval Status (not tracked yet)
                stl.diagnosis_cancel_reason as major_cancel_reason,       -- 14 Major Cancel Reason
                '' as details_of_reason,                                  -- 15 Details of reasons (not tracked yet)
                '' as action_taken,                                       -- 16 Action Taken (not tracked yet)
                rs.repair_status as transfer_status,                      -- 17 Transfer Status
                regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_reported_problem, -- 18 Customer Reported Problem
                eo.engineer_observation as engineer_reported_problem,     -- 19 Engineer reported problem
                (stl.service_charge + stl.total_parts_bill) as total_bill_amount, -- 20 Total Bill Amount
                case                                                     -- 21 Diagnosis Charge Applicable (Yes/No)
                    when coalesce(stl.service_charge, 0) > 0 then 'Yes'
                    else 'No'
                end as diagnosis_charge_applicable,
                stl.service_charge as diagnosis_charge,                   -- 22 Diagnosis Charge
                cm.communication_media as customer_communication_media,   -- 23 Customer Communication media
                stl.person_name_who_communicate_with_customer as person_name_who_communicate_with_customer, -- 24 Person name who has communicated with customer
                '' as sell_exchange_offer,                                -- 25 Sell/Exchange offer (Yes/No) (not tracked yet)
                '' as sell_exchange_offer_accepted,                       -- 26 Sell/Exchange offer accepted by customer (not tracked yet)
                regexp_replace(fs.remark, '<[^>]*>', '', 'g') as remarks, -- 27 Remarks
                stl.repeated_time_in_last_30_days as repeated_times_in_30_days -- 28 Repeated Times in last 30 days
            from service_transaction_log stl
                left join field_service as fs on fs.id = stl.service_order_id
                left join warranty_status as ws on ws.id = fs.warranty_status
                left join product_product as pp on pp.id = fs.product_id
                left join product_template as pt on pt.id = pp.product_tmpl_id
                left join operating_unit as ou on ou.id = fs.departments
                left join res_branch as rb on rb.id = fs.branch_name
                left join res_branch as o_rb on o_rb.id = fs.origin_branch
                left join repair_status as rs on rs.id = fs.repair_status1
                left join communication_media cm on cm.id = fs.communication_media
                left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = stl.diagnosis_id
                left join possible_solution_lines as psl on psl.id = dsl.possible_solution
                left join parts_claim_order_line as pcol on pcol.origin = fs.order_no
                left join parts_claim_order as pco on pco.id = pcol.parts_claim_order_id
                left join engineer_observation as eo on eo.id = dsl.engineer_observation
            where {where_clause}
        """.format(where_clause=where_clause)

        self._cr.execute(query, tuple(params))
        result = self._cr.fetchall()

        if not result:
            raise UserError("No data found for the given date range.")

        report_name = 'Service Order Cancel Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        so_cancel = workbook.add_worksheet(report_name)
        so_cancel.merge_range('E1:K1', 'Service Order Cancel Report', wbf['header'])

        col = 0
        row = 5
        column_so_cancel = [
            ("SL", 5, 1, 0),
            ("CSC Name", 15, 1, 0),
            ("Department", 20, 1, 0),
            ("Warranty Status", 20, 1, 0),
            ("Service Order No.", 20, 1, 0),
            ("Sub-Service Order no.", 20, 1, 0),
            ("Service Order Date", 20, 1, 0),
            ("Product", 20, 1, 0),
            ("Serial/IMEI", 20, 1, 0),
            ("Repair Status", 20, 1, 0),
            ("Cancel by", 20, 1, 0),
            ("Cancel Location", 20, 1, 0),
            ("Cancel Date", 20, 1, 0),
            ("Cancel Approval Status", 20, 1, 0),
            ("Major Cancel Reason", 20, 1, 0),
            ("Details of reasons", 30, 1, 0),
            ("Action Taken", 20, 1, 0),
            ("Transfer Status", 20, 1, 0),
            ("Customer Reported Problem", 30, 1, 0),
            ("Engineer reported problem", 30, 1, 0),
            ("Total Bill Amount", 20, 1, 0),
            ("Diagnosis Charge Applicable (Yes/No)", 30, 1, 0),
            ("Diagnosis Charge", 20, 1, 0),
            ("Customer Communication media", 30, 1, 0),
            ("Person name who has communicated with customer", 35, 1, 0),
            ("Sell/Exchange offer (Yes/No)", 30, 1, 0),
            ("Sell/Exchange offer accepted by customer", 30, 1, 0),
            ("Remarks", 30, 1, 0),
            ("Repeated Times in last 30 days", 30, 1, 0),
        ]
        column_map_dict = dict()
        for column in column_so_cancel:
            column_name = column[0]
            column_width = column[1]
            row_add = column[2]
            column_add = column[3]
            so_cancel.set_column(col, col + column_add, column_width)
            column_map_dict[column_name] = col
            so_cancel.write(row, col, column_name, wbf['header_orange'])
            col += (1 + column_add)
        col += 1


        col = 0
        a = 1
        lang = self.env.lang or 'en_US'
        for values in result:
            row += 1
            so_cancel.write(row, col, a)
            for i in range(len(values)):
                if isinstance(values[i], datetime):
                    so_cancel.write(row, col + i + 1, values[i].strftime('%Y-%m-%d %H:%M:%S'))
                elif isinstance(values[i], dict):
                    cell_value = (
                            values[i].get(lang)
                            or values[i].get('en_US')
                            or next(iter(values[i].values()), '')
                    )
                    so_cancel.write(row, col + i + 1, cell_value)
                else:
                    so_cancel.write(row, col + i + 1, values[i])
                i += 1

        # a = 1
        # for value in result:
        #     row += 1
        #     so_cancel.write(row, col, a)
        #     so_cancel.write(row, col + 1, value[0])
        #     so_cancel.write(row, col + 2, value[1])
        #     so_cancel.write(row, col + 3, value[2].strftime('%Y-%m-%d %H:%M:%S'))
        #     so_cancel.write(row, col + 4, value[3])
        #     so_cancel.write(row, col + 5, value[4])
        #     so_cancel.write(row, col + 6, value[5])
        #     so_cancel.write(row, col + 7, value[6])
        #     so_cancel.write(row, col + 8, value[7])
        #     so_cancel.write(row, col + 9, value[8] if value[8] else 0)
        #     so_cancel.write(row, col + 10, value[9] if value[9] else 0)
        #     so_cancel.write(row, col + 11, value[10] if value[10] else 0)
        #     so_cancel.write(row, col + 12, value[16] if value[16] else 0)
        #     so_cancel.write(row, col + 13, value[11] if value[11] else 0)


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
