# -*- coding: utf-8 -*-
from xlsxwriter import workbook

from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from dateutil import relativedelta
from datetime import datetime
from odoo.exceptions import UserError


class NonSerialReceiveReport(models.TransientModel):
    _name = "non.serial.receive.report"
    _description = "Non Serial Receive Report"

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.today)
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")

    # Optional filters
    partner_id = fields.Many2one('res.partner', string="Customer")
    customer_type = fields.Many2one('res.partner.category', string="Customer Type")
    brand_id = fields.Many2one('product.brand', string="Brand")
    product_id = fields.Many2one('product.product', string="Product")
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
                'partner_id': self.partner_id,
                'customer_type': self.customer_type,
                'brand_id': self.brand_id,
                'product_id': self.product_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        partner_id = data['form']['partner_id']
        customer_type = data['form']['customer_type']
        brand_id = data['form']['brand_id']
        product_id = data['form']['product_id']

        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        where_partner_id = "1=1"
        where_customer_type = "1=1"
        where_brand_id = "1=1"
        where_product_id = "1=1"
        if branch_id:
            where_branch_id = " sp.branch_id in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " sp.company_id in %s" % str(tuple(company_id.ids)).replace(',)', ')')
        if department_id:
            where_department_id = " quant.product_id in %s" % str(tuple(department_id.ids)).replace(',)', ')')
        if partner_id:
            where_partner_id = " sp.partner_id in %s" % str(tuple(partner_id.ids)).replace(',)', ')')
        if customer_type:
            where_customer_type = " rpc.id in %s" % str(tuple(customer_type.ids)).replace(',)', ')')
        if brand_id:
            where_brand_id = " pb.id in %s" % str(tuple(brand_id.ids)).replace(',)', ')')
        if product_id:
            where_product_id = " sm.product_id in %s" % str(tuple(product_id.ids)).replace(',)', ')')

        query = """select rb.name as csc,
	sp.name as nspr_job_no,
	sp.scheduled_date as receive_date,
	rpr.name as received_by,
	rpc.name as customer_name,
	rpr.city as customer_city,
	rcs.name as customer_state,
	rc.name as customer_country,
	rur.login as customer_email,
	pt.name as item_name,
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
	where sp.name ilike 'NSPR%' and sp.scheduled_date::DATE between '{}' and '{}' and {} and {} and {} and {} and {} and {}

group by rb.name ,
	sp.name ,
	sp.scheduled_date,
	rpr.name ,
	rpc.name,
	rur.login,
	pt.name,
	pb.name,
	pc.name,
	sm.product_uom_qty,
	sq.quantity,
	sq.reserved_quantity,
	spp.state,
	rpre.name,
	sp.remark,rpr.city,rcs.name,rc.name""".format(
            start_date.strftime(DATETIME_FORMAT),
            end_date.strftime(DATETIME_FORMAT),
            where_branch_id,
            where_company_id,
            where_partner_id,
            where_customer_type,
            where_brand_id,
            where_product_id,
        )
        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'Non Serial Receive Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Non Serial Receive Report', wbf['header'])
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
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "NSPR Job No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 4, "Received by", wbf['header_orange'])
        worksheet.write(row, col + 5, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Customer Contact", wbf['header_orange'])
        worksheet.write(row, col + 7, "Customer Email", wbf['header_orange'])
        worksheet.write(row, col + 8, "Item Name", wbf['header_orange'])
        worksheet.write(row, col + 9, "Brand", wbf['header_orange'])
        worksheet.write(row, col + 10, "Category", wbf['header_orange'])
        worksheet.write(row, col + 11, "Received Quantity", wbf['header_orange'])
        worksheet.write(row, col + 12, "Branch Current Stock", wbf['header_orange'])
        # The following three columns have been removed as per requirement:
        # - Branch feezed up Stock
        # - HO Stock
        # - Total 1000 fix Stock
        worksheet.write(row, col + 13, "TAT", wbf['header_orange'])
        worksheet.write(row, col + 14, "Requisition Status", wbf['header_orange'])
        worksheet.write(row, col + 15, "Requisition by", wbf['header_orange'])
        worksheet.write(row, col + 16, "Remarks ", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, value[0])
            worksheet.write(row, col + 2, value[1])
            worksheet.write(row, col + 3, value[2].strftime('%Y-%m-%d %H:%M:%S'))
            worksheet.write(row, col + 4, value[3])
            worksheet.write(row, col + 5, value[4])

            def get_text(val):
                if isinstance(val, dict):
                    return val.get('en_US') or next(iter(val.values()), '')
                return str(val or '')

            worksheet.write(
                row, col + 6,
                     get_text(value[5]) + ',' + get_text(value[6]) + ',' + get_text(value[7])
            )

            worksheet.write(row, col + 7, value[8])
            text = value[9].get('en_US') if isinstance(value[9], dict) else value[9]
            worksheet.write(row, col + 8, text or '')
            # worksheet.write(row, col + 8, value[9])
            worksheet.write(row, col + 9, value[10] )#if value[8] else 0
            worksheet.write(row, col + 10, value[11] )
            worksheet.write(row, col + 11, value[12])
            worksheet.write(row, col + 12, value[13])
            # The following data columns have been removed as per requirement:
            # - value[14] (Branch feezed up Stock)
            # - value[15] (HO Stock)
            # - value[16] (Total 1000 fix Stock)
            # worksheet.write(row, col + 13, value[14])
            # worksheet.write(row, col + 14, value[15])
            # worksheet.write(row, col + 15, value[16])
            if value[17]:
                tat_total_seconds = value[17].total_seconds()  # Total seconds of TAT
                days = tat_total_seconds // 86400  # Calculate full days

                # Format the TAT as "XX days HH:MM:SS"
                tat_str = f"{int(days)} days"
            else:
                tat_str = "0 days "  # Default if no TAT value

            worksheet.write(row, col + 13, tat_str)
            worksheet.write(row, col + 14, value[18])
            worksheet.write(row, col + 15, value[19])
            worksheet.write(row, col + 16, value[20])
            a = a + 1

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
