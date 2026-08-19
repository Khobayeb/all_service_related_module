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
from dateutil import relativedelta
from datetime import datetime
from odoo.exceptions import UserError


class NonSerialDeliveryReport(models.TransientModel):
    _name = "non.serial.delivery.report"
    _description = "Non Serial Delivery Report"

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
            where_branch_id = " sp.branch_id in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " sp.company_id in %s" % str(tuple(company_id.ids)).replace(',)', ')')
        if department_id:
            where_department_id = " quant.product_id in %s" % str(tuple(department_id.ids)).replace(',)', ')')

        query = """select rb.name as csc,
	sp.name as nspr_job_no,
	sp.scheduled_date as receive_date,
	rpc.name as customer_name,
	pt.name as receive_item_name,
	pb.name as brand,
	pc.name as category,
	sm.product_uom_qty as receive_qty,
	sm.product_qty as delivery_qty,
	spd.scheduled_date as delivery_date,
	rpr.name as received_by,
	rprd.name as delivery_by,
	spd.name as delivery_no,
	(CURRENT_DATE - sp.scheduled_date)	 as tat,
	ptd.name as delivery_item_name,
	ptd.list_price as amount,
	sp.remark as remarks

from stock_picking sp 
left join stock_move sm ON sm.picking_id = sp.id
left join product_product pp ON pp.id = sm.product_id
left join product_template pt ON pt.id = pp.product_tmpl_id 
left join stock_quant sq ON sq.product_id = sm.product_id and sq.location_id = sp.delivery_location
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
left join stock_picking spd on spd.origin = sp.name and spd.non_serial_delivery = 'true'
left join stock_move_line smd ON smd.picking_id = spd.id and sm.product_id NOT IN (SELECT product_id FROM stock_move_line WHERE picking_id = spd.id)
left join product_product ppd ON ppd.id = smd.product_id
left join product_template ptd ON ptd.id = ppd.product_tmpl_id 
left join res_users rurd ON rurd.id = spd.create_uid
left join res_partner rprd ON rprd.id = rurd.partner_id

where sp.name ilike 'NSPR%' and sp.scheduled_date::DATE between '{}' and '{}' and  spd.name is not null and {} and {}


group by rb.name,sp.name,sp.scheduled_date,rpr.name,rpc.name,pt.name,pb.name,
	pc.name,sm.product_uom_qty ,delivery_qty,delivery_date,received_by,delivery_by,delivery_no,
	ptd.list_price,ptd.name,
	sp.remark""".format(start_date.strftime(DATETIME_FORMAT),
        end_date.strftime(DATETIME_FORMAT),where_branch_id,where_company_id)
        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'Non Serial Delivery Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Non Serial Delivery Report', wbf['header'])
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
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "NSPR Receive No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 4, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 5, "Item Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Brand", wbf['header_orange'])
        worksheet.write(row, col + 7, "Category", wbf['header_orange'])
        worksheet.write(row, col + 8, "Received Quantity", wbf['header_orange'])
        worksheet.write(row, col + 9, "Delivery quantity", wbf['header_orange'])
        worksheet.write(row, col + 10, "Delivery date ", wbf['header_orange'])
        worksheet.write(row, col + 11, "Receive by", wbf['header_orange'])
        worksheet.write(row, col + 12, "Delivery By", wbf['header_orange'])
        worksheet.write(row, col + 13, "Delivery No", wbf['header_orange'])
        worksheet.write(row, col + 14, "TAT", wbf['header_orange'])
        worksheet.write(row, col + 15, "Amount (alternate  Model Replacement)", wbf['header_orange'])
        worksheet.write(row, col + 16, "Remarks", wbf['header_orange'])

        def safe_val(val):
            """xlsxwriter এ dict গেলে error হয়, তাই dict কে str এ রূপান্তর করবো"""
            if isinstance(val, dict):
                return str(val)  # চাইলে val.get('name', '') ব্যবহার করতে পারো
            elif val is None:
                return ''
            return val

        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, safe_val(value[0]))
            worksheet.write(row, col + 2, safe_val(value[1]))

            # datetime field
            worksheet.write(row, col + 3,
                            value[2].strftime('%Y-%m-%d %H:%M:%S') if value[2] else '')

            worksheet.write(row, col + 4, safe_val(value[3]))
            worksheet.write(row, col + 5, safe_val(value[4]))
            worksheet.write(row, col + 6, safe_val(value[5]))
            worksheet.write(row, col + 7, safe_val(value[6]))
            worksheet.write(row, col + 8, safe_val(value[7]))
            worksheet.write(row, col + 9, value[8] if value[8] else 0)

            # another datetime
            worksheet.write(row, col + 10,
                            value[9].strftime('%Y-%m-%d %H:%M:%S') if value[9] else '')

            worksheet.write(row, col + 11, safe_val(value[10]))
            worksheet.write(row, col + 12, safe_val(value[11]))
            worksheet.write(row, col + 13, safe_val(value[12]))

            # TAT field
            if value[13]:
                tat_total_seconds = value[13].total_seconds()  # Total seconds of TAT
                days = tat_total_seconds // 86400  # Calculate full days
                tat_str = f"{int(days)} days"
            else:
                tat_str = "0 days"

            worksheet.write(row, col + 14, tat_str)

            worksheet.write(row, col + 15, safe_val(value[15]))
            worksheet.write(row, col + 16, safe_val(value[16]))

            a += 1

        # def safe_val(val):
        #     """xlsxwriter এ dict গেলে error হয়, তাই dict কে str এ রূপান্তর করবো"""
        #     if isinstance(val, dict):
        #         return str(val)  # চাইলে val.get('name', '') ব্যবহার করতে পারো
        #     elif val is None:
        #         return ''
        #     return val
        #
        # a = 1
        # for value in result:
        #     row += 1
        #     worksheet.write(row, col, a)
        #     worksheet.write(row, col+1, value[0])
        #     worksheet.write(row, col+2, value[1])
        #     worksheet.write(row, col+3, value[2].strftime('%Y-%m-%d %H:%M:%S'))
        #     worksheet.write(row, col+4, value[3])
        #     worksheet.write(row, col+5, value[4])
        #     worksheet.write(row, col+6, value[5])
        #     worksheet.write(row, col+7, value[6])
        #     worksheet.write(row, col+8, value[7])
        #     worksheet.write(row, col+9, value[8] if value[8] else 0)
        #     worksheet.write(row, col+10, value[9].strftime('%Y-%m-%d %H:%M:%S') if value[9] else 0)
        #     worksheet.write(row, col+11, value[10] if value[10] else 0)
        #     worksheet.write(row, col+12, value[11] if value[11] else 0)
        #     worksheet.write(row, col+13, value[12] if value[12] else 0)
        #     # worksheet.write(row, col+14, value[12])
        #     if value[13]:
        #         tat_total_seconds = value[13].total_seconds()  # Total seconds of TAT
        #         days = tat_total_seconds // 86400  # Calculate full days
        #
        #
        #         # Format the TAT as "XX days HH:MM:SS"
        #         tat_str = f"{int(days)} days"
        #     else:
        #         tat_str = "0 days "  # Default if no TAT value
        #
        #     worksheet.write(row, col + 14, tat_str)
        #     # amnt = 0
        #     # if value[15] and value[4] == value[14]:
        #     #     amnt = value[15]
        #     worksheet.write(row, col+15, value[15])
        #     worksheet.write(row, col+16, value[16])
        #     a=a+1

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