# -*- coding: utf-8 -*-

from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError


class ServiceOrderTransferReceive(models.TransientModel):
    _name = "service.order.transfer.receive"
    _description = "Service Order Transfer Receive"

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

        # Build WHERE conditions for filters
        where_conditions = ["sp.service_order_ref  ilike 'SO%'", "sp.scheduled_date::DATE between '{}' and '{}'".format(
            start_date.strftime(DATETIME_FORMAT), end_date.strftime(DATETIME_FORMAT))]
        
        if branch_id:
            where_conditions.append("sp.branch_id = {}".format(branch_id.id))
        if company_id:
            where_conditions.append("sp.company_id = {}".format(company_id.id))
        if department_id:
            where_conditions.append("sp.operating_unit_id = {}".format(department_id.id))
        
        where_clause = " and ".join(where_conditions)
        
        query = """select 
        sp.service_order_ref as service_order,
        rb.name as csc,
	sp.scheduled_date as receive_date,
	rpr.name as received_by,
	pt.name as item_name,
	rpr.city as customer_city,
	rcs.name as customer_state,
	rpc.name as customer_name,
	rc.name as customer_country,
	rur.login as customer_email,
	pb.name as brand,
	pc.name as category,
	sm.product_uom_qty as receive_qty,
	sq.quantity as branch_current_stock,
	sq.reserved_quantity as branch_freezeup_stock,
	sum(sqho.quantity) as total_ho_quanity,
	sum(sqt.quantity) as total_company_quantity,
	(CURRENT_DATE - sp.scheduled_date)	as tat,
	spp.state as requisition_state,
	rpre.name as requision_by ,
	sp.remark as remarks

from stock_picking sp 
left join stock_move sm ON sm.picking_id = sp.id
left join product_product pp ON pp.id = sm.product_id
left join product_template pt ON pt.id = pp.product_tmpl_id 
left join stock_quant sq ON sq.product_id = sm.product_id and sq.location_id = sp.delivery_location
left join stock_quant sqt ON sqt.product_id = sm.product_id and sqt.company_id=sp.company_id
left join stock_picking spp ON spp.requisition_no = sp.name and spp.is_request_requisition = true
left join (	select * from stock_quant where location_id in (
select lot_stock_id from stock_warehouse where company_id=1 and branch_id=1 and operating_unit_id is null and is_warranty_warehouse='True'
	)
) sqho on sqho.product_id = sm.product_id
left join res_branch rb ON rb.id = sp.branch_id
left join res_users rur ON rur.id = sp.create_uid
left join res_partner rpr ON rpr.id = rur.partner_id
left join res_partner rpc ON rpc.id = sp.partner_id
left join product_brand pb ON pb.id = pt.brand_id
left join product_category pc ON pc.id = pt.categ_id
left join res_partner rpre on rpre.id = spp.partner_id
left join res_country rc on rc.id = rpr.country_id
left join res_country_state rcs on rcs.id = rpr.state_id
	where {}

group by 
    sp.service_order_ref,
    rb.name,
	sp.scheduled_date,
	rpr.name ,
	rpc.name,
	pt.name,
	rur.login,
	pb.name,
	pc.name,
	sm.product_uom_qty,
	sq.quantity,
	sq.reserved_quantity,
	spp.state,
	rpre.name,
	sp.remark,rpr.city,rcs.name,rc.name""".format(where_clause)
        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'Service Order Transfer Receive'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Service Order Transfer Receive', wbf['header'])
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
        worksheet.set_column(col + 18, col + 17, 25)
        worksheet.set_column(col + 19, col + 17, 25)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Service Order No.", wbf['header_orange'])
        worksheet.write(row, col + 2, "Serivice Order Date", wbf['header_orange'])
        worksheet.write(row, col + 3, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 4, "Current Position", wbf['header_orange'])
        worksheet.write(row, col + 5, "Department", wbf['header_orange'])
        worksheet.write(row, col + 6, "Products", wbf['header_orange'])
        worksheet.write(row, col + 7, "Serial No.", wbf['header_orange'])
        worksheet.write(row, col + 8, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 9, "Customer Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 10, "Ready to Deliver Date and time", wbf['header_orange'])
        worksheet.write(row, col + 11, "Sent to RMA Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 12, "RMA Received from Department Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 13, "Transfer Status", wbf['header_orange'])
        worksheet.write(row, col + 14, "Will be transfer to CSC", wbf['header_orange'])
        worksheet.write(row, col + 15, "Transferred received from CSC date and time", wbf['header_orange'])
        worksheet.write(row, col + 16, "From CSC", wbf['header_orange'])
        worksheet.write(row, col + 17, "Transfer to department Name", wbf['header_orange'])
        worksheet.write(row, col + 18, "Transfer to department date and time", wbf['header_orange'])
        worksheet.write(row, col + 19, "Remarks ", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1

            # Helper function to safely convert values to strings
            def safe_value(val):
                if val is None:
                    return ''
                elif isinstance(val, dict):
                    # Try to get 'en_US' or the first value
                    return val.get('en_US') or next(iter(val.values()), '')
                else:
                    return str(val)

            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, safe_value(value[0]))
            # Handle date formatting safely
            try:
                if value[2] and hasattr(value[2], 'strftime'):
                    date_str = value[2].strftime('%Y-%m-%d %H:%M:%S')
                else:
                    date_str = safe_value(value[2])
            except:
                date_str = safe_value(value[2])
            worksheet.write(row, col + 2, date_str)
            worksheet.write(row, col + 3, safe_value(value[1]))
            worksheet.write(row, col + 4, safe_value(value[3]))
            worksheet.write(row, col + 5, '')

            # Safely concatenate customer location fields, handling None values
            customer_city = safe_value(value[5])
            customer_state = safe_value(value[6])
            customer_country = safe_value(value[7])
            customer_location = ','.join(filter(None, [customer_city, customer_state, customer_country]))
            # worksheet.write(row, col + 6, customer_location)
            worksheet.write(row, col + 6, safe_value(value[4]))
            worksheet.write(row, col + 7, safe_value(value[8]))
            worksheet.write(row, col + 8, safe_value(value[7]))
            worksheet.write(row, col + 9, safe_value(value[10]))
            worksheet.write(row, col + 10, safe_value(value[11]))

            # Handle numeric fields safely
            try:
                receive_qty = float(value[12]) if value[12] is not None else 0.0
            except (TypeError, ValueError):
                receive_qty = 0.0
            worksheet.write(row, col + 11, receive_qty)

            try:
                branch_stock = float(value[13]) if value[13] is not None else 0.0
            except (TypeError, ValueError):
                branch_stock = 0.0
            worksheet.write(row, col + 12, branch_stock)

            try:
                freeze_stock = float(value[14]) if value[14] is not None else 0.0
            except (TypeError, ValueError):
                freeze_stock = 0.0
            worksheet.write(row, col + 13, freeze_stock)

            # Handle TAT calculation safely
            try:
                if value[17] and hasattr(value[17], 'total_seconds'):
                    tat_total_seconds = value[17].total_seconds()  # Total seconds of TAT
                    days = tat_total_seconds // 86400  # Calculate full days
                    tat_str = f"{int(days)} days"
                else:
                    tat_str = "0 days"
            except:
                tat_str = "0 days"

            worksheet.write(row, col + 14, safe_value(value[15]))
            worksheet.write(row, col + 15, safe_value(value[16]))
            worksheet.write(row, col + 16, tat_str)
            worksheet.write(row, col + 17, safe_value(value[18]))
            worksheet.write(row, col + 18, safe_value(value[19]))
            worksheet.write(row, col + 19, safe_value(value[20]))
            a = a + 1

        workbook.close()
        out = base64.encodebytes(fp.getvalue())
        self.write({'datas': out, 'datas_fname': filename})
        fp.close()
        filename += '%2Exlsx'

        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': 'web/content/?model=' + str(self._name) + '&id=' + str(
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
