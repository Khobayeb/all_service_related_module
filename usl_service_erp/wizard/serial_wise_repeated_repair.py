from datetime import timedelta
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


class SerialWiseRepeatedReport(models.TransientModel):
    _name = 'serial.wise.repeated.report'
    _description = 'Serial Wise Repeated Report'

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today())
    department_id = fields.Many2many('operating.unit', string='Department')
    branch_id = fields.Many2one('res.branch', string="CSS Name")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 readonly=True)
    serial_no = fields.Char("Serial NO")


    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            department_id = rec.department_id.ids
            company_id = rec.company_id.id
            branch_id = "1=1"
            if rec.branch_id:
                branch_id = "branch_name = {}".format(rec.branch_id.id)
            dept_condition = "1=1"
            if department_id:
                dept_condition = "departments in {}".format(str(tuple(department_id)).replace(',)', ')'))
            date_condition = "1=1"
            if start_date:
                date_condition = "order_date between '{}' and '{}' ".format(start_date, end_date)

            # query = """"""

            # self._cr.execute(query=query)
            # result = self._cr.fetchall()

            # Add serial number condition
            # Add serial number condition - if serial_no is provided, filter by it

            # Add serial number condition
            serial_condition = ""
            if rec.serial_no:
                serial_condition = "AND imei_no = '{}'".format(rec.serial_no)

            dquery = """
                SELECT imei_no FROM field_service
                WHERE imei_no IS NOT NULL 
                AND imei_no != ''
                AND order_date >= '{}'  
                AND order_date <= '{}'  
                AND state = 'confirm'
                AND {}
                AND {}
                {}
                GROUP BY imei_no
                HAVING COUNT(imei_no) > 1
            """.format(start_date.strftime('%Y-%m-%d %H:%M:%S'),
                       end_date.strftime('%Y-%m-%d %H:%M:%S'),
                       date_condition,
                       branch_id,
                       serial_condition)

            self.env.cr.execute(dquery)
            duplicate_imei_list = [row[0] for row in self.env.cr.fetchall()]

            # If specific serial_no is provided but no duplicates found, check if it exists as single record
            if rec.serial_no and not duplicate_imei_list:
                single_query = """
                    SELECT imei_no FROM field_service
                    WHERE imei_no = '{}'
                    AND order_date >= '{}'  
                    AND order_date <= '{}'  
                    AND state = 'confirm'
                    AND {}
                    AND {}
                    LIMIT 1
                """.format(rec.serial_no,
                           start_date.strftime('%Y-%m-%d %H:%M:%S'),
                           end_date.strftime('%Y-%m-%d %H:%M:%S'),
                           date_condition,
                           branch_id)

                self.env.cr.execute(single_query)
                single_result = self.env.cr.fetchall()
                if single_result:
                    duplicate_imei_list = [rec.serial_no]  # Include the specific serial even if not duplicate
            # dquery = """
            #     SELECT imei_no FROM field_service
            #     WHERE imei_no IS NOT NULL
            #     AND imei_no != ''
            #     AND order_date >= '{}'
            #     AND order_date <= '{}'
            #     AND state = 'confirm'
            #     GROUP BY imei_no
            #     HAVING COUNT(imei_no) > 1
            # """.format(start_date.strftime('%Y-%m-%d %H:%M:%S'), end_date.strftime('%Y-%m-%d %H:%M:%S'))
            #
            # self.env.cr.execute(dquery)
            # duplicate_imei_list = [row[0] for row in self.env.cr.fetchall()]
            # total_deplicate = len(duplicate_imei_list)
            # Fetch duplicate records


            thirty_days_before = fields.Datetime.now() - timedelta(days=30)
            all_data_record = {}
            for imei in duplicate_imei_list:
                # Add domain conditions for filtering
                domain = [('imei_no', '=', imei)]
                if department_id:
                    domain.append(('departments', 'in', department_id))
                if rec.branch_id:
                    domain.append(('branch_name', '=', rec.branch_id.id))

                service_records = self.env['field.service'].search(
                    domain, order='id ASC'
                )
                # service_records = self.env['field.service'].search(
                #     [('imei_no', '=', imei)],order='id ASC'  # Order by ID in ascending order (serial-wise)
                # )
                if not service_records:
                    continue
                transaction_log_rec = self.env['service.transaction.log'].search([('service_order_id','in',service_records.ids),('so_delivery_date','!=', False)])
                present_qty = len(transaction_log_rec)

                service_rec = self.env['field.service'].search([('order_date','>=',thirty_days_before),('order_date','<=',start_date),
                                                  ('imei_no', '=', imei),('state','=','confirm')])
                transaction_log_rec_prev = self.env['service.transaction.log'].search([('service_order_id','in',service_rec.ids),
                                                                                  ('so_delivery_date','!=', False)])
                previous_delivery_qty = len(transaction_log_rec_prev)

                total_repair_count = len(service_records)
                in_percent = ((previous_delivery_qty + present_qty) / total_repair_count) * 100 if total_repair_count > 0 else 0

                # Store data safely (handle empty lists)
                all_data_record[imei] = {
                    'department': service_records[0].departments.name if service_records else '',
                    'csc_name': service_records[0].branch_name.name if service_records else '',
                    'warranty_status': service_records[0].warranty_status.name if service_records else '',
                    'first_repair_loc': service_records[-1].branch_name.name if len(service_records) > 1 else '',
                    'deliver_qty': previous_delivery_qty + present_qty,
                    'repeated_sn_received_qty': total_repair_count,
                    'in_percent': in_percent
                }


            if not all_data_record:
                raise UserError("No data found ")

            report_name = 'Serial Wise Repeated Repair Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            repeated_repair = workbook.add_worksheet(report_name)
            repeated_repair.merge_range('E1:K1', 'Serial Wise Repeated Repair Report ', wbf['header'])

            col = 0
            row = 3

            columns_so_invoice_report = [
                ('SL', 5, 1, 0),
                ('Serial No', 15, 1, 0),
                ('Department', 20, 1, 0),
                ('CSC Name', 20, 1, 0),
                ('Warranty Status', 25, 1, 0),
                ('1st time repair location', 25, 1, 0),
                ('(Last month+calculation month) Delivery Qty. ', 25, 1, 0),
                ('Repeated SN Receive Qty. in running', 15, 1, 0),
                ('In %', 25, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_so_invoice_report:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                repeated_repair.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                repeated_repair.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 0
            row += 1
            count = 0
            for imei, values in all_data_record.items():
                count += 1
                repeated_repair.write(row, col, count, wbf['content'])
                repeated_repair.write(row, col+1, imei, wbf['content'])
                repeated_repair.write(row, col+2, values['department'], wbf['content'])
                repeated_repair.write(row, col+3, values['csc_name'], wbf['content'])
                repeated_repair.write(row, col+4, values['warranty_status'], wbf['content'])
                repeated_repair.write(row, col+5, values['first_repair_loc'], wbf['content'])
                repeated_repair.write(row, col+6, values['deliver_qty'], wbf['content'])
                repeated_repair.write(row, col+7, values['repeated_sn_received_qty'], wbf['content'])
                repeated_repair.write(row, col+8, values['in_percent'], wbf['content'])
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

