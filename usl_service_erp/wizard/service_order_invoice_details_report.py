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


class ServiceOrderInvoiceDetails(models.TransientModel):
    _name = "service.order.invoice.details"
    _description = "Service Order Invoice Details"

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today())
    department_id = fields.Many2many('operating.unit', string='Department')
    service_order_id = fields.Many2many('field.service', string="Service Order")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 readonly=True)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            department_id = rec.department_id.ids
            company_id = rec.company_id.id
            service_order_ids = rec.service_order_id.ids
            if not service_order_ids:
                service_order_ids = self.env['field.service'].search([]).ids
            dept_condition ="1=1"
            if department_id:
                dept_condition = "fs.departments in {}".format(str(tuple(department_id)).replace(',)', ')'))
            date_condition = "1=1"
            if start_date:
                date_condition = "fs.order_date between '{}' and '{}' ".format(start_date, end_date)

            query = """select 
                distinct dsl.id,
                rb.name as csc_name,
                ou.name as department,
                ws.name as warranty_status,
                fs.order_no as service_order_ref,
                fs.order_date as order_date,
                stl.service_order_invoice_no,
                stl.service_order_invoice_date,
                stl.service_order_invoice_generated_by_name,
                stl.service_charge,
                pt_in.name as item_name,
                aml.quantity,
                aml.price_unit,
                aml.price_subtotal,
                stl.total_parts_bill,
                aml.tax_base_amount as tax,
                am.amount_total as invoice_grand_total,
                stl.service_order_invoice_approve_by_name,
                stl.service_order_invoice_approve_date,
                age(NOW(), am.create_date) AS invoice_age,
                res_cstm.name as customer_name,
                fs.phone as customer_contact,
                fs.email,
                rpc.name as customer_type,
                sert.name as service_type,
                psl.possible_solution as solution_type,
                stl.receive_by_name as so_receive_by,
                stl.so_delivery_by_name as so_delivery_by,
                stl.so_delivery_date as so_delivery_date,
                'not_know' as collection_status,
                fs.collection_amount,
                stl.collection_date,
                stl.collection_by_name,
                '' as journal_no_of_collection,
                apm.name as payment_method,
                0 as  customer_current_due
                    from service_transaction_log stl
                    left join field_service as fs on fs.id = stl.service_order_id
                    left join warranty_status as ws on ws.id = fs.warranty_status
                    left join product_product as pp on pp.id = fs.product_id
                    left join product_template as pt on pt.id = pp.product_tmpl_id
                    left join operating_unit as ou on ou.id = fs.departments
                    left join res_branch as rb on rb.id = fs.branch_name
                    left join res_branch as o_rb on o_rb.id = fs.origin_branch
                    left join repair_status as rs on rs.id = fs.repair_status1
					
                    left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = stl.diagnosis_id
					left join add_part as ap on ap.symptom_id = dsl.symptoms and ap.diagnosis_id = dsl.diagnosis_repair
                    left join product_product pp_part on ap.part_id = pp_part.id
                    left join product_template as pt_part on pt_part.id = pp_part.product_tmpl_id
                    left join possible_solution_lines as psl on psl.id = dsl.possible_solution
                    
                    --part claim
                    left join parts_claim_order_line as pcol on pcol.origin = fs.order_no
                    left join parts_claim_order as pco on pco.id = pcol.parts_claim_order_id
                    left join engineer_observation as eo on eo.id = dsl.engineer_observation
					
					left join service_type sert on sert.id = fs.service_type
					left join res_partner_category rpc on rpc.id = fs.customer_group
					left join res_partner res_cstm on res_cstm.id= fs.customer_id
					
					left join account_move am on am.so_number = fs.id and service_invoice_flag = true
					left join account_move_line aml on aml.move_id = am.id and ap.part_id = aml.product_id 
					left join account_account acc on acc.id = aml.account_id
					left join product_product pp_in on pp_in.id=aml.product_id
					left join product_template pt_in on pt_in.id = pp_in.product_tmpl_id 
					left join account_payment apy on apy.id = am.payment_id
					left join account_payment_method apm on apm.id = apy.payment_method_id

                    where 
                    rs.is_closed = false AND acc.name->>'en_US' = 'Product Sales'
 					and fs.state = 'confirm' and fs.id in {} and {} and {}
 					""".format(str(tuple(service_order_ids)).replace(',)', ')'),date_condition, dept_condition)

            self._cr.execute(query=query)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'Service Order Invoice Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            so_invoice_report = workbook.add_worksheet(report_name)
            so_invoice_report.merge_range('E1:K1', 'Service Order Invoice Report',
                                          wbf['header'])

            col = 0
            row = 3

            columns_so_invoice_report = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Department', 15, 1, 0),
                ('Warranty Status', 15, 1, 0),
                ('Service Order no.', 20, 1, 0),
                ('Service order date', 20, 1, 0),
                ('Service Invoice Number', 20, 1, 0),
                ('Service Invoice creation date', 25, 1, 0),
                ('Service Invoice created by', 20, 1, 0),
                ('Service Charge', 15, 1, 0),
                ('Item Name', 20, 1, 0),
                ('Quantity', 20, 1, 0),
                ('Unit Price', 20, 1, 0),
                ('Total', 20, 1, 0),
                ('Total parts/item price', 20, 1, 0),
                # ('VAT', 10, 1, 0),
                ('TAX', 10, 1, 0),
                ('Invoice Grand total', 20, 1, 0),
                ('Invoice Approved by', 20, 1, 0),
                ('Invoice Approved date', 20, 1, 0),
                ('Invoice Age', 15, 1, 0),
                ('Customer Name', 20, 1, 0),
                ('Customer Contact', 20, 1, 0),
                ('Customer email', 25, 1, 0),
                ('Customer Type', 15, 1, 0),
                ('Service Type', 15, 1, 0),
                ('Solution Type', 20, 1, 0),
                ('SO received by', 20, 1, 0),
                ('SO delivery by', 20, 1, 0),
                ('SO Delivery Date', 20, 1, 0),
                ('Collection Status', 15, 1, 0),
                ('Collected amount', 20, 1, 0),
                ('Collection Date', 20, 1, 0),
                ('Collected by', 20, 1, 0),
                ('Journal No. of collection', 25, 1, 0),
                ('Payment method', 15, 1, 0),
                ('Customer Current Due', 20, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_so_invoice_report:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                so_invoice_report.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                so_invoice_report.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            row += 1
            col = 0
            count = 0
            for record in result:
                count += 1
                so_invoice_report.write(row, 0, count, wbf['content'])
                x = len(record)
                for i in range(x-1):
                    so_invoice_report.write(row, col + 1 + i, record[i+1], wbf['content'])

                row += 1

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

        wbf['merge_content'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': '#FFFFFF', 'font_color': '#000000', 'font_name': 'Georgia'})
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



