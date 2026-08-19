from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class ServiceOrderTransferDetails(models.TransientModel):
    _name = 'service.order.transfer.details'
    _description = 'Service Order Transfer Details'

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self:self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)
    type = fields.Selection(
        [('all', 'All'), ('dept', 'Department Transfer'), ('branch', 'Branch Transfer')],
        string='Transfer Type', required=True, default='all')
    repair_status = fields.Many2one('repair.status')

    @api.onchange('type')
    def _onchange_type(self):
        if self.type:

            if self.type == 'dept':
                self.repair_status = self.env['repair.status'].sudo().search(
                    [('transection_type', '=',
                      self.env['transection.type'].sudo().search([('name', 'ilike', 'Transfer To Department%')],limit=1).id)],limit=1)

            if self.type == 'branch':
                self.repair_status = self.env['repair.status'].sudo().search(
                    [('transection_type', '=',
                      self.env['transection.type'].sudo().search([('name', 'ilike', 'Transfer To Branch%')],limit=1).id)],limit=1)

            if self.type == 'all':
                self.repair_status = False

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'branch_id': self.branch_id,
                'company_id': self.company_id,
                'department_id':self.department_id,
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

        query="""    
        select
            fs.order_no as service_order_no,
            pt.name as product,
            fs.imei_no as serial_number,
            ws.name as warranty_status,
            obr.name as csc_name,
            cbr.name as current_position,
            ptr.name as customer_name,
            ptr.mobile as customer_mobile_number,
            sp.state as transfer_status,
            rs.repair_status as transfer_type,
            sp.name as transfer_no,
            sp.date as transfer_date,
            CASE
                WHEN sp.destination_type = 40 THEN sbr.name
            END as from_branch,
            CASE
                WHEN sp.destination_type = 40 THEN dbr.name
            END as to_branch,
            CASE
                WHEN sp.destination_type = 43 THEN sd.name
            END as from_department,
            CASE
                WHEN sp.destination_type = 43 THEN dd.name
            END as to_department,
            
            rp.name as transfer_by,
            CASE
                WHEN sp.state = 'done' THEN trp.name
            END as received_by,
            sp.date_done as received_date,
            DATE_PART('day', sp.date_done - sp.date) as transfer_delay,
            obr.telephone_no as csc_contact_number,
            '' as csc_email_address,
            '' as csc_address,
            sp.remarks as remarks
            
            from stock_picking as sp
            
            LEFT JOIN stock_picking_type AS spt ON sp.picking_type_id = spt.id
            left join service_id as sid on sp.id = sid.stock_picking_id
            left join field_service as fs on fs.id = sid.field_service_id
            LEFT JOIN product_product AS pr ON pr.id = fs.product_id
            LEFT JOIN product_template AS pt ON pt.id = pr.product_tmpl_id
            LEFT JOIN warranty_status AS ws ON ws.id = fs.warranty_status
            LEFT JOIN res_branch AS cbr ON cbr.id = fs.branch_name
            LEFT JOIN res_branch AS obr ON obr.id = fs.so_created_branch
            LEFT JOIN res_branch AS sbr ON sbr.id = sp.branch_id
            LEFT JOIN res_branch AS dbr ON dbr.id = sp.transfer_to_branch
            LEFT JOIN res_partner AS ptr ON ptr.id = fs.customer_id
            LEFT JOIN res_partner AS trp ON trp.id = sp.partner_id
            LEFT JOIN operating_unit AS sd ON sd.id = sp.operating_unit_id
            LEFT JOIN operating_unit AS dd ON dd.id = sp.operating_unit_dest_id
            LEFT JOIN res_users ru ON sp.create_uid = ru.id
            LEFT JOIN res_partner rp ON ru.partner_id = rp.id
            left join repair_status rs on rs.id = sp.destination_type
            
            where sp.id in (select stock_picking_id from service_id)
            and spt.code = 'internal'
            and sp.date::DATE between '{}' and '{}'
            and {} and  {} and {}""".format(start_date.strftime(DATETIME_FORMAT),end_date.strftime(DATETIME_FORMAT),
                                            where_branch_id,where_company_id,where_department_id)

        if self.repair_status:
            query += " and sp.destination_type = {}".format(self.repair_status.id)

        query += " ORDER BY fs.order_no DESC, sp.id ASC"

        self._cr.execute(query=query)
        result = self._cr.fetchall()

        if not result:
            raise UserError("No data found for the given date range.")

        # Organize data by service_order_no
        grouped_result = {}
        for value in result:
            service_order_no = value[0]
            if service_order_no not in grouped_result:
                grouped_result[service_order_no] = []
            grouped_result[service_order_no].append(value)

        # Create Excel report
        report_name = 'Service Order Transfer Details Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', report_name, wbf['header'])

        # Adjust column widths for better readability
        worksheet.set_column('A:A', 5)
        worksheet.set_column('B:B', 20)
        worksheet.set_column('C:C', 25)
        worksheet.set_column('D:D', 20)
        worksheet.set_column('E:E', 15)
        worksheet.set_column('F:F', 20)
        worksheet.set_column('G:G', 20)
        worksheet.set_column('H:H', 20)
        worksheet.set_column('I:I', 18)
        worksheet.set_column('J:J', 15)
        worksheet.set_column('K:N', 25)
        worksheet.set_column('L:L', 30)
        worksheet.set_column('M:M', 25)
        worksheet.set_column('N:N', 20)
        worksheet.set_column('O:O', 20)
        worksheet.set_column('P:P', 15)
        worksheet.set_column('Q:Q', 15)
        worksheet.set_column('R:R', 15)
        worksheet.set_column('S:S', 15)
        worksheet.set_column('T:T', 25)
        worksheet.set_column('U:U', 15)
        worksheet.set_column('V:V', 20)
        worksheet.set_column('W:W', 20)
        worksheet.set_column('X:X', 20)
        worksheet.set_column('Y:Y', 30)

        # Set column widths (as before)
        col = 0
        row = 5
        # (The set_column logic remains unchanged)

        # Write headers
        headers = [
            "SL", "Service Order No.", "Product", "Serial number", "Warranty Status",
            "CSC Name", "Current Position", "Customer Name", "Customer Mobile Number",
            "Transfer Status", "Transfer Type", "Transfer No.", "Transfer Date", "From Branch",
            "To Branch", "From Department","To Department", "Transfer By", "Received By",
            "Received Date", "Transfer Delay", "CSC Contact Number", "CSC Email Address",
            "CSC Address", "Remarks"
        ]

        for i, header in enumerate(headers):
            worksheet.write(row, col + i, header, wbf['header_orange'])

        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})

        # Write grouped data
        row += 1
        for service_order_no, entries in grouped_result.items():
            header_format = wbf['header_orange']
            header_format.set_align('left')

            worksheet.merge_range(row, col, row, col + len(headers) - 1,
                                  f"Service Order: {service_order_no}", header_format)
            row += 1

            # Write the data for each service order
            a = 1
            for value in entries:
                worksheet.write(row, col, a)
                for i, val in enumerate(value):
                    try:
                        if isinstance(val, datetime):
                            worksheet.write_datetime(row, col + i + 1, val, date_format)
                        elif isinstance(val, str) and "<p><br></p>" in val:
                            worksheet.write(row, col + i + 1, "")
                        elif isinstance(val, dict):
                            # Write the 'name' key if present, else the string version
                            worksheet.write(row, col + i + 1, str(val.get('name', '')) if val else '')
                        elif val is None:
                            worksheet.write(row, col + i + 1, "")
                        elif isinstance(val, (int, float)):
                            worksheet.write(row, col + i + 1, val)
                        else:
                            worksheet.write(row, col + i + 1, str(val))
                    except Exception as e:
                        _logger.error(f"Error writing value {val} of type {type(val)} at position {i}: {e}")
                        worksheet.write(row, col + i + 1, "")
                row += 1
                a += 1

        # Close workbook and generate the file
        workbook.close()
        out = base64.b64encode(fp.getvalue())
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