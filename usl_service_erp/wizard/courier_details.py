from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from odoo.exceptions import UserError
from datetime import datetime as dt, date


class LogisticCourierDetails(models.TransientModel):
    _name = 'courier.details'
    _description = 'Logistic Courier Details'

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

        query = """
            SELECT
                rcv.receive_date,
                rcv.booking_date,
                rcv.booked_by,
                rp.name as customer_name,
                rcvl.product,
                rcvl.cn_number,
                rcvl.lot_qty,
                rcvl.payment_status,
                cs.name as courier_name,
                cs.mobile_no,
                EXTRACT(DAY FROM MAX(now()) - MIN(rcv.receive_date)) AS DateDifference,
                rcv.remarks,
                fs.order_date,
                CASE
                    WHEN fs.order_no IS NOT NULL THEN 'Yes'
                ELSE 'No'
                END,
                fs.order_no,
                rs.repair_status

            FROM courier_receive AS rcv

            LEFT JOIN courier_receive_line AS rcvl ON rcvl.receive_id = rcv.id
            LEFT JOIN res_partner AS rp ON rp.id = rcvl.partner_id
            LEFT JOIN courier_service AS cs ON cs.id = rcv.courier_id
            LEFT JOIN field_service AS fs ON fs.cn = rcvl.id
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1

            WHERE rcv.receive_date::DATE BETWEEN '{}' AND '{}'
              AND {}
              AND {}
              AND {}

            GROUP BY
                rcv.receive_date,
                rcv.booking_date,
                rcv.booked_by,
                rp.name,
                rcvl.product,
                rcvl.cn_number,
                rcvl.lot_qty,
                rcvl.payment_status,
                cs.name,
                cs.mobile_no,
                rcv.remarks,
                fs.order_date,
                CASE
                    WHEN fs.order_no IS NOT NULL THEN 'Yes'
                ELSE 'No'
                END,
                fs.order_no,
                rs.repair_status

            ORDER BY fs.order_no DESC
        """.format(
            start_date.strftime(DATETIME_FORMAT),
            end_date.strftime(DATETIME_FORMAT),
            where_branch_id,
            where_company_id,
            where_department_id
        )

        self._cr.execute(query=query)
        result = self._cr.fetchall()

        if not result:
            raise UserError("No data found for the given date range.")

        report_name = 'Courier Details'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('A1:L1', report_name, wbf['header_yellow'])
        worksheet.merge_range('M1:P1', 'Receive Status', wbf['header_sky_blue'])

        worksheet.set_column('A:A', 25)
        worksheet.set_column('B:B', 20)
        worksheet.set_column('C:C', 20)
        worksheet.set_column('D:D', 20)
        worksheet.set_column('E:E', 25)
        worksheet.set_column('F:F', 15)
        worksheet.set_column('G:G', 10)
        worksheet.set_column('H:H', 15)
        worksheet.set_column('I:I', 20)
        worksheet.set_column('J:J', 20)
        worksheet.set_column('K:N', 10)
        worksheet.set_column('L:L', 15)
        worksheet.set_column('M:M', 20)
        worksheet.set_column('N:N', 25)
        worksheet.set_column('O:O', 25)
        worksheet.set_column('P:P', 20)

        col = 0
        row = 1
        headers = [
            "Courier Receive Date", "BOOKING DATE", "BOOKED BY", "Party/CSC Name", "ITEM",
            "Courier CN", "TOTAL=LOT", "TO-PAY", "COURIER NAME", "MOBILE.NO", "TAT", "Remarks",
            "RMA Receive Date", "RMA Receive Status", "Service Order Number", "Repair Status"
        ]

        for i, header in enumerate(headers):
            if i > 11:
                worksheet.write(row, col + i, header, wbf['header_steel_blue'])
            else:
                worksheet.write(row, col + i, header, wbf['header_aqua'])
        row += 1
        for rec in result:
            for col_index, cell_value in enumerate(rec):
                if isinstance(cell_value, dt):
                    worksheet.write_datetime(row, col_index, cell_value, wbf['content_datetime'])
                elif isinstance(cell_value, date):
                    worksheet.write_datetime(row, col_index, cell_value, wbf['content_date'])
                else:
                    worksheet.write(row, col_index, cell_value)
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

        wbf['header_yellow'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['yellow'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_yellow'].set_border()

        wbf['header_sky_blue'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['sky_blue'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_sky_blue'].set_border()

        wbf['header_steel_blue'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['steel_blue'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_steel_blue'].set_border()

        wbf['header_aqua'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['aqua'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_aqua'].set_border()

        wbf['title_doc'] = workbook.add_format({
            'bold': True,
            'align': 'center',
            # 'valign': 'vcenter',
            'font_size': 11,
            'font_name': 'Georgia',
        })
        wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
        wbf['content_datetime'].set_left()
        wbf['content_datetime'].set_right()

        wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
        wbf['content_date'].set_left()
        wbf['content_date'].set_right()

        return wbf, workbook