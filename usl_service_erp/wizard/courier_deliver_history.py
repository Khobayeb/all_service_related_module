from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from odoo.exceptions import UserError
from datetime import datetime as dt, date
import json


class LogisticCourierDetails(models.TransientModel):
    _name = 'courier.delivery.history'
    _description = 'Logistic Courier Delivery History'

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self:self.env.company.id)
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

        query_delivery_history = """
                    SELECT * FROM (
                        select crd.delivery_date, cs.name, delivery_cn_number as courier_name, crd.so_delivery_no as chalan_no, fs.order_date, fs.order_no,
                               serial_number, customer_name, customer_mobile, customer_email, customer_address,
                               rb.name as branch_name, crd.delivery_by, pt.name as delivery_product,
                               pb.name as brand_name, total_qty  
                        from courier_received_delivery crd
                        left join courier_service cs on cs.id = crd.courier_id
                        inner join field_service fs on fs.id = crd.so_serial
                        left join res_branch rb on rb.id = fs.branch_name
                        left join product_product pp on pp.id = crd.delivery_product
                        left join product_template pt on pt.id = pp.product_tmpl_id
                        left join product_brand pb on pb.id = pt.brand_id
                        WHERE crd.delivery_date::DATE BETWEEN '{}' AND '{}'
                          AND {}
                          AND {}
                          AND {}

                        UNION ALL

                        select crd.delivery_date, cs.name, delivery_cn_number as courier_name, crd.so_delivery_no as chalan_no, fs.date as order_date, fs.name as order_no,
                               serial_number, customer_name, customer_mobile, customer_email, customer_address,
                               rb.name as branch_name, crd.delivery_by, pt.name as delivery_product,
                               pb.name as brand_name, total_qty  
                        from courier_received_delivery crd
                        left join courier_service cs on cs.id = crd.courier_id
                        inner join stock_picking fs on fs.id = crd.so_non_serial
                        left join res_branch rb on rb.id = fs.location_dest_id
                        left join product_product pp on pp.id = crd.delivery_product
                        left join product_template pt on pt.id = pp.product_tmpl_id
                        left join product_brand pb on pb.id = pt.brand_id
                        where fs.non_serial_custom = True
                          AND crd.delivery_date::DATE BETWEEN '{}' AND '{}'
                          AND {}
                          AND {}
                          AND {}
                    ) AS combined_data
                    ORDER BY combined_data.order_no DESC
                """.format(
            start_date.strftime(DATETIME_FORMAT),
            end_date.strftime(DATETIME_FORMAT),
            where_branch_id,
            where_company_id,
            where_department_id,
            start_date.strftime(DATETIME_FORMAT),
            end_date.strftime(DATETIME_FORMAT),
            where_branch_id,
            where_company_id,
            where_department_id
        )

        self._cr.execute(query=query_delivery_history)
        result_delivery_history = self._cr.fetchall()

        if not result_delivery_history:
            raise UserError("No data found for the given date range.")

        report_name = 'Courier Delivery History'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)

        worksheet_delivery_history = workbook.add_worksheet('Delivery History')

        worksheet_delivery_history.set_column('A:A', 25)
        worksheet_delivery_history.set_column('B:B', 20)
        worksheet_delivery_history.set_column('C:C', 20)
        worksheet_delivery_history.set_column('D:D', 20)
        worksheet_delivery_history.set_column('E:E', 25)
        worksheet_delivery_history.set_column('F:F', 15)
        worksheet_delivery_history.set_column('G:G', 10)
        worksheet_delivery_history.set_column('H:H', 15)
        worksheet_delivery_history.set_column('I:I', 20)
        worksheet_delivery_history.set_column('J:J', 20)
        worksheet_delivery_history.set_column('K:N', 10)
        worksheet_delivery_history.set_column('L:L', 30)
        worksheet_delivery_history.set_column('M:M', 25)
        worksheet_delivery_history.set_column('N:N', 25)
        worksheet_delivery_history.set_column('O:O', 25)
        worksheet_delivery_history.set_column('P:P', 15)

        col = 0
        row = 0
        courier_delivery_headers = [
            "Date", "Courier/Customer Name", "Courier CN", "Chalan No", "Date",
            "Service Order No", "SerialNo", "Customer", "Mobile", "Email",
            "Address", "Branch :", "DeliveryBy", "Item Name", "Brand", "Quantity"
        ]

        for i, header in enumerate(courier_delivery_headers):
            if i > 2:
                worksheet_delivery_history.write(row, col + i, header, wbf['header_steel_blue'])

            else:
                worksheet_delivery_history.write(row, col + i, header, wbf['header_light_salmon'])

        row += 1
        for rec in result_delivery_history:
            for col_index, cell_value in enumerate(rec):
                if isinstance(cell_value, dt):
                    worksheet_delivery_history.write_datetime(row, col_index, cell_value, wbf['content_datetime'])
                elif isinstance(cell_value, date):
                    worksheet_delivery_history.write_datetime(row, col_index, cell_value, wbf['content_date'])
                elif isinstance(cell_value, dict):
                    # Convert dict (e.g. JSON/JSONB DB fields) to a string so xlsxwriter can handle it
                    worksheet_delivery_history.write(row, col_index, json.dumps(cell_value, ensure_ascii=False))
                else:
                    worksheet_delivery_history.write(row, col_index, cell_value)
            row += 1
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss'})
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
            'sky_blue': '#00B7EB',
            'steel_blue': '#A9C6DF',
            'aqua': '#00FFFF',
            'light_salmon': '#F4A876',
        }

        wbf = {}
        wbf['header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['header_steel_blue'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['steel_blue'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_steel_blue'].set_border()

        wbf['header_light_salmon'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['light_salmon'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_light_salmon'].set_border()

        wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
        wbf['content_datetime'].set_left()
        wbf['content_datetime'].set_right()

        wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
        wbf['content_date'].set_left()
        wbf['content_date'].set_right()

        return wbf, workbook