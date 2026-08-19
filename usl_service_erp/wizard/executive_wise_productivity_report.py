from datetime import timedelta
from itertools import count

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


class ExecutiveWiseProductivityReport(models.TransientModel):
    _name = 'executive.wise.productivity.report'
    _description = 'Executive Wise Productivity Report'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today())
    branch_id = fields.Many2one('res.branch', string="CSS Name",required = True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company.id,readonly=True)
    executive_id = fields.Many2many('res.users', string="Executive", domain = "[('id','in',default_executive_ids)]")
    default_executive_ids = fields.Many2many('res.users', compute = 'compute_default_executive_ids')


    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    @api.onchange('end_date','branch_id')
    def compute_default_executive_ids(self):
        for rec in self:
            users = self.env['res.users'].search([('groups_id', 'in', self.env.ref('usl_service_erp.group_so_executive').id)])
            rec.default_executive_ids = users.ids
            if self.branch_id:
                users = users.filtered(lambda x: self.branch_id in x.branch_ids)
                rec.default_executive_ids = users.ids


    def print_excel_report(self):
        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            company_id = rec.company_id.id
            branch_id = "1=1"
            if rec.branch_id:
                branch_id = "fs.branch_name = {}".format(rec.branch_id.id)
            dept_condition = "1=1"

            # if start_date:
            #     date_condition = "fs.order_date between '{}' and '{}' ".format(start_date, end_date)

            if rec.executive_id:
                executive_condition = "ru.id in {}".format(str(tuple(rec.executive_id.ids)).replace(',)', ')'))
            else:
                executive_condition = "ru.id in {}".format(str(tuple(rec.default_executive_ids.ids)).replace(',)', ')'))
            ewl_branch_id = '1=1'
            if self.branch_id:
                ewl_branch_id = "ewl.branch_id = {}".format(rec.branch_id.id)


            query = """select user_id,executive_name,sum(serial_received_capacity) as serial_received_capacity,sum(serial_delivery_capacity) as serial_delivery_capacity,
                    sum(non_serial_received_capacity) as non_serial_received_capacity,sum(non_serial_delivery_capacity) as non_serial_delivery_capacity,
                    sum(serial_receive_total) as serial_receive_total,sum(non_serial_receive_total) as non_serial_receive_total,
                    sum(serial_delivery_total) as serial_delivery_total,sum(non_serial_delivery_total) as non_serial_delivery_total 
                    
                    from (
                    SELECT 
                        ru.id as user_id,
                        rp.name as executive_name,
                        SUM(CASE WHEN pt.tracking = 'serial' THEN 1 ELSE 0 END) AS serial_receive_total,
                        SUM(CASE WHEN pt.tracking = 'none' THEN 1 ELSE 0 END) AS non_serial_receive_total,
                        0 AS serial_received_capacity,
                        0 AS serial_delivery_capacity,
                        0 AS non_serial_received_capacity,
                        0 AS non_serial_delivery_capacity,
                        0 as serial_delivery_total,
                        0 as non_serial_delivery_total
                        FROM res_users ru
                            LEFT JOIN res_partner rp ON rp.id = ru.partner_id
                            LEFT JOIN res_branch rb ON rb.id = ru.branch_id
                            LEFT JOIN service_transaction_log stl ON stl.receive_by = ru.id
                            LEFT JOIN field_service fs ON fs.id = stl.service_order_id
                            LEFT JOIN product_product pp ON pp.id = fs.product_id
                            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            WHERE fs.state = 'confirm'
                            AND DATE(stl.receive_date) BETWEEN '{}' AND '{}' 
                            AND  {} and {}
                        GROUP BY ru.id, rp.name
                        
                        union all
                        select ru.id,rp.name,0 as non_serial_receive_total, 0 as serial_receive_total,
                        ewl.serial_received_capacity, ewl.serial_delivery_capacity,ewl.non_serial_received_capacity,ewl.non_serial_delivery_capacity,
                        0 as serial_delivery_total, 0 as non_serial_delivery_total
                        
                        from executive_work_load ewl
                            left join res_users ru on ru.branch_id = ewl.branch_id  
                            left join res_partner rp on rp.id = ru.partner_id
                            where   {} and {}
                        group by ru.id,rp.name,ewl.serial_received_capacity, ewl.serial_delivery_capacity,ewl.non_serial_received_capacity,ewl.non_serial_delivery_capacity
                        
                        
                        union all
                        
                        SELECT 
                        ru.id as user_id,
                        rp.name as executive_name,
                        0 AS serial_receive_total,
                        0 AS non_serial_receive_total,
                        0 AS serial_received_capacity,
                        0 AS serial_delivery_capacity,
                        0 AS non_serial_received_capacity,
                        0 AS non_serial_delivery_capacity,
                        SUM(CASE WHEN pt.tracking = 'serial' THEN 1 ELSE 0 END) AS serial_delivery_total,
                        SUM(CASE WHEN pt.tracking = 'none' THEN 1 ELSE 0 END) AS non_serial_delivery_total	
                        FROM res_users ru
                            LEFT JOIN res_partner rp ON rp.id = ru.partner_id
                            LEFT JOIN res_branch rb ON rb.id = ru.branch_id
                            LEFT JOIN service_transaction_log stl ON stl.so_delivery_by = ru.id
                            LEFT JOIN field_service fs ON fs.id = stl.service_order_id
                            LEFT JOIN product_product pp ON pp.id = fs.product_id
                            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                            WHERE fs.state = 'confirm'
                            AND DATE(stl.so_delivery_date) BETWEEN '{}' AND '{}'
                            AND {} and {}
                        GROUP BY ru.id, rp.name
                        
                    ) as tt
                    group by user_id,executive_name""".format(start_date,end_date,executive_condition,branch_id,executive_condition,ewl_branch_id,
                                                              start_date,end_date,executive_condition,branch_id)

            self._cr.execute(query=query)
            result = self._cr.fetchall()

            if not result:
                raise UserError('No data found for the given date range.')

            report_name = 'Serial Wise Repeated Repair Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            executive_productivity = workbook.add_worksheet(report_name)
            executive_productivity.merge_range('E1:K1', 'Executive Wise Productivity Report ', wbf['header'])

            col = 0
            row = 3

            columns_executive_details = [
                ('SL', 5, 1, 0),
                ('Employee ID', 15, 1, 0),
                ('Executive Name', 25, 1, 0),
                ('CSC Name', 20, 1, 0),
                ('Attendance', 25, 1, 0),
                ('Working Hours', 15, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_executive_details:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                executive_productivity.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                executive_productivity.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            repeated_columns= [
                ('Serial Products Receive', 25, 1, 0),
                ('Serial Products Delivery', 25, 1, 0),
                ('Non-serial Products Receive', 25, 1, 0),
                ('Non-serial Products Delivery', 25, 1, 0),
            ]

            executive_productivity.merge_range('G3:J3', 'Daily Repair Capacity', wbf['header2'])
            executive_productivity.merge_range('K3:N3', 'Per hour utilization', wbf['header3'])
            executive_productivity.merge_range('O3:R3', 'Job Done', wbf['header4'])
            executive_productivity.merge_range('S3:V3', 'Utilized Hour', wbf['header5'])
            for i in range(4):
                col -= 1
                column_map_dict = dict()
                for column in repeated_columns:
                    column_name = column[0]
                    column_width = column[1]
                    row_add = column[2]
                    column_add = column[3]
                    executive_productivity.set_column(col, col + column_add, column_width)
                    column_map_dict[column_name] = col
                    executive_productivity.write(row, col, column_name, wbf['header_orange'])
                    col += (1 + column_add)
                col += 1
            col -= 1

            # Set column width before writing
            executive_productivity.set_column(col, col, 20)
            executive_productivity.set_column(col + 1, col + 1, 30)
            # Merge and write data
            executive_productivity.merge_range(row, col, row - 1, col, 'Total Utilized Hour', wbf['header6'])
            executive_productivity.merge_range(row, col + 1, row - 1, col + 1,'Average Productivity Utilization in %',wbf['header6'])

            row += 1
            col = 0
            count = 0
            eng_wise_working_hour = {}
            for productivity in result:
                user_rec = self.env['res.users'].search([('id', '=', productivity[0])])
                employee_attendance_rec = self.env['hr.attendance'].search(
                    [('employee_id', '=', user_rec.employee_id.id), ('date', '>=', start_date),('date', '<=', end_date), ('delay_status', 'in', ['P', 'L', 'LE', 'E'])])
                employee_attendance_count = len(employee_attendance_rec)
                working_hours = 0
                hour_per_day = 0
                if employee_attendance_rec and employee_attendance_rec.resource_calendar_ids:
                    working_hours = employee_attendance_count * employee_attendance_rec.resource_calendar_ids.hour_per_day
                    hour_per_day = employee_attendance_rec.resource_calendar_ids.hour_per_day
                    eng_wise_working_hour[productivity[0]] = working_hours
                count += 1

                executive_productivity.write(row, col, count, wbf['content']) # SL
                col += 1
                executive_productivity.write(row, col, user_rec.employee_id.employee_code, wbf['content']) # Employee ID
                col += 1
                executive_productivity.write(row, col, productivity[1], wbf['content']) # Executive Name
                col += 1
                executive_productivity.write(row, col, user_rec.branch_id.name, wbf['content']) # CSC
                col += 1
                executive_productivity.write(row, col, employee_attendance_count, wbf['content'])  # Attendance Count
                col += 1
                executive_productivity.write(row, col, working_hours, wbf['content'])
                col += 1

                # Daily Capacity
                executive_productivity.write(row, col, productivity[2], wbf['content'])  # Capacity S R
                col += 1
                executive_productivity.write(row, col, productivity[3], wbf['content'])  # C S D
                col += 1
                executive_productivity.write(row, col, productivity[4], wbf['content'])  # C NS R
                col += 1
                executive_productivity.write(row, col, productivity[5], wbf['content'])  # C NS D
                col += 1

                # Per Hour Utilization
                util1=productivity[2]/ hour_per_day if hour_per_day!=0 else 0
                executive_productivity.write(row, col, productivity[2]/ hour_per_day if hour_per_day!=0 else 0 , wbf['content'])  # Per Hour Utilization S R
                col += 1
                util2 = productivity[3]/hour_per_day if hour_per_day!=0 else 0
                executive_productivity.write(row, col, productivity[3]/hour_per_day if hour_per_day!=0 else 0 , wbf['content'])  # S D
                col += 1
                util3 = productivity[3] / hour_per_day if hour_per_day!=0 else 0
                executive_productivity.write(row, col, productivity[4]/hour_per_day if hour_per_day!=0 else 0 , wbf['content'])  # NS R
                col += 1
                util4 = productivity[5]/hour_per_day if hour_per_day!=0 else 0
                executive_productivity.write(row, col, productivity[5]/hour_per_day if hour_per_day!=0 else 0 , wbf['content'])  # NS D
                col += 1

                # Job Done
                executive_productivity.write(row, col, productivity[6], wbf['content'])  # Job Done(SO Complete) S R
                col+= 1
                executive_productivity.write(row, col, productivity[8], wbf['content'])  # S D
                col+= 1
                executive_productivity.write(row, col, productivity[7], wbf['content'])  # C S D
                col+= 1
                executive_productivity.write(row, col, productivity[9], wbf['content'])  # C S D
                col+= 1

                # Utilized Hour
                total_utilization_hour = 0
                executive_productivity.write(row, col, productivity[6]/util1 if util1 != 0 else 0, wbf['content'])
                total_utilization_hour += productivity[6]/util1 if util1 != 0 else 0
                col += 1
                executive_productivity.write(row, col, productivity[8]/util2 if util2 != 0 else 0, wbf['content'])
                total_utilization_hour += productivity[8]/util2 if util2 != 0 else 0
                col += 1

                executive_productivity.write(row, col, productivity[7]/util3 if util3 != 0 else 0, wbf['content'])
                total_utilization_hour += productivity[8] / util3 if util2 != 0 else 0
                col += 1

                executive_productivity.write(row, col, productivity[9]/util4 if util4 != 0 else 0, wbf['content'])
                total_utilization_hour += productivity[8] / util4 if util2 != 0 else 0
                col += 1

                executive_productivity.write(row, col, total_utilization_hour, wbf['content'])
                col += 1
                executive_productivity.write(row, col, total_utilization_hour/working_hours if total_utilization_hour!=0 else 0, wbf['content'])
                row += 1
                col=0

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
            'orange': '#F0B420',
            'red': '#FF0000',
            'yellow': '#F6FA03',
        }

        wbf = {}
        wbf['header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#B0BFB5', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['header2'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#25E4EA', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header2'].set_border()

        wbf['header3'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#F0B420', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header3'].set_border()
        wbf['header4'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#CAF020', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header4'].set_border()
        wbf['header5'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#4BC7D6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header5'].set_border()
        wbf['header6'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#AE4BD6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header6'].set_border()
        wbf['header7'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#DAF7A6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header7'].set_border()

        wbf['merge_content'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': '#FFFFFF', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()
        wbf['header2'].set_border()

        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#D7D1DA', 'font_color': '#000000',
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

