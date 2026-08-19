from itertools import count

from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from dateutil import relativedelta
from datetime import datetime
from odoo.exceptions import UserError
from collections import defaultdict


class ServiceOrderDeliveryAging(models.TransientModel):
    _name = "service.order.delivery.aging"
    _description = "Service Order Delivery Aging"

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
            dept_condition = "1=1"
            if department_id:
                dept_condition = "fs.departments in {}".format(str(tuple(department_id)).replace(',)', ')'))
            date_condition = "1=1"
            if start_date:
                date_condition = "fs.order_date between '{}' and '{}' ".format(start_date, end_date)

            query = """select 
                    rb.name as csc_name,
                    ou.name as department,
                    o_rb.name as current_position,
                    fs.order_no as service_order_ref,
                    fs.order_date as order_date,
                    res_cstm.name as customer_name,
                    fs.phone as customer_contact,
                    fs.email,
                    rpc.name as customer_type,
                    STRING_AGG(psl.possible_solution, ', ') AS solution_type,
                    stl.so_delivery_date as ready_to_delivery_date,
                    age(NOW(), stl.so_delivery_date) AS age_from_ready_to_deliver,
                    sert.name as service_type,
                    '' as inform_customer_status,
                    '' as last_communication_with_customer_date,
                    '' sent_to_90_days_stock_status,
                    regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_remarks,
                    STRING_AGG(eo.engineer_observation, ', ') AS engineer_remarks,
                    '' as general_remarks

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
                    left join possible_solution_lines as psl on psl.id = dsl.possible_solution
                    left join engineer_observation as eo on eo.id = dsl.engineer_observation
					left join service_type sert on sert.id = fs.service_type
					left join res_partner_category rpc on rpc.id = fs.customer_group
					left join res_partner res_cstm on res_cstm.id= fs.customer_id
					left join stock_picking stpp on stpp.id =  stl.so_delivery_id and is_so_delivery = true
					
					
                    where 
                    rs.is_closed=false  and stpp.state != 'posted' and rs.repair_status = 'Ready To Deliver'
 					and fs.state = 'confirm' and fs.id in {} and {} and {}
					
					group by 
					rb.name,
					ou.name,
					o_rb.name ,
					fs.order_no,
					fs.order_date,
					res_cstm.name,
					fs.phone,
					fs.email,
					rpc.name,
					stl.so_delivery_date,
					sert.name,
					fs.remark 
 					""".format(str(tuple(service_order_ids)).replace(',)', ')'), date_condition, dept_condition)

            self._cr.execute(query=query)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'Service Order Delivery Aging Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            so_delivery_aging = workbook.add_worksheet(report_name)
            so_delivery_aging.merge_range('E1:K1', 'Service Order Delivery Aging Report',
                                          wbf['header'])

            col = 0
            row = 3

            columns_so_invoice_report = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Department', 20, 1, 0),
                ('Current Position', 20, 1, 0),
                ('Service Order number', 25, 1, 0),
                ('Service Order Date', 25, 1, 0),
                ('Customer Name', 25, 1, 0),
                ('Contact', 15, 1, 0),
                ('Email', 25, 1, 0),
                ('Customer Type', 20, 1, 0),
                ('Solution Type', 20, 1, 0),
                ('Ready to deliver date', 25, 1, 0),
                ('Age from ready to deliver', 25, 1, 0),
                ('Service Type', 20, 1, 0),
                ('Inform customer Status [by call center]', 40, 1, 0),
                ('Last communication with customer date', 40, 1, 0),
                ('Sent to 90 days+ Stock Status', 30, 1, 0),
                ('Customer remarks', 30, 1, 0),
                ('Engineer remarks', 30, 1, 0),
                ('General remarks', 30, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_so_invoice_report:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                so_delivery_aging.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                so_delivery_aging.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            row += 1
            col = 0
            count = 0
            datetime_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})
            for record in result:
                count += 1
                so_delivery_aging.write(row, 0, count, wbf['content'])
                x = len(record)
                for i in range(x - 1):
                    value = record[i]

                    # If it's a dict with 'en_US', extract the value
                    if isinstance(value, dict):
                        value = value.get('en_US', 'N/A')

                    # Handle None or empty
                    if value in [None, '']:
                        value = 'N/A'

                    # If it's a date/datetime, format it
                    if isinstance(value, (datetime.datetime, datetime.date)):
                        so_delivery_aging.write(row, col + 1 + i, value, datetime_format)
                    else:
                        so_delivery_aging.write(row, col + 1 + i, value, wbf['content'])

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



