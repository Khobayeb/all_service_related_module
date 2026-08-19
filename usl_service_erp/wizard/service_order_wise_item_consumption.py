from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from odoo.exceptions import UserError
from datetime import datetime
import re


class ServiceOrderItemConsumption(models.TransientModel):
    _name = "service.order.item.consumption"
    _description = "Service Order Item Consumption"

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.today)
    date_categ = fields.Selection([
        ('receive_date', 'Receive Date'),
        ('delivery_date', 'Delivery Date'),
        ('repair_date', 'Repair Date'),
    ])
    show_cost_price = fields.Boolean(string='With value')
    service_order = fields.Many2one('field.service', string='Service Order No.')
    customer_id = fields.Many2one('res.partner', string="Customer")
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
                'date_categ': self.date_categ,
                'show_cost_price': self.show_cost_price,
                'service_order': self.service_order,
                'customer_id':self.customer_id,
                'branch_id': self.branch_id,
                'company_id': self.company_id,
                'department_id': self.department_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        date_categ = data['form']['date_categ']
        show_cost_price = data['form']['show_cost_price']
        service_order = data['form']['service_order']
        customer_id = data['form']['customer_id']
        where_service_order = "1=1"
        where_customer_id = "1=1"
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        where_delivery_closed = "1=1"
        where_repair_state_only = "1=1"
        if branch_id:
            where_branch_id = " COALESCE(dr.branch_location_id, fs.branch_name) in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " COALESCE(dr.company_id, fs.company_id) in %s" % str(tuple(company_id.ids)).replace(',)', ')')
        if department_id:
            where_department_id = " ou.id in %s" % str(tuple(department_id.ids)).replace(',)', ')')
        if service_order:
            where_service_order = " fs.id in %s" % str(tuple(service_order.ids)).replace(',)', ')')
        if customer_id:
            where_customer_id = " fs.customer_id in %s" % str(tuple(customer_id.ids)).replace(',)', ')')

        filter_date_field = 'cons.create_date'
        if date_categ == 'receive_date':
            filter_date_field = 'fs.product_receive_date'
        elif date_categ == 'delivery_date':
            filter_date_field = 'fs.delivery_date'
            # Keep delivery-date filter inclusive for onsite/completed rows where status flags may be null/missing.
            where_delivery_closed = "(COALESCE(rs_so.is_closed, false) = true OR COALESCE(rs_so.is_delivery, false) = true OR rs_so.id IS NULL)"
        elif date_categ == 'repair_date':
            filter_date_field = 'qa.ready_to_del_date'
            # Keep repair-date report inclusive so completed onsite orders are not excluded.
            where_repair_state_only = "1=1"

        start_str = start_date if isinstance(start_date, str) else start_date.strftime(DATE_FORMAT)
        end_str = end_date if isinstance(end_date, str) else end_date.strftime(DATE_FORMAT)

        query = """
            SELECT DISTINCT ON (cons.id) 
                ou.name as department,
                rb.name as csc_name,
                cons.create_date as consumption_date,
                ppt.name as item_code,
                pt.name as item_name,
                pb.name as item_brand,
                loc.complete_name as consumption_location,
                rp.name as consumed_by,
                sq.in_date as last_stock_in_date,
                np.stock_availability as current_stock,
                fs.order_no as service_order_no,
                fs.order_date as service_order_date,
                fs.delivery_date as delivery_date,
                np.defective_sno as serial_imei,
                cons.new_serial as new_serial_imei,
                fpt.name as product,
                ws.name as warranty_status,
                st.symptom as customer_reported_problem,
                eo.engineer_observation as engineer_reported_problem,
                rs_so.repair_status as repair_status,
                fs.remark as remarks,
                log.repeated_time_in_last_30_days as repeated_times_in_last_30_days,
                fs.imei_no as imei_no,
                pt.id as item_product_tmpl_id,
                pr.standard_price as item_standard_price,
                cons.unit_price as consumption_unit_price,
                consumed.consumed_lots as consumed_lots,
                cons.consume_quantity as consume_quantity,
                cust.name as customer_name,
                cons.consumed_status as consumed_status,
                np.unit_price as unit_price

            FROM so_item_consumption as cons
            LEFT JOIN field_service as fs on fs.id = cons.so_id
            LEFT JOIN service_transaction_log as log on fs.id = log.service_order_id
            LEFT JOIN diagnosis_repair as dr on dr.id = cons.diagnosis_id
            LEFT JOIN operating_unit as ou on ou.id = fs.departments
            LEFT JOIN repair_status as rs on rs.id = dr.repair_status_id
            LEFT JOIN repair_status as rs_so on rs_so.id = fs.repair_status1
            LEFT JOIN stock_location as loc on loc.id = cons.location_id
            LEFT JOIN warranty_status AS ws ON ws.id = fs.warranty_status
            LEFT JOIN product_product AS pr ON pr.id = cons.product_id
            LEFT JOIN res_branch AS rb ON rb.id = COALESCE(dr.branch_location_id, fs.branch_name)
            LEFT JOIN res_partner AS cust ON cust.id = fs.customer_id
            LEFT JOIN product_template AS pt ON pt.id = pr.product_tmpl_id
            LEFT JOIN product_brand AS pb ON pb.id = pt.brand_id
            LEFT JOIN product_product AS fpr ON fpr.id = fs.product_id
            LEFT JOIN product_template AS fpt ON fpt.id = fpr.product_tmpl_id
            LEFT JOIN stock_quant as sq on sq.product_id = pr.id
            LEFT JOIN add_part as np on np.id = cons.part_line_id
            LEFT JOIN diagnosis_repair_lines as drl on drl.diagnosis_repair = dr.id and drl.symptoms=np.symptom_id
            LEFT JOIN res_users as ru ON ru.id = drl.engineer
            LEFT JOIN res_partner rp ON ru.partner_id = rp.id
            LEFT JOIN product_part_number as ppt on ppt.id = pt.part_number_id
            LEFT JOIN symptoms_type as st on st.id = drl.symptoms
            LEFT JOIN engineer_observation as eo on eo.id = drl.engineer_observation
            LEFT JOIN quality_assurance qa on qa.order_id = fs.id
            LEFT JOIN LATERAL (
                SELECT
                    string_agg(DISTINCT sl.name, ', ' ORDER BY sl.name) AS consumed_lots
                FROM stock_move sm
                JOIN stock_move_line sml ON sml.move_id = sm.id
                JOIN stock_lot sl ON sl.id = sml.lot_id
                WHERE sm.picking_id = cons.consumed_picking_id
                  AND sml.product_id = cons.product_id and sm.state in ('done','assigned') --and sm.is_so_consumption_delivery = True
                  AND sml.lot_id IS NOT NULL
            ) consumed ON true

            WHERE {}::DATE BETWEEN '{}' AND '{}'
            AND COALESCE(cons.consumed_status, '') != 'reconsumed'
            AND {} AND {} AND {} AND {} AND {} AND {} AND {}
            ORDER BY cons.id ASC
            """.format(filter_date_field, start_str, end_str,
                       where_department_id, where_branch_id, where_company_id, where_service_order, where_customer_id,
                       where_delivery_closed, where_repair_state_only)
        self._cr.execute(query)
        result = self._cr.fetchall()
        # """.format(start_date.strftime(DATETIME_FORMAT), end_date.strftime(DATETIME_FORMAT),
        # WHERE cons.create_date::DATE BETWEEN '{}' AND '{}'
        if not result:
            raise UserError("No data found for the given date range.")

        # Create Excel report
        report_name = 'Item Consumption Report'
        filename = '{}.xlsx'.format(report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', report_name, wbf['header'])

        headers = [
            "Department", "CSC Name", "Customer Name", "Consumption Date", "Item Code", "Item Name", "Product Brand",
            "Consume Quantity", "Unit Price", "Consumption Location", "Consumed By", "Last Stock In Date", "Current Stock",
            "Service Order No.", "Service Order Date", "Delivery Date", "Serial/IMEI", "New Serial/IMEI",
            "Consumed Lots",
            "Product", "Warranty Status", "Customer Reported Problem", "Engineer Reported Problem",
            "Repair Status", "Remarks", "Repeated Times in Last 30 Days", "IMEI No",
            "Consumed Status",
        ]
        if show_cost_price:
            headers.append("Cost Price")

        # Adjust column widths for better readability
        for col_idx in range(len(headers)):
            worksheet.set_column(col_idx, col_idx, 25)

        for i, header in enumerate(headers):
            worksheet.write(1, i, header, wbf['header'])

        row = 2
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})
        REMARKS_INDEX = headers.index("Remarks")

        for value in result:
            consumed_lots = value[26] if len(value) > 26 else ''
            consume_qty = value[27] if len(value) > 27 else 0.0
            unit_price = value[30] if len(value) > 30 and value[30] is not None else 0.0
            customer_name = value[28] if len(value) > 28 else ''

            # Keep original SQL indexes stable; just reshape columns for Excel output order.
            base_row = [
                value[0],   # Department
                value[1],   # CSC Name
                customer_name,
                value[2],   # Consumption Date
                value[3],   # Item Code
                value[4],   # Item Name
                value[5],   # Product Brand
                consume_qty,
                unit_price,
                value[6],   # Consumption Location
                value[7],   # Consumed By
                value[8],   # Last Stock In Date
                value[9],   # Current Stock
                value[10],  # Service Order No.
                value[11],  # Service Order Date
                value[12],  # Delivery Date
                value[13],  # Serial/IMEI
                value[14],  # New Serial/IMEI
                consumed_lots,
                value[15],  # Product
                value[16],  # Warranty Status
                value[17],  # Customer Reported Problem
                value[18],  # Engineer Reported Problem
                value[19],  # Repair Status
                value[20],  # Remarks
                value[21],  # Repeated Times in Last 30 Days
                value[22],  # IMEI No
                value[29],  # Consumed Status
            ]
            if show_cost_price:
                cost_price = value[25] if len(value) > 25 and value[25] is not None else 0.0
                base_row.append(cost_price)

            for i, val in enumerate(base_row):
                if isinstance(val, datetime):
                    worksheet.write_datetime(row, i, val, date_format)
                elif isinstance(val, dict):
                    worksheet.write(row, i, val.get('en_US', ''))
                elif i == REMARKS_INDEX:
                    worksheet.write(row, i, strip_html_tags(val))
                else:
                    worksheet.write(row, i, val)
    
            row += 1  # Move to the next row

        workbook.close()
        out = base64.b64encode(fp.getvalue())
        self.write({'datas': out, 'datas_fname': filename})
        fp.close()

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


def strip_html_tags(text):
    if not isinstance(text, str):
        return text
    clean = re.compile('<.*?>')
    return re.sub(clean, '', text)
