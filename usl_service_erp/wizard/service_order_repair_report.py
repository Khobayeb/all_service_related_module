# -*- coding: utf-8 -*-
from xlsxwriter import workbook

from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime, timedelta
from odoo.exceptions import UserError,ValidationError
from odoo.tools import html2plaintext


class ServiceOrderRepairReport(models.TransientModel):
    _name = "service.order.repair.report"
    _description = "Service Order Repair Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.today)
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)
    engineer_wise = fields.Boolean(string="Engineer Wise")



    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'branch_id':self.branch_id,
                'company_id':self.company_id,
                'department_id':self.department_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']

        # Build dynamic WHERE conditions based on wizard filters
        where_clauses = [
            "rs.is_closed = false",
            "(dsl.diagnosis_status in ('progress', 'complete') or ap.consume_qty = 0 or dsl.customer_confirmation = 'confirmed')",
            "fs.order_date::DATE between %s and %s",
        ]
        params = [start_date, end_date]

        # Optional filters
        if branch_id:
            where_clauses.append("fs.branch_name = %s")
            params.append(branch_id.id)
        if company_id:
            where_clauses.append("fs.company_id = %s")
            params.append(company_id.id)
        if department_id:
            where_clauses.append("fs.departments = %s")
            params.append(department_id.id)

        where_sql = " AND ".join(where_clauses)

        query = f"""select 
fs.order_date as order_date, --0
fs.order_no as service_order_ref,--1
rb.name as csc_name,--2
o_rb.name as current_position,--3
spl.name as service_item_imei_no,--4
aprt.defective_sno as deffective_imei,--5
ws.name as warranty_status,--6
ou.name as department,--7
rpdeal.name as dealer,--8
cust_rp.name as customer_name,--9
fs.visitor_name as visitor_name,--10
fs.phone as customer_phone_no,--11
fs.visitor_phone as visitor_phone,--12
fs.email as customer_mail,--13
fs.visitor_email as visitor_email,--14
pt.name as product,--15
--pt.detailed_type as product_type,--16
pt.type as product_type,--16
pb.name as product_brand,--17
pm.name as product_model,--18
rprcv.name as receive_by,--19
STRING_AGG(syt.symptom, ', ') AS customer_symptoms,--20
fs.product_receive_date as dpt_rcv_date,--21
psol.possible_solution as solution_type,--22
rp.name as repaired_by,--23
e_branch.name as engineer_location,--24
rs.repair_status as repair_status,--25

STRING_AGG(dspt.name ->> 'en_US', ', ') AS consumed_parts,--26
(qa.ready_to_del_date-sprcv.scheduled_date) as repair_tat,--27
fs.so_transfer as transfer_status,--28
rpdel.name as delivery_by,--29
fs.delivery_date as delivery_date,--30
rpc.name as customer_type,--31
styp.name as service_type,--32
cust_rp.city as customer_city,--33
rcst.name as customer_state,--34
rcu.name as customer_country,--35
fs.remark as customer_remark,--36
eo.engineer_observation as 	engineer_remarks,--37
COUNT(fs_sub.id) AS imei_count_last_30_days,--38
	bp.payment_date as collection_date, --39
rpbp.name as collection_by, --40
'' as repair_at_csc --41


from field_service as fs
left join symptoms_lines syl on syl.order_id = fs.id
left join symptoms_type syt on syt.id = syl.symptoms
LEFT JOIN field_service AS fs_sub
    ON fs.imei_no = fs_sub.imei_no
    AND fs_sub.order_date BETWEEN fs.order_date - INTERVAL '30 days' AND fs.order_date

left join repair_status as rs on rs.id = fs.repair_status1
left join diagnosis_repair as ds on ds.order_id = fs.id
left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = ds.id
left join add_part aprt on aprt.diagnosis_id = ds.id
--left join add_part_stock_production_lot_rel apspl on apspl.add_part_id = aprt.id
left join add_part_stock_lot_rel apspl on apspl.add_part_id = aprt.id
--left join stock_production_lot spl on spl.id = apspl.stock_production_lot_id
left join stock_lot spl on spl.id = apspl.stock_lot_id
left join quality_assurance qa on qa.order_id = fs.id
left join res_users as rudel on rudel.id=fs.delivery_by
left join res_partner as rpdel on rpdel.id = rudel.partner_id
left join so_item_consumption soit on soit.diagnosis_id = ds.id
left join product_product dspp on dspp.id = soit.product_id
left join product_template as dspt on dspt.id = dspp.product_tmpl_id
left join possible_solution_lines psol on psol.id = dsl.possible_solution
left join res_partner_category rpc on rpc.id = fs.customer_group
left join service_type styp on styp.id = fs.service_type
--pending parts
left join add_part as ap on ap.diagnosis_id = ds.id
left join product_product as ap_pp on ap_pp.id = ap.part_id
left join product_template as ap_pt on ap_pt.id = ap_pp.product_tmpl_id
--parts query
left join usl_purchase_requisition as upr on upr.part_line_id = ap.id
-- engineer remarks
left join engineer_observation as eo on eo.id = dsl.engineer_observation
left join warranty_status as ws on ws.id = fs.warranty_status
left join product_product as pp on pp.id = fs.product_id
left join product_template as pt on pt.id = pp.product_tmpl_id
left join product_brand pb ON pb.id = pt.brand_id
left join product_model pm on pm.id = pt.product_model_id
left join operating_unit as ou on ou.id = fs.departments
left join res_branch as rb on rb.id = fs.branch_name
left join res_branch as o_rb on o_rb.id = fs.origin_branch
LEFT JOIN res_partner AS cust_rp ON fs.customer_id = cust_rp.id 
left join res_country rcu on rcu.id = cust_rp.country_id
left join res_country_state rcst on rcst.id = cust_rp.state_id
left join assign_engineer_details as aed on fs.id=aed.order_id
left join assign_engineer_lines as ael on ael.engineer_id=aed.id
left join res_users as ru on ru.id=ael.engineer_name
left join res_partner as rp on rp.id = ru.partner_id
left join res_branch as e_branch on e_branch.id = ru.branch_id
left join res_partner rpdeal on rpdeal.id = fs.retail
left join service_id sircv on sircv.field_service_id = fs.id
left join stock_picking sprcv on sprcv.id = sircv.stock_picking_id and sprcv.custom_operation_receive = 'true'
left join res_users as rurcv on rurcv.id=sprcv.create_uid
left join res_partner as rprcv on rprcv.id = rurcv.partner_id
left join stock_picking_rel sprel on sprel.field_service_id = fs.id
left join stock_picking spdel on spdel.id = sprel.stock_picking_id
left join batch_payment bp on bp.service_order_id = fs.id
left join res_users as rubp on rubp.id=bp.collected_by
left join res_partner as rpbp on rpbp.id = rubp.partner_id


where {where_sql}

group by
fs.order_date,
fs.order_no,
rb.name,
o_rb.name,
spl.name,
aprt.defective_sno,
 ws.name,
ou.name,
rpdeal.name,
cust_rp.name,
fs.visitor_name,
fs.phone,
fs.visitor_phone,
fs.email,
fs.visitor_email,
pt.name,
--pt.detailed_type,
pt.type,
pb.name,
pm.name,
rprcv.name,
sprcv.scheduled_date,
fs.product_receive_date ,
psol.possible_solution,
rp.name,
e_branch.name,
rs.repair_status,
fs.so_transfer,
rpdel.name ,
fs.delivery_date,
rpc.name,
styp.name,
cust_rp.city,
rcst.name,
rcu.name,
fs.remark,
eo.engineer_observation,
qa.ready_to_del_date,
bp.payment_date,
rpbp.name""".format(start_date.strftime(DATETIME_FORMAT),
                                                                                end_date.strftime(DATETIME_FORMAT))
        self._cr.execute(query, params)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'Service Order Repair Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Service Order Repair Report', wbf['header'])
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
        worksheet.set_column(col + 17, col + 17, 20)
        worksheet.set_column(col + 18, col + 18, 20)
        worksheet.set_column(col + 19, col + 19, 20)
        worksheet.set_column(col + 20, col + 20, 20)
        worksheet.set_column(col + 21, col + 21, 20)
        worksheet.set_column(col + 22, col + 22, 20)
        worksheet.set_column(col + 23, col + 23, 20)
        worksheet.set_column(col + 24, col + 24, 20)
        worksheet.set_column(col + 25, col + 25, 20)
        worksheet.set_column(col + 26, col + 26, 20)
        worksheet.set_column(col + 27, col + 27, 20)
        worksheet.set_column(col + 28, col + 28, 20)
        worksheet.set_column(col + 29, col + 29, 20)
        worksheet.set_column(col + 30, col + 30, 20)
        worksheet.set_column(col + 31, col + 31, 20)
        worksheet.set_column(col + 32, col + 32, 20)
        worksheet.set_column(col + 33, col + 33, 20)
        worksheet.set_column(col + 34, col + 34, 20)
        worksheet.set_column(col + 35, col + 35, 20)
        worksheet.set_column(col + 36, col + 36, 20)
        worksheet.set_column(col + 37, col + 37, 20)
        worksheet.set_column(col + 38, col + 38, 20)
        worksheet.set_column(col + 39, col + 39, 20)
        worksheet.set_column(col + 40, col + 40, 20)
        worksheet.set_column(col + 41, col + 41, 20)
        worksheet.set_column(col + 42, col + 42, 20)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Service Order Date", wbf['header_orange'])
        worksheet.write(row, col + 2, "Service Order No", wbf['header_orange'])
        worksheet.write(row, col + 3, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 4, "Current Position of SO", wbf['header_orange'])
        worksheet.write(row, col + 5, "IMEI/Serial No", wbf['header_orange'])
        worksheet.write(row, col + 6, "Defective IMEI", wbf['header_orange'])
        worksheet.write(row, col + 7, "Warranty Status", wbf['header_orange'])
        worksheet.write(row, col + 8, "Department", wbf['header_orange'])
        worksheet.write(row, col + 9, "Dealer", wbf['header_orange'])
        worksheet.write(row, col + 10, "Customer/Company Name", wbf['header_orange'])
        worksheet.write(row, col + 11, "Visitor Name", wbf['header_orange'])
        worksheet.write(row, col + 12, "Customer/Company Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 13, "Visitor Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 14, "Customer/Company Email", wbf['header_orange'])
        worksheet.write(row, col + 15, "Visitor Email", wbf['header_orange'])
        worksheet.write(row, col + 16, "Product", wbf['header_orange'])
        worksheet.write(row, col + 17, "Product Type", wbf['header_orange'])
        worksheet.write(row, col + 18, "Product Brand", wbf['header_orange'])
        worksheet.write(row, col + 19, "Product Model", wbf['header_orange'])
        worksheet.write(row, col + 20, "Receive By", wbf['header_orange'])
        worksheet.write(row, col + 21, "Customer Reported Problems", wbf['header_orange'])
        worksheet.write(row, col + 22, "Department Received Date", wbf['header_orange'])
        worksheet.write(row, col + 23, "Solution Type", wbf['header_orange'])
        worksheet.write(row, col + 24, "Repaired by", wbf['header_orange'])
        worksheet.write(row, col + 25, "Engineer Location", wbf['header_orange'])
        worksheet.write(row, col + 26, "Repair Status", wbf['header_orange'])
        worksheet.write(row, col + 27, "Consumed Parts", wbf['header_orange'])
        worksheet.write(row, col + 28, "Repair TAT (Ready to Deliver - Scheduled)", wbf['header_orange'])
        worksheet.write(row, col + 29, "Transfer Status", wbf['header_orange'])
        worksheet.write(row, col + 30, "Delivery by", wbf['header_orange'])
        worksheet.write(row, col + 31, "Delivery Date", wbf['header_orange'])
        worksheet.write(row, col + 32, "Customer Type", wbf['header_orange'])
        worksheet.write(row, col + 33, "Service Type", wbf['header_orange'])
        worksheet.write(row, col + 34, "Customer City", wbf['header_orange'])
        worksheet.write(row, col + 35, "Customer State", wbf['header_orange'])
        worksheet.write(row, col + 36, "Customer Country", wbf['header_orange'])
        worksheet.write(row, col + 37, "Customer Remark", wbf['header_orange'])
        worksheet.write(row, col + 38, "Engineer Remarks", wbf['header_orange'])
        worksheet.write(row, col + 39, "Repeated Times in last 30 days", wbf['header_orange'])
        worksheet.write(row, col + 40, "Collection Date", wbf['header_orange'])
        worksheet.write(row, col + 41, "Collection by", wbf['header_orange'])
        worksheet.write(row, col + 42, "Repair at CSC", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            date_format = workbook.add_format({'num_format': 'yyyy-mm-dd'})  # or your preferred format

            worksheet.write(row, col + 1, value[0] or '', date_format)
            worksheet.write(row, col + 2, value[1] or '')
            worksheet.write(row, col + 3, value[2] or '')
            worksheet.write(row, col + 4, value[3] or '')
            worksheet.write(row, col + 5, value[4] or '')
            worksheet.write(row, col + 6, value[5] or '')
            worksheet.write(row, col + 7, value[6] or '')
            worksheet.write(row, col + 8, value[7] or '')
            worksheet.write(row, col + 9, value[8] or '')
            worksheet.write(row, col + 10, value[9] or '')
            worksheet.write(row, col + 11, value[10] or '')
            worksheet.write(row, col + 12, value[11] or '')
            worksheet.write(row, col + 13, value[12] or '')
            worksheet.write(row, col + 14, value[13] or '')
            worksheet.write(row, col + 15, value[14] or '')
            # Product (handle translated name dict)
            product_name = value[15].get('en_US') if isinstance(value[15], dict) else value[15]
            worksheet.write(row, col + 16, product_name or '')
            worksheet.write(row, col + 17, value[16] or '')
            worksheet.write(row, col + 18, value[17] or '')
            worksheet.write(row, col + 19, value[18] or '')
            worksheet.write(row, col + 20, value[19] or '')
            worksheet.write(row, col + 21, value[20] or '')
            worksheet.write(row, col + 22, value[21] or '', date_format)
            worksheet.write(row, col + 23, value[22] or '')
            worksheet.write(row, col + 24, value[23] or '')
            worksheet.write(row, col + 25, value[24] or '')
            worksheet.write(row, col + 26, value[25] or '')
            worksheet.write(row, col + 27, value[26] or '')
            if value[27]:
                tat_total_seconds = value[27].total_seconds()  # Total seconds of TAT
                days = tat_total_seconds // 86400  # Calculate full days


                # Format the TAT as "XX days HH:MM:SS"
                tat_str = f"{int(days)} days"
            else:
                tat_str = "0 days "  # Default if no TAT value
            worksheet.write(row, col + 28, tat_str)
            worksheet.write(row, col + 29, 'False' if not value[28] else 'True')
            worksheet.write(row, col + 30, value[29] or '')
            worksheet.write(row, col + 31, value[30] or '', date_format)
            # Customer Type (may be a translated dict)
            customer_type = value[31].get('en_US') if isinstance(value[31], dict) else value[31]
            worksheet.write(row, col + 32, customer_type or '')
            # Service Type, City, State, Country may also be translated dicts
            service_type = value[32].get('en_US') if isinstance(value[32], dict) else value[32]
            customer_city = value[33].get('en_US') if isinstance(value[33], dict) else value[33]
            customer_state = value[34].get('en_US') if isinstance(value[34], dict) else value[34]
            customer_country = value[35].get('en_US') if isinstance(value[35], dict) else value[35]

            worksheet.write(row, col + 33, service_type or '')
            worksheet.write(row, col + 34, customer_city or '')
            worksheet.write(row, col + 35, customer_state or '')
            worksheet.write(row, col + 36, customer_country or '')
            worksheet.write(row, col + 37, html2plaintext(value[36]) if value[36] else '')
            worksheet.write(row, col + 38, value[37] or '')
            worksheet.write(row, col + 39, value[38] or 0)
            worksheet.write(row, col + 40, value[39] or '', date_format)
            worksheet.write(row, col + 41, value[40] or '')
            worksheet.write(row, col + 42, value[41] or '')
            # worksheet.write(row, col+14, value[12])
            # if value[13]:
            #     tat_total_seconds = value[13].total_seconds()  # Total seconds of TAT
            #     days = tat_total_seconds // 86400  # Calculate full days
            #
            #
            #     # Format the TAT as "XX days HH:MM:SS"
            #     tat_str = f"{int(days)} days"
            # else:
            #     tat_str = "0 days "  # Default if no TAT value
            #
            # worksheet.write(row, col + 14, tat_str)
            # # amnt = 0
            # # if value[15] and value[4] == value[14]:
            # #     amnt = value[15]
            # worksheet.write(row, col+15, value[15])
            # worksheet.write(row, col+16, value[16])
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

    def excel_date_to_datetime(serial):
        base_date = datetime(1899, 12, 30)
        return base_date + datetime(days=serial)