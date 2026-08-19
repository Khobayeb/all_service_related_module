import base64
import io

from odoo import models
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
import xlsxwriter
import base64
from io import BytesIO
from dateutil import relativedelta
from datetime import datetime
import json


class PrevviousSOLogExcel(models.AbstractModel):
    _name = 'report.usl_service_erp.previous_so_log_report_xlsx'
    _inherit = 'report.report_xlsx.abstract'

    def generate_xlsx_report(self, workbook, data, line):
        def _safe_cell_value(value):
            if value is None:
                return ''
            if isinstance(value, (dict, list)):
                try:
                    return json.dumps(value, ensure_ascii=False)
                except Exception:
                    return str(value)
            return value

        query = """SELECT sf.order_no,sf.order_date,sf.imei_no,COALESCE(rs.repair_status, sf.repair_status) as repair_status,regexp_replace(sf.remark, '<[^>]*>', '', 'g') as so_remark,sf.item_receive_status, 
                            sf.state as so_state, arp.name as engineer_name,ael.assign_date,ael.remarks as assign_engineer_remark, 
                            ael.assign_status1,ael.assign_for,drp.name as diagnosis_repair_engineer,
                            pt.name->>'en_US' as product,sf.invoice,sf.phone,sf.state,ru.login,fsd.name as department_name,ws.name as warranty_status,
                            rp.name as customer,st.name as service_type,rp.name as customer,rb.name as item_receive_branch,
                            sf.product_receive_date,sf.delivery_date,sf.p_delivery_date AS possible_delivery_date, 
                            rp.name as transfer_to,sp.state, rb.name as from_branch,sp.transfer_to_branch,sp.scheduled_date
                            FROM field_service sf
                            LEFT JOIN repair_status rs ON (rs.id = sf.repair_status1)
                            LEFT JOIN diagnosis_repair drs ON (sf.id = drs.order_id)
                            LEFT JOIN res_users dru ON (dru.id =drs.engineer )
                            LEFT JOIN res_Partner drp ON (drp.id = dru.partner_id)
                            LEFT JOIN service_type st ON (st.id = sf.service_type)
                            LEFT JOIN res_branch rb ON (rb.id =sf.item_receive_branch)
                            LEFT JOIN res_partner rp ON (rp.id= sf.customer_id)
                            LEFT JOIN res_users ru ON (ru.id= sf.user_id)
                            LEFT JOIN warranty_status ws ON (ws.id= sf.warranty_status)
                            LEFT JOIN field_service_department fsd ON (fsd.id= sf.departments)
                            LEFT JOIN product_product pp ON (pp.id =sf.product_id )
                            LEFT JOIN product_template pt ON (pt.id = pp.product_tmpl_id)
                            LEFT JOIN assign_engineer_details aed ON (sf.id = aed.order_id)
                            LEFT JOIN assign_engineer_lines ael ON (ael.engineer_id = aed.id)
                            LEFT JOIN res_users aru ON (aru.id =ael.engineer_name )
                            LEFT JOIN stock_picking_rel spr ON (spr.field_service_id = sf.id)
                            LEFT JOIN stock_picking sp ON (sp.id = spr.stock_picking_id)
                            LEFT JOIN res_Partner arp ON (arp.id = aru.partner_id) where sf.id={} """.format(
            line.so_number.id
        )
        self._cr.execute(query=query)
        result = self._cr.fetchall()
        report_name = 'Service Monitoring Report'
        # filename = '%s' % (report_name)
        # fp = BytesIO()
        # workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook)
        worksheet = workbook.add_worksheet(report_name)

        # Add title and date
        from datetime import datetime
        current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Title row
        worksheet.merge_range('A1:AG1', 'Service Order Details', wbf['title_doc'])

        # Date row
        worksheet.merge_range('A2:AG2', f'Report Date: {current_date}', wbf['content_date'])

        # Empty row for spacing
        worksheet.write('A3', '', wbf['content'])

        # columns_group = [
        #     ('SL', 30, 'no', 'no'),
        #     ('Invoice No', 30, 'char', 'char'),
        #     ('BP Amount', 50, 'char', 'char'),
        # ]
        col = 0
        row = 3  # Start from row 3 to account for title and date rows
        worksheet.write(row, col, "SoNumber", wbf['title_doc'])
        worksheet.write(row, col + 1, "OrderDate", wbf['title_doc'])
        worksheet.write(row, col + 2, "ImeiNo", wbf['title_doc'])
        worksheet.write(row, col + 3, "RepairStatus", wbf['title_doc'])
        worksheet.write(row, col + 4, "SoRemark", wbf['title_doc'])
        worksheet.write(row, col + 5, "ItemReceiveStatus", wbf['title_doc'])
        worksheet.write(row, col + 6, "SoState", wbf['title_doc'])
        worksheet.write(row, col + 7, "EngineerName", wbf['title_doc'])
        worksheet.write(row, col + 8, "EngAssignDate", wbf['title_doc'])
        worksheet.write(row, col + 9, "AssignEngRemark", wbf['title_doc'])
        worksheet.write(row, col + 10, "EngAssignStatus", wbf['title_doc'])
        worksheet.write(row, col + 11, "EngAssignFor", wbf['title_doc'])
        worksheet.write(row, col + 12, "EngDiagnosisRepair", wbf['title_doc'])
        # removed DiagnosisRepairState column -> shift subsequent headers left by 1
        worksheet.write(row, col + 13, "Product", wbf['title_doc'])
        worksheet.write(row, col + 14, "Invoice", wbf['title_doc'])
        worksheet.write(row, col + 15, "Phone", wbf['title_doc'])
        worksheet.write(row, col + 16, "State", wbf['title_doc'])
        worksheet.write(row, col + 17, "Login", wbf['title_doc'])
        worksheet.write(row, col + 18, "DepartmentName", wbf['title_doc'])
        worksheet.write(row, col + 19, "WarrantyStatus", wbf['title_doc'])
        worksheet.write(row, col + 20, "Customer", wbf['title_doc'])
        worksheet.write(row, col + 21, "ServiceType", wbf['title_doc'])
        worksheet.write(row, col + 22, "Customer", wbf['title_doc'])
        worksheet.write(row, col + 23, "ItemReceiveBranch", wbf['title_doc'])
        worksheet.write(row, col + 24, "ProductReceiveDate", wbf['title_doc'])
        worksheet.write(row, col + 25, "DeliveryDate", wbf['title_doc'])
        worksheet.write(row, col + 26, "PossibleDeliveryDate", wbf['title_doc'])
        worksheet.write(row, col + 27, "TransferTo", wbf['title_doc'])
        worksheet.write(row, col + 28, "State", wbf['title_doc'])
        worksheet.write(row, col + 29, "FromBranch", wbf['title_doc'])
        worksheet.write(row, col + 30, "TransferToBranch", wbf['title_doc'])
        worksheet.write(row, col + 31, "ScheduledDate", wbf['title_doc'])
        for so_number in result:
            row += 1
            worksheet.write(row, col, _safe_cell_value(so_number[0]))
            worksheet.write(row, col + 1, str(so_number[1]) if so_number[1] else '')
            worksheet.write(row, col + 2, _safe_cell_value(so_number[2]))
            worksheet.write(row, col + 3, _safe_cell_value(so_number[3]))
            worksheet.write(row, col + 4, _safe_cell_value(so_number[4]))
            worksheet.write(row, col + 5, _safe_cell_value(so_number[5]))
            worksheet.write(row, col + 6, _safe_cell_value(so_number[6]))
            worksheet.write(row, col + 7, _safe_cell_value(so_number[7]))
            worksheet.write(row, col + 8, str(so_number[8]) if so_number[8] else '')
            worksheet.write(row, col + 9, _safe_cell_value(so_number[9]))
            worksheet.write(row, col + 10, _safe_cell_value(so_number[10]))
            worksheet.write(row, col + 11, _safe_cell_value(so_number[11]))
            worksheet.write(row, col + 12, _safe_cell_value(so_number[12]))
            # removed DiagnosisRepairState -> shift values left by 1 from here on
            worksheet.write(row, col + 13, _safe_cell_value(so_number[13]))
            worksheet.write(row, col + 14, _safe_cell_value(so_number[14]))
            worksheet.write(row, col + 15, _safe_cell_value(so_number[15]))
            worksheet.write(row, col + 16, _safe_cell_value(so_number[16]))
            worksheet.write(row, col + 17, _safe_cell_value(so_number[17]))
            worksheet.write(row, col + 18, _safe_cell_value(so_number[18]))
            worksheet.write(row, col + 19, _safe_cell_value(so_number[19]))
            worksheet.write(row, col + 20, _safe_cell_value(so_number[20]))
            worksheet.write(row, col + 21, _safe_cell_value(so_number[21]))
            worksheet.write(row, col + 22, _safe_cell_value(so_number[22]))
            worksheet.write(row, col + 23, _safe_cell_value(so_number[23]))
            worksheet.write(row, col + 24, str(so_number[24]) if so_number[24] else '')
            worksheet.write(row, col + 25, str(so_number[25]) if so_number[25] else '')
            worksheet.write(row, col + 26, str(so_number[26]) if so_number[26] else '')
            worksheet.write(row, col + 27, _safe_cell_value(so_number[27]))
            worksheet.write(row, col + 28, _safe_cell_value(so_number[28]))
            worksheet.write(row, col + 29, _safe_cell_value(so_number[29]))
            worksheet.write(row, col + 30, _safe_cell_value(so_number[30]))
            worksheet.write(row, col + 31, str(so_number[31]) if so_number[31] else '')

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
    # def generate_xlsx_report(self, workbook, data, line):
    #     def _safe_cell_value(value):
    #         if value is None:
    #             return ''
    #         if isinstance(value, (dict, list)):
    #             try:
    #                 return json.dumps(value, ensure_ascii=False)
    #             except Exception:
    #                 return str(value)
    #         return value
    #
    #     query = """SELECT sf.order_no,sf.order_date,sf.imei_no,sf.repair_status,sf.remark as so_remark,sf.item_receive_status,
    #                         sf.state as so_state, arp.name as engineer_name,ael.assign_date,ael.remarks as assign_engineer_remark,
    #                         ael.assign_status1,ael.assign_for,drp.name as diagnosis_repair_engineer,drs.state as diagnosis_repair_state,
    #                         pt.name as product,sf.invoice,sf.phone,sf.state,ru.login,fsd.name as department_name,ws.name as warranty_status,
    #                         rp.name as customer,st.name as service_type,rp.name as customer,rb.name as item_receive_branch,
    #                         sf.product_receive_date,sf.delivery_date,sf.p_delivery_date AS possible_delivery_date,
    #                         rp.name as transfer_to,sp.state, rb.name as from_branch,sp.transfer_to_branch,sp.scheduled_date
    #                         FROM field_service sf
    #                         LEFT JOIN diagnosis_repair drs ON (sf.id = drs.order_id)
    #                         LEFT JOIN res_users dru ON (dru.id =drs.engineer )
    #                         LEFT JOIN res_Partner drp ON (drp.id = dru.partner_id)
    #                         LEFT JOIN service_type st ON (st.id = sf.service_type)
    #                         LEFT JOIN res_branch rb ON (rb.id =sf.item_receive_branch)
    #                         LEFT JOIN res_partner rp ON (rp.id= sf.customer_id)
    #                         LEFT JOIN res_users ru ON (ru.id= sf.user_id)
    #                         LEFT JOIN warranty_status ws ON (ws.id= sf.warranty_status)
    #                         LEFT JOIN field_service_department fsd ON (fsd.id= sf.departments)
    #                         LEFT JOIN product_product pp ON (pp.id =sf.product_id )
    #                         LEFT JOIN product_template pt ON (pt.id = pp.product_tmpl_id)
    #                         LEFT JOIN assign_engineer_details aed ON (sf.id = aed.order_id)
    #                         LEFT JOIN assign_engineer_lines ael ON (ael.id = aed.order_id)
    #                         LEFT JOIN res_users aru ON (aru.id =ael.engineer_name )
    #                         LEFT JOIN stock_picking_rel spr ON (spr.field_service_id = sf.id)
    #                         LEFT JOIN stock_picking sp ON (sp.id = spr.stock_picking_id)
    #                         LEFT JOIN res_Partner arp ON (arp.id = aru.partner_id) where sf.id={} """.format(
    #         line.so_number.id
    #         )
    #     self._cr.execute(query=query)
    #     result = self._cr.fetchall()
    #     report_name = 'Service Monitoring Report'
    #     # filename = '%s' % (report_name)
    #     # fp = BytesIO()
    #     # workbook = xlsxwriter.Workbook(fp)
    #     wbf, workbook = self.add_workbook_format(workbook)
    #     worksheet = workbook.add_worksheet(report_name)
    #     # worksheet.merge_range('A2:D3', report_name, wbf['title_doc'])
    #     # columns_group = [
    #     #     ('SL', 30, 'no', 'no'),
    #     #     ('Invoice No', 30, 'char', 'char'),
    #     #     ('BP Amount', 50, 'char', 'char'),
    #     # ]
    #     col = 0
    #     row = 0
    #     worksheet.write(row, col, "SoNumber", wbf['title_doc'])
    #     worksheet.write(row, col + 1, "OrderDate", wbf['title_doc'])
    #     worksheet.write(row, col + 2, "ImeiNo", wbf['title_doc'])
    #     worksheet.write(row, col + 3, "RepairStatus", wbf['title_doc'])
    #     worksheet.write(row, col + 4, "SoRemark", wbf['title_doc'])
    #     worksheet.write(row, col + 5, "ItemReceiveStatus", wbf['title_doc'])
    #     worksheet.write(row, col + 6, "SoState", wbf['title_doc'])
    #     worksheet.write(row, col + 7, "EngineerName", wbf['title_doc'])
    #     worksheet.write(row, col + 8, "EngAssignDate", wbf['title_doc'])
    #     worksheet.write(row, col + 9, "AssignEngRemark", wbf['title_doc'])
    #     worksheet.write(row, col + 10, "EngAssignStatus", wbf['title_doc'])
    #     worksheet.write(row, col + 11, "EngAssignFor", wbf['title_doc'])
    #     worksheet.write(row, col + 12, "EngDiagnosisRepair", wbf['title_doc'])
    #     worksheet.write(row, col + 13, "DiagnosisRepairState", wbf['title_doc'])
    #     worksheet.write(row, col + 14, "Product", wbf['title_doc'])
    #     worksheet.write(row, col + 15, "Invoice", wbf['title_doc'])
    #     worksheet.write(row, col + 16, "Phone", wbf['title_doc'])
    #     worksheet.write(row, col + 17, "State", wbf['title_doc'])
    #     worksheet.write(row, col + 18, "Login", wbf['title_doc'])
    #     worksheet.write(row, col + 19, "DepartmentName", wbf['title_doc'])
    #     worksheet.write(row, col + 20, "WarrantyStatus", wbf['title_doc'])
    #     worksheet.write(row, col + 21, "Customer", wbf['title_doc'])
    #     worksheet.write(row, col + 22, "ServiceType", wbf['title_doc'])
    #     worksheet.write(row, col + 23, "Customer", wbf['title_doc'])
    #     worksheet.write(row, col + 24, "ItemReceiveBranch", wbf['title_doc'])
    #     worksheet.write(row, col + 25, "ProductReceiveDate", wbf['title_doc'])
    #     worksheet.write(row, col + 26, "DeliveryDate", wbf['title_doc'])
    #     worksheet.write(row, col + 27, "PossibleDeliveryDate", wbf['title_doc'])
    #     worksheet.write(row, col + 28, "TransferTo", wbf['title_doc'])
    #     worksheet.write(row, col + 29, "State", wbf['title_doc'])
    #     worksheet.write(row, col + 30, "FromBranch", wbf['title_doc'])
    #     worksheet.write(row, col + 31, "TransferToBranch", wbf['title_doc'])
    #     worksheet.write(row, col + 32, "ScheduledDate", wbf['title_doc'])
    #     for so_number in result:
    #         row += 1
    #         worksheet.write(row, col, _safe_cell_value(so_number[0]))
    #         worksheet.write(row, col + 1, str(so_number[1]) if so_number[1] else '')
    #         worksheet.write(row, col + 2, _safe_cell_value(so_number[2]))
    #         worksheet.write(row, col + 3, _safe_cell_value(so_number[3]))
    #         worksheet.write(row, col + 4, _safe_cell_value(so_number[4]))
    #         worksheet.write(row, col + 5, _safe_cell_value(so_number[5]))
    #         worksheet.write(row, col + 6, _safe_cell_value(so_number[6]))
    #         worksheet.write(row, col + 7, _safe_cell_value(so_number[7]))
    #         worksheet.write(row, col + 8, str(so_number[8]) if so_number[8] else '')
    #         worksheet.write(row, col + 9, _safe_cell_value(so_number[9]))
    #         worksheet.write(row, col + 10, _safe_cell_value(so_number[10]))
    #         worksheet.write(row, col + 11, _safe_cell_value(so_number[11]))
    #         worksheet.write(row, col + 12, _safe_cell_value(so_number[12]))
    #         worksheet.write(row, col + 13, _safe_cell_value(so_number[13]))
    #         worksheet.write(row, col + 14, _safe_cell_value(so_number[14]))
    #         worksheet.write(row, col + 15, _safe_cell_value(so_number[15]))
    #         worksheet.write(row, col + 16, _safe_cell_value(so_number[16]))
    #         worksheet.write(row, col + 17, _safe_cell_value(so_number[17]))
    #         worksheet.write(row, col + 18, _safe_cell_value(so_number[18]))
    #         worksheet.write(row, col + 19, _safe_cell_value(so_number[19]))
    #         worksheet.write(row, col + 20, _safe_cell_value(so_number[20]))
    #         worksheet.write(row, col + 21, _safe_cell_value(so_number[21]))
    #         worksheet.write(row, col + 22, _safe_cell_value(so_number[22]))
    #         worksheet.write(row, col + 23, _safe_cell_value(so_number[23]))
    #         worksheet.write(row, col + 24, _safe_cell_value(so_number[24]))
    #         worksheet.write(row, col + 25, str(so_number[25]) if so_number[25] else '')
    #         worksheet.write(row, col + 26, str(so_number[26]) if so_number[26] else '')
    #         worksheet.write(row, col + 27, str(so_number[27]) if so_number[27] else '')
    #         worksheet.write(row, col + 28, _safe_cell_value(so_number[28]))
    #         worksheet.write(row, col + 29, _safe_cell_value(so_number[29]))
    #         worksheet.write(row, col + 30, _safe_cell_value(so_number[30]))
    #         worksheet.write(row, col + 31, _safe_cell_value(so_number[31]))
    #         worksheet.write(row, col + 32, str(so_number[32]) if so_number[32] else '')
    #
    # def add_workbook_format(self, workbook):
    #     colors = {
    #         'white_orange': '#FFFFDB',
    #         'orange': '#FFC300',
    #         'red': '#FF0000',
    #         'yellow': '#F6FA03',
    #     }
    #
    #     wbf = {}
    #     wbf['header'] = workbook.add_format(
    #         {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
    #     wbf['header'].set_border()
    #
    #     wbf['header_orange'] = workbook.add_format(
    #         {'bold': 1, 'align': 'center', 'bg_color': colors['orange'], 'font_color': '#000000',
    #          'font_name': 'Georgia'})
    #     wbf['header_orange'].set_border()
    #
    #     wbf['header_yellow'] = workbook.add_format(
    #         {'bold': 1, 'align': 'center', 'bg_color': colors['yellow'], 'font_color': '#000000',
    #          'font_name': 'Georgia'})
    #     wbf['header_yellow'].set_border()
    #
    #     wbf['header_no'] = workbook.add_format(
    #         {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
    #     wbf['header_no'].set_border()
    #     wbf['header_no'].set_align('vcenter')
    #
    #     wbf['footer'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
    #
    #     wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
    #     wbf['content_datetime'].set_left()
    #     wbf['content_datetime'].set_right()
    #
    #     wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
    #     wbf['content_date'].set_left()
    #     wbf['content_date'].set_right()
    #
    #     wbf['title_doc'] = workbook.add_format({
    #         'bold': True,
    #         'align': 'center',
    #         # 'valign': 'vcenter',
    #         'font_size': 11,
    #         'font_name': 'Georgia',
    #     })
    #
    #     wbf['company'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
    #     wbf['company'].set_font_size(11)
    #
    #     wbf['content'] = workbook.add_format()
    #     wbf['content'].set_left()
    #     wbf['content'].set_right()
    #
    #     wbf['content_float'] = workbook.add_format(
    #         {'align': 'right', 'num_format': '#,##0.00', 'font_name': 'Georgia'})
    #     wbf['content_float'].set_right()
    #     wbf['content_float'].set_left()
    #
    #     wbf['content_number'] = workbook.add_format(
    #         {'align': 'right', 'num_format': '#,##0', 'font_name': 'Georgia'})
    #     wbf['content_number'].set_right()
    #     wbf['content_number'].set_left()
    #
    #     wbf['content_percent'] = workbook.add_format(
    #         {'align': 'right', 'num_format': '0.00%', 'font_name': 'Georgia'})
    #     wbf['content_percent'].set_right()
    #     wbf['content_percent'].set_left()
    #
    #     wbf['total_float'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'right', 'num_format': '#,##0.00',
    #          'font_name': 'Georgia'})
    #     wbf['total_float'].set_top()
    #     wbf['total_float'].set_bottom()
    #     wbf['total_float'].set_left()
    #     wbf['total_float'].set_right()
    #
    #     wbf['total_number'] = workbook.add_format(
    #         {'align': 'right', 'bg_color': colors['white_orange'], 'bold': 1, 'num_format': '#,##0',
    #          'font_name': 'Georgia'})
    #     wbf['total_number'].set_top()
    #     wbf['total_number'].set_bottom()
    #     wbf['total_number'].set_left()
    #     wbf['total_number'].set_right()
    #
    #     wbf['total'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'center', 'font_name': 'Georgia'})
    #     wbf['total'].set_left()
    #     wbf['total'].set_right()
    #     wbf['total'].set_top()
    #     wbf['total'].set_bottom()
    #
    #     wbf['total_float_yellow'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['yellow'], 'align': 'right', 'num_format': '#,##0.00',
    #          'font_name': 'Georgia'})
    #     wbf['total_float_yellow'].set_top()
    #     wbf['total_float_yellow'].set_bottom()
    #     wbf['total_float_yellow'].set_left()
    #     wbf['total_float_yellow'].set_right()
    #
    #     wbf['total_number_yellow'] = workbook.add_format(
    #         {'align': 'right', 'bg_color': colors['yellow'], 'bold': 1, 'num_format': '#,##0',
    #          'font_name': 'Georgia'})
    #     wbf['total_number_yellow'].set_top()
    #     wbf['total_number_yellow'].set_bottom()
    #     wbf['total_number_yellow'].set_left()
    #     wbf['total_number_yellow'].set_right()
    #
    #     wbf['total_yellow'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['yellow'], 'align': 'center', 'font_name': 'Georgia'})
    #     wbf['total_yellow'].set_left()
    #     wbf['total_yellow'].set_right()
    #     wbf['total_yellow'].set_top()
    #     wbf['total_yellow'].set_bottom()
    #
    #     wbf['total_float_orange'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['orange'], 'align': 'right', 'num_format': '#,##0.00',
    #          'font_name': 'Georgia'})
    #     wbf['total_float_orange'].set_top()
    #     wbf['total_float_orange'].set_bottom()
    #     wbf['total_float_orange'].set_left()
    #     wbf['total_float_orange'].set_right()
    #
    #     wbf['total_number_orange'] = workbook.add_format(
    #         {'align': 'right', 'bg_color': colors['orange'], 'bold': 1, 'num_format': '#,##0',
    #          'font_name': 'Georgia'})
    #     wbf['total_number_orange'].set_top()
    #     wbf['total_number_orange'].set_bottom()
    #     wbf['total_number_orange'].set_left()
    #     wbf['total_number_orange'].set_right()
    #
    #     wbf['total_orange'] = workbook.add_format(
    #         {'bold': 1, 'bg_color': colors['orange'], 'align': 'center', 'font_name': 'Georgia'})
    #     wbf['total_orange'].set_left()
    #     wbf['total_orange'].set_right()
    #     wbf['total_orange'].set_top()
    #     wbf['total_orange'].set_bottom()
    #
    #     wbf['header_detail_space'] = workbook.add_format({'font_name': 'Georgia'})
    #     wbf['header_detail_space'].set_left()
    #     wbf['header_detail_space'].set_right()
    #     wbf['header_detail_space'].set_top()
    #     wbf['header_detail_space'].set_bottom()
    #
    #     wbf['header_detail'] = workbook.add_format({'bg_color': '#E0FFC2', 'font_name': 'Georgia'})
    #     wbf['header_detail'].set_left()
    #     wbf['header_detail'].set_right()
    #     wbf['header_detail'].set_top()
    #     wbf['header_detail'].set_bottom()
    #
    #     return wbf, workbook