from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
import logging
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class ServiceOrderTransferPending(models.TransientModel):
    _name = "service.order.transfer.pending"
    _description = "Service Order Transfer Pending"

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.today)
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'branch_id': self.branch_id,
                'company_id': self.company_id,
                'department_id': self.department_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        if branch_id:
            where_branch_id = " fs.so_created_branch in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " fs.company_id in %s" % str(tuple(company_id.ids)).replace(',)', ')')
        if department_id:
            where_department_id = " fs.departments in %s" % str(tuple(department_id.ids)).replace(',)', ')')

        query = """select
                fs.order_no as service_order_no,
                pt.name as product,
                fs.imei_no as serial_no,
                ws.name as warranty_status,
                obr.name as csc_name,                
                cbr.name as current_position,
                ou.name as department,
                ptr.name as customer_name,
                ptr.mobile as customer_mobile_number,  
                log.receive_date as receive_date,
                log.transfer_to_dept_date_time as transfer_to_dept_date_time,
                log.sent_to_qc_date_time as sent_to_qc_date_time,
                log.so_ready_to_delivery_date_time as ready_to_deliver_date_and_time,
                log.qc_sent_to_csc_date_time as sent_to_rma,
                log.csc_received_from_qc_date_time as rma_received_from_department,
                CASE 
                    WHEN obr.id != cbr.id and is_pending THEN 'Pending Transfer Receival'
					WHEN obr.id != cbr.id and not is_pending THEN 'Pending Transfer'
                END AS transfer_status
            
                from service_transaction_log as log
            
                left join field_service as fs on fs.id = log.service_order_id
                LEFT JOIN res_branch AS cbr ON cbr.id = fs.branch_name
                LEFT JOIN res_branch AS obr ON obr.id = fs.so_created_branch
                LEFT JOIN res_partner AS ptr ON ptr.id = fs.customer_id
                LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
                LEFT JOIN product_product AS pr ON pr.id = fs.product_id
                LEFT JOIN product_template AS pt ON pt.id = pr.product_tmpl_id
                LEFT JOIN warranty_status AS ws ON ws.id = fs.warranty_status
                
                WHERE obr.id != cbr.id
                
                AND fs.order_date::DATE between '{}' and '{}'
                AND {} and  {} and {}
                ORDER BY fs.order_no DESC""".format(start_date.strftime(DATETIME_FORMAT), end_date.strftime(DATETIME_FORMAT),
                                                where_branch_id,where_company_id,where_department_id)

        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        
        # Debug: Check the first result to identify problematic fields
        if result:
            first_row = result[0]
            for i, val in enumerate(first_row):
                if isinstance(val, dict):
                    _logger.warning(f"Field {i} contains dict: {val}")
                elif not isinstance(val, (str, int, float, type(None))):
                    _logger.warning(f"Field {i} has unexpected type {type(val)}: {val}")
        report_name = 'Service Order Transfer Pending'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Service Order Transfer Pending', wbf['header'])
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})
        col = 0
        row = 5
        worksheet.set_column(col, col, 5)
        worksheet.set_column(col + 1, col + 1, 30)
        worksheet.set_column(col + 2, col + 2, 30)
        worksheet.set_column(col + 3, col + 3, 30)
        worksheet.set_column(col + 4, col + 4, 30)
        worksheet.set_column(col + 5, col + 5, 30)
        worksheet.set_column(col + 6, col + 6, 30)
        worksheet.set_column(col + 7, col + 7, 30)
        worksheet.set_column(col + 8, col + 8, 30)
        worksheet.set_column(col + 9, col + 9, 30)
        worksheet.set_column(col + 10, col + 10, 30)
        worksheet.set_column(col + 11, col + 11, 30)
        worksheet.set_column(col + 12, col + 12, 30)
        worksheet.set_column(col + 13, col + 13, 30)
        worksheet.set_column(col + 14, col + 14, 30)
        worksheet.set_column(col + 15, col + 15, 30)
        worksheet.set_column(col + 16, col + 16, 30)
        worksheet.set_column(col + 17, col + 17, 30)
        worksheet.set_column(col + 18, col + 17, 30)
        worksheet.set_column(col + 19, col + 17, 30)
        worksheet.set_column(col + 20, col + 17, 30)
        worksheet.set_column(col + 21, col + 17, 30)
        worksheet.set_column(col + 22, col + 17, 30)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Service Order No.", wbf['header_orange'])
        worksheet.write(row, col + 2, "Product", wbf['header_orange'])
        worksheet.write(row, col + 3, "Serial number", wbf['header_orange'])
        worksheet.write(row, col + 4, "Warranty Status", wbf['header_orange'])
        worksheet.write(row, col + 5, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Current Position", wbf['header_orange'])
        worksheet.write(row, col + 7, "Department", wbf['header_orange'])
        worksheet.write(row, col + 8, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 9, "Customer Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 10, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 11, "Transfer to Department Date", wbf['header_orange'])
        worksheet.write(row, col + 12, "Sent to QC Date", wbf['header_orange'])
        worksheet.write(row, col + 13, "Ready to Deliver Date", wbf['header_orange'])
        worksheet.write(row, col + 14, "Sent to RMA Date", wbf['header_orange'])
        worksheet.write(row, col + 15, "RMA Received from Department Date", wbf['header_orange'])
        worksheet.write(row, col + 16, "Transfer Status", wbf['header_orange'])
        worksheet.write(row, col + 17, "Will be transfer to CSC", wbf['header_orange'])
        worksheet.write(row, col + 18, "Transferred received from CSC date and time", wbf['header_orange'])
        worksheet.write(row, col + 19, "From CSC", wbf['header_orange'])
        worksheet.write(row, col + 20, "Transfer to department Name", wbf['header_orange'])
        worksheet.write(row, col + 21, "Transfer to department date and time", wbf['header_orange'])
        worksheet.write(row, col + 22, "Remarks ", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            
            # Helper function to safely convert values to string
            def safe_str(val):
                if val is None:
                    return ''
                elif isinstance(val, dict):
                    # Handle translation dictionaries (like {'en_US': 'Product Name'})
                    if len(val) == 1 and isinstance(list(val.keys())[0], str):
                        return str(list(val.values())[0])
                    # Try to get a meaningful string from dict
                    elif 'name' in val:
                        return str(val['name'])
                    elif 'display_name' in val:
                        return str(val['display_name'])
                    else:
                        return str(val)
                elif isinstance(val, (list, tuple)):
                    return str(val)
                else:
                    return str(val)
            
            worksheet.write(row, col + 1, safe_str(value[0]))
            worksheet.write(row, col + 2, safe_str(value[1]))
            worksheet.write(row, col + 3, safe_str(value[2]))
            worksheet.write(row, col + 4, safe_str(value[3]))
            worksheet.write(row, col + 5, safe_str(value[4]))
            worksheet.write(row, col + 6, safe_str(value[5]))
            worksheet.write(row, col + 7, safe_str(value[6]))
            worksheet.write(row, col + 8, safe_str(value[7]))
            worksheet.write(row, col + 9, safe_str(value[8]))
            
            # Handle date fields with proper formatting
            try:
                if value[9] and isinstance(value[9], (str, type(None))):
                    worksheet.write(row, col + 10, value[9] if value[9] else '', date_format)
                else:
                    worksheet.write(row, col + 10, safe_str(value[9]))
            except:
                worksheet.write(row, col + 10, safe_str(value[9]))
                
            try:
                if value[10] and isinstance(value[10], (str, type(None))):
                    worksheet.write(row, col + 11, value[10] if value[10] else '', date_format)
                else:
                    worksheet.write(row, col + 11, safe_str(value[10]))
            except:
                worksheet.write(row, col + 11, safe_str(value[10]))
                
            try:
                if value[11] and isinstance(value[11], (str, type(None))):
                    worksheet.write(row, col + 12, value[11] if value[11] else '', date_format)
                else:
                    worksheet.write(row, col + 12, safe_str(value[11]))
            except:
                worksheet.write(row, col + 12, safe_str(value[11]))
                
            try:
                if value[12] and isinstance(value[12], (str, type(None))):
                    worksheet.write(row, col + 13, value[12] if value[12] else '', date_format)
                else:
                    worksheet.write(row, col + 13, safe_str(value[12]))
            except:
                worksheet.write(row, col + 13, safe_str(value[12]))
                
            try:
                if value[13] and isinstance(value[13], (str, type(None))):
                    worksheet.write(row, col + 14, value[13] if value[13] else '', date_format)
                else:
                    worksheet.write(row, col + 14, safe_str(value[13]))
            except:
                worksheet.write(row, col + 14, safe_str(value[13]))
                
            try:
                if value[14] and isinstance(value[14], (str, type(None))):
                    worksheet.write(row, col + 15, value[14] if value[14] else '', date_format)
                else:
                    worksheet.write(row, col + 15, safe_str(value[14]))
            except:
                worksheet.write(row, col + 15, safe_str(value[14]))
                
            worksheet.write(row, col + 16, safe_str(value[15]))
            worksheet.write(row, col + 17, '')
            worksheet.write(row, col + 18, '')
            worksheet.write(row, col + 19, '')
            worksheet.write(row, col + 20, '')
            worksheet.write(row, col + 21, '')
            worksheet.write(row, col + 22, '')
            a = a + 1

        workbook.close()
        out = base64.encodebytes(fp.getvalue())
        self.write({'datas': out, 'datas_fname': filename})
        fp.close()
        filename += '%2Exlsx'

        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': f'web/content/?model={self._name}&id={self.id}&field=datas&download=true&filename={filename}',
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
