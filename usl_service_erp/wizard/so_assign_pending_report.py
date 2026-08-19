from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError
import json


# 17 NO
class SoAssignPendingReport(models.TransientModel):
    _name = "so.assign.pending.report"
    _description = "Service Order Assign Pending Report"

    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    branch_id = fields.Many2one('res.branch', string='Branch')
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def action_print_excel_report(self):
        for rec in self:
            # Build dynamic WHERE clauses based on wizard filters so that
            # the Excel data always respects date/company/branch filters.
            where_clauses = [
                "rs.is_closed = false",
                "(aenr.res_users_id is not null or stl.qc_engineer_name is not null)",
                "fs.state = 'confirm'",
            ]

            # Date range filter based on Service Order date
            if rec.date_from and rec.date_to:
                where_clauses.append(
                    "fs.order_date::DATE between '%s' and '%s'"
                    % (
                        rec.date_from.strftime(DATE_FORMAT),
                        rec.date_to.strftime(DATE_FORMAT),
                    )
                )
            elif rec.date_from:
                where_clauses.append(
                    "fs.order_date::DATE >= '%s'" % rec.date_from.strftime(DATE_FORMAT)
                )
            elif rec.date_to:
                where_clauses.append(
                    "fs.order_date::DATE <= '%s'" % rec.date_to.strftime(DATE_FORMAT)
                )

            # Branch filter – use branch on Service Order
            if rec.branch_id:
                where_clauses.append("fs.branch_name = %d" % rec.branch_id.id)

            # Company filter – use company on Service Order
            if rec.company_id:
                where_clauses.append("fs.company_id = %d" % rec.company_id.id)

            where_sql = " AND ".join(where_clauses)

            # IMPORTANT:
            # 1) Column order below is aligned with `column_so_assign_pending`
            #    so that every header shows the correct data.
            # 2) Two delay columns are computed directly in SQL so they also
            #    map 1‑to‑1 with the Excel headers.
            query = f"""
                SELECT
                    rb.name AS csc_name,                                           -- 0  CSC Name
                    o_rb.name AS current_position,                                 -- 1  Current Position
                    ou.name AS department,                                         -- 2  Department Name
                    fs.order_no AS service_order_ref,                              -- 3  Service Order No.
                    fs.order_date AS order_date,                                   -- 4  Service Order Date
                    ws.name AS warranty_status,                                    -- 5  Warranty Status
                    pt.name AS product,                                            -- 6  Product
                    fs.imei_no AS serial_imei,                                     -- 7  Serial/IMEI
                    rp_customer.name AS customer_name,                             -- 8  Customer Name
                    rp_customer.phone AS customer_contact,                         -- 9  Customer Contact
                    rpc.name AS customer_type,                                     -- 10 Customer Type
                    fs.service_type AS service_type,                               -- 11 Service Type
                    regexp_replace(fs.remark, '<[^>]*>', '', 'g')
                        AS customer_reported_problem,                              -- 12 Customer Reported Problem
                    rs.repair_status AS transfer_status,                           -- 13 Transfer Status
                    rs.repair_status AS repair_status,                             -- 14 Repair Status
                    stl.csc_transfer_no AS csc_transfer_no,                        -- 15 CSC Transfer No.
                    stl.csc_transfer_by_name AS csc_transfer_by,                   -- 16 CSC Transfer By
                    stl.csc_transfer_date AS csc_transfer_date,                    -- 17 CSC Transfer Date
                    stl.ho_transfer_received_by_name AS ho_transfer_received_by,   -- 18 HO Transfer Received by
                    stl.ho_transfer_received_no AS ho_transfer_received_no,        -- 19 HO Transfer Received No.
                    stl.ho_transfer_received_date AS ho_transfer_received_date,    -- 20 HO Transfer Received Date
                    (stl.csc_transfer_date - fs.order_date) AS csc_transfer_delay, -- 21 CSC Transfer Delay
                    stl.ho_transfer_by_name AS ho_transfer_by,                     -- 22 HO Transfer By
                    stl.ho_transfer_no AS ho_transfer_no,                          -- 23 HO Transfer No.
                    stl.ho_transfer_date AS ho_transfer_date,                      -- 24 HO Transfer Date
                    stl.csc_transfer_received_by_name AS csc_transfer_received_by, -- 25 CSC Transfer Received by
                    stl.csc_transfer_received_no AS csc_transfer_received_no,      -- 26 CSC Transfer Received No.
                    stl.csc_transfer_received_date AS csc_transfer_received_date,  -- 27 CSC Transfer Received Date
                    (stl.ho_transfer_received_date - stl.ho_transfer_date)
                        AS ho_transfer_delay,                                      -- 28 HO Transfer Delay
                    ou.name AS department_name_again,                              -- 29 Department
                    stl.transfer_to_dept_date_time AS transfer_to_dept_date_time,  -- 30 Transfer to Dept DateTime
                    stl.transfer_received_by_dept_date_time
                        AS transfer_received_by_dept_date_time,                    -- 31 Transfer received by Dept DateTime
                    stl.transfer_received_from_dept_by_user_name
                        AS transfer_received_by_dept,                              -- 32 Transfer received by Dept
                    stl.transfer_from_dept_id_name AS transfer_from_dept_name,     -- 33 Transfer from Dept name
                    stl.transfer_from_dept_by_name AS transfer_from_dept_by_name,  -- 34 Transfer from Dept by
                    stl.transfer_from_dept_date_time
                        AS transfer_from_dept_date_time,                           -- 35 Transfer from Dept date/time
                    stl.transfer_to_dept_id_name AS transfer_to_dept_id_name,      -- 36 Transfer to Dept name
                    stl.transfer_received_from_dept_by_user_name
                        AS transfer_received_from_dept_by_name,                    -- 37 Transfer received from Dept by
                    stl.transfer_received_by_dept_date_time
                        AS transfer_received_from_dept_date_time,                  -- 38 Transfer received from Dept date/time
                    regexp_replace(fs.remark, '<[^>]*>', '', 'g') AS remarks       -- 39 Remarks

                FROM service_transaction_log stl
                LEFT JOIN field_service AS fs ON fs.id = stl.service_order_id
                LEFT JOIN warranty_status AS ws ON ws.id = fs.warranty_status
                LEFT JOIN product_product AS pp ON pp.id = fs.product_id
                LEFT JOIN product_template AS pt ON pt.id = pp.product_tmpl_id
                LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
                LEFT JOIN res_branch AS rb ON rb.id = fs.branch_name
                LEFT JOIN res_branch AS o_rb ON o_rb.id = fs.origin_branch
                LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
                LEFT JOIN res_partner AS rp_customer ON rp_customer.id = fs.customer_id
                LEFT JOIN res_partner_category rpc ON rpc.id = fs.customer_group
                LEFT JOIN assign_engineer_name_rels aenr
                    ON aenr.service_transaction_log_id = stl.id

                WHERE {where_sql}

                GROUP BY
                    rb.name,
                    o_rb.name,
                    ou.name,
                    fs.order_no,
                    fs.order_date,
                    ws.name,
                    pt.name,
                    fs.imei_no,
                    rp_customer.name,
                    rpc.name,
                    rp_customer.phone,
                    fs.service_type,
                    regexp_replace(fs.remark, '<[^>]*>', '', 'g'),
                    rs.repair_status,
                    stl.csc_transfer_by_name,
                    stl.csc_transfer_no,
                    stl.csc_transfer_date,
                    stl.ho_transfer_received_by_name,
                    stl.ho_transfer_received_no,
                    stl.ho_transfer_received_date,
                    stl.ho_transfer_by_name,
                    stl.ho_transfer_no,
                    stl.ho_transfer_date,
                    stl.csc_transfer_received_by_name,
                    stl.csc_transfer_received_no,
                    stl.csc_transfer_received_date,
                    stl.transfer_to_dept_date_time,
                    stl.transfer_received_by_dept_date_time,
                    stl.transfer_received_from_dept_by_user_name,
                    stl.transfer_from_dept_id_name,
                    stl.transfer_from_dept_by_name,
                    stl.transfer_from_dept_date_time,
                    stl.transfer_to_dept_id_name
            """

            self._cr.execute(query=query)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'Service Order Assign Pending Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            assign_pending = workbook.add_worksheet(report_name)
            assign_pending.merge_range('E1:K1', 'Service Order Assign Pending Report', wbf['header'])

            col = 0
            row = 5

            column_so_assign_pending = [
                ("SL", 5, 1, 0),
                ("CSC Name", 15, 1, 0),
                ("Current Position", 20, 1, 0),
                ("Department Name", 20, 1, 0),
                ("Service Order No.", 20, 1, 0),
                ("Service Order Date.", 20, 1, 0),
                ("Warranty Status", 20, 1, 0),
                ("Product", 20, 1, 0),
                ("Serial/IMEI", 20, 1, 0),
                ("Customer Name", 20, 1, 0),
                ("Customer Contact", 20, 1, 0),
                ("Customer Type", 20, 1, 0),
                ("Service Type", 20, 1, 0),
                ("Customer Reported Problem", 30, 1, 0),
                ("Transfer Status", 20, 1, 0),
                ("Repair Status", 20, 1, 0),
                ("CSC Transfer No.", 20, 1, 0),
                ("CSC Transfer By [Employee Name]", 25, 1, 0),
                ("CSC Transfer Date", 20, 1, 0),
                ("HO Transfer Received by [Employee Name]", 25, 1, 0),
                ("HO Transfer Received No.", 20, 1, 0),
                ("HO Transfer Received Date", 20, 1, 0),
                ("CSC Transfer Delay", 20, 1, 0),
                ("HO Transfer By [Employee Name]", 25, 1, 0),
                ("HO Transfer No.", 20, 1, 0),
                ("HO Transfer Date", 20, 1, 0),
                ("CSC Transfer Received by [Employee Name]", 25, 1, 0),
                ("CSC Transfer Received No.", 20, 1, 0),
                ("CSC Transfer Received Date", 20, 1, 0),
                ("HO Transfer Delay", 20, 1, 0),
                ("Department", 20, 1, 0),
                ("Transfer to Department Date and Time", 30, 1, 0),
                ("Transfer received by Department Date and time", 30, 1, 0),
                ("Transfer received by Department", 25, 1, 0),
                ("Transfer from department name", 25, 1, 0),
                ("Transfer from department by", 25, 1, 0),
                ("Transfer from department date and time", 30, 1, 0),
                ("Transfer to department name", 25, 1, 0),
                ("Transfer received from department by", 25, 1, 0),
                ("Transfer received from department date and time", 30, 1, 0),
                ("Remarks", 30, 1, 0),
            ]


            column_map_dict = dict()
            for column in column_so_assign_pending:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                assign_pending.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                assign_pending.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 0
            a = 1
            for values in result:
                row += 1
                assign_pending.write(row, col, a)
                i=0
                for i in range(len(values)):
                    cell_value = values[i]
                    if isinstance(cell_value, datetime):
                        assign_pending.write(row, col + i+1, cell_value.strftime('%Y-%m-%d %H:%M:%S'))
                    elif isinstance(cell_value, dict):
                        assign_pending.write(row, col + i+1, json.dumps(cell_value))
                    else:
                        assign_pending.write(row, col + i+1, cell_value)
                    i += 1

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
