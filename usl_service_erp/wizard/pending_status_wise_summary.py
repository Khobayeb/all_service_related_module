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

# access_pending_status_wise_summary,manage_pending_status_wise_summary,model_pending_status_wise_summary,base.group_user,1,1,1,1

class PendingStatusWisePendingSummary(models.TransientModel):
    _name = 'pending.status.wise.summary'
    _description = 'Pending Status Wise Summary Report'

    start_date = fields.Date(string="Start Date", required = True)
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today())
    department_id = fields.Many2many('operating.unit', string='Department')
    branch_id = fields.Many2one('res.branch', string="CSS Name")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company.id,readonly=True)
    repair_status_id = fields.Many2many('repair.status', string='Repair Status')


    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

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

            query = """
            """.format()
            self._cr.execute(query=query)
            result = self._cr.fetchall()

            report_name = 'Pending Status Wise Pending Summary Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            pending_summary = workbook.add_worksheet(report_name)
            pending_summary.merge_range('E1:K1', 'Pending Status Wise Pending Summary Report', wbf['header'])

            col = 0
            row = 3

            columns_executive_details = [
                ('SL', 5, 1, 0),
                ('Service Order', 25, 1, 0),
                ('Department', 25, 1, 0),
                ('Repair Status', 25, 1, 0),
                ('Pending Location', 20, 1, 0),
                ('CSC Name', 25, 1, 0),
                ('Customer Type', 25, 1, 0),
                ('Service Type', 25, 1, 0),
                ('Engineer Reported Problem', 25, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_executive_details:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                pending_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                pending_summary.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1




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

