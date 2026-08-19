from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError

# 18 Number
class ServiceOrderHistoryReportWizard(models.TransientModel):
    _name = "service.order.history.report"
    _description = "Service Order History Report Wizard"


    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    service_order_no = fields.Many2one('field.service', string='Service Order', required=True)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)


    def action_print_excel_report(self):


        report_name = 'Service Order History Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Service Order History Report', wbf['header'])

        col = 0
        row = 5

        worksheet.set_column(col, col, 5)
        worksheet.set_column(col + 1, col + 1, 20)
        worksheet.set_column(col + 2, col + 2, 15)
        worksheet.set_column(col + 3, col + 3, 20)
        worksheet.set_column(col + 4, col + 4, 15)
        worksheet.set_column(col + 5, col + 5, 20)
        worksheet.set_column(col + 6, col + 6, 20)
        worksheet.set_column(col + 7, col + 7, 15)
        worksheet.set_column(col + 8, col + 8, 15)
        worksheet.set_column(col + 9, col + 9, 20)
        worksheet.set_column(col + 10, col + 10, 25)
        worksheet.set_column(col + 11, col + 11, 25)
        worksheet.set_column(col + 12, col + 12, 20)
        worksheet.set_column(col + 13, col + 13, 25)
        worksheet.set_column(col + 14, col + 14, 15)
        worksheet.set_column(col + 15, col + 15, 20)
        worksheet.set_column(col + 16, col + 16, 20)
        worksheet.set_column(col + 17, col + 17, 25)
        worksheet.set_column(col + 18, col + 18, 25)
        worksheet.set_column(col + 19, col + 19, 25)
        worksheet.set_column(col + 20, col + 20, 25)
        worksheet.set_column(col + 21, col + 21, 25)
        worksheet.set_column(col + 22, col + 22, 25)
        worksheet.set_column(col + 23, col + 23, 25)
        worksheet.set_column(col + 24, col + 24, 25)
        worksheet.set_column(col + 25, col + 25, 25)
        worksheet.set_column(col + 26, col + 26, 25)
        worksheet.set_column(col + 27, col + 27, 25)
        worksheet.set_column(col + 28, col + 28, 25)
        worksheet.set_column(col + 29, col + 29, 25)
        worksheet.set_column(col + 30, col + 30, 25)
        worksheet.set_column(col + 31, col + 31, 25)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Order Number", wbf['header_orange'])
        worksheet.write(row, col + 2, "Order Date", wbf['header_orange'])
        worksheet.write(row, col + 3, "Service Type", wbf['header_orange'])
        worksheet.write(row, col + 4, "IMEI NO.", wbf['header_orange'])
        worksheet.write(row, col + 5, "Service Type", wbf['header_orange'])
        worksheet.write(row, col + 6, "Branch Name", wbf['header_orange'])
        worksheet.write(row, col + 7, "Department", wbf['header_orange'])
        worksheet.write(row, col + 8, "Warranty Status", wbf['header_orange'])
        worksheet.write(row, col + 9, "Warranty Void Reason", wbf['header_orange'])
        worksheet.write(row, col + 10, "POP Date", wbf['header_orange'])
        worksheet.write(row, col + 11, "Severity", wbf['header_orange'])
        worksheet.write(row, col + 12, "Priority", wbf['header_orange'])
        worksheet.write(row, col + 13, "Physical Condition", wbf['header_orange'])
        worksheet.write(row, col + 14, "Expected Delivery Date", wbf['header_orange'])
        worksheet.write(row, col + 15, "Box No", wbf['header_orange'])
        worksheet.write(row, col + 16, "Communication Media", wbf['header_orange'])
        worksheet.write(row, col + 17, "AMC NO", wbf['header_orange'])
        worksheet.write(row, col + 18, "QMS No", wbf['header_orange'])
        worksheet.write(row, col + 19, "Visitor Name", wbf['header_orange'])
        worksheet.write(row, col + 20, "Visitor Phone", wbf['header_orange'])
        worksheet.write(row, col + 21, "QMS Create Date", wbf['header_orange'])
        worksheet.write(row, col + 22, "Invoice No", wbf['header_orange'])
        worksheet.write(row, col + 23, "Corporate/Dealer", wbf['header_orange'])
        worksheet.write(row, col + 24, "Customer", wbf['header_orange'])
        worksheet.write(row, col + 25, "Phone", wbf['header_orange'])
        worksheet.write(row, col + 26, "Product Category", wbf['header_orange'])
        worksheet.write(row, col + 27, "Product", wbf['header_orange'])
        worksheet.write(row, col + 28, "Email", wbf['header_orange'])
        worksheet.write(row, col + 29, "Warranty Expiry Date(L)", wbf['header_orange'])
        worksheet.write(row, col + 30, "Warranty Expiry Date(P)", wbf['header_orange'])
        worksheet.write(row, col + 31, "Guarantee Expiry Date", wbf['header_orange'])

        # a = 1
        # for value in result:
        #     row += 1
        #     worksheet.write(row, col, a)
        #     worksheet.write(row, col + 1, value[0])
        #     worksheet.write(row, col + 2, value[1])
        #     worksheet.write(row, col + 3, value[2].strftime('%Y-%m-%d %H:%M:%S'))
        #     worksheet.write(row, col + 4, value[3])
        #     worksheet.write(row, col + 5, value[4])
        #     worksheet.write(row, col + 6, value[5])
        #     worksheet.write(row, col + 7, value[6])
        #     worksheet.write(row, col + 8, value[7])
        #     worksheet.write(row, col + 9, value[8] if value[8] else 0)
        #     worksheet.write(row, col + 10, value[9] if value[9] else 0)
        #     worksheet.write(row, col + 11, value[10] if value[10] else 0)
        #     worksheet.write(row, col + 12, value[16] if value[16] else 0)
        #     worksheet.write(row, col + 13, value[11] if value[11] else 0)
        #     # worksheet.write(row, col+14, value[12])
        #     if value[12]:
        #         tat_total_seconds = value[12].total_seconds()  # Total seconds of TAT
        #         days = tat_total_seconds // 86400  # Calculate full days
        #
        #         # Format the TAT as "XX days HH:MM:SS"
        #         tat_str = f"{int(days)} days"
        #     else:
        #         tat_str = "0 days "  # Default if no TAT value
        #
        #     worksheet.write(row, col + 14, tat_str)
        #     worksheet.write(row, col + 15, value[13])
        #     worksheet.write(row, col + 16, value[14])
        #     worksheet.write(row, col + 17, value[15])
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
