# -*- coding: utf-8 -*-
from xlsxwriter import workbook

# from custom_module.usl_hrm_restful.common import default
from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from dateutil import relativedelta
from datetime import datetime
from odoo.exceptions import UserError,ValidationError
from odoo.tools import html2plaintext


class ServiceOrderDeliveryReportWizard(models.TransientModel):
    _name = "service.order.delivery.report.wizard"
    _description = "Service Order Delivery Report Wizard"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.today)
    is_receive = fields.Boolean(string="Receive Report", default=True)
    is_delivery = fields.Boolean(string="Delivery Report", default=True)
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    employee_id = fields.Many2many('hr.employee', 'he_so_rel',string="Employees")
    department_id = fields.Many2many('operating.unit', 'so_ou_rel',string="Department")
    employee_wise = fields.Boolean(string="Employee Wise")
    department_wise = fields.Boolean(string="Department Wise")

    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    # @api.constrains('is_receive', 'is_delivery')
    # def _check_report_type(self):
    #     for record in self:
    #         if not record.is_receive and not record.is_delivery:
    #             raise ValidationError("You must select either 'Receive Report' or 'Delivery Report'.")
    #         if record.is_receive and record.is_delivery:
    #             raise ValidationError("You cannot select both 'Receive Report' and 'Delivery Report' at the same time.")

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'is_receive':self.is_receive,
                'is_delivery':self.is_delivery,
                'branch_id': self.branch_id,
                'company_id': self.company_id,
                'department_id': self.department_id,
                'employee_wise': self.employee_wise,
                'department_wise': self.department_wise,
                'employee_id': self.employee_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        is_receive = data['form']['is_receive']
        is_delivery = data['form']['is_delivery']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        employee_wise = data['form']['employee_wise']
        department_wise = data['form']['department_wise']
        employee_id = data['form']['employee_id']
        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        where_employee_id = "1=1"
        where_date_check = "1=1"
        if is_receive:
            where_rcv_del = "slog.receive_by is not NULL"
        if is_delivery:
            where_rcv_del = "slog.so_delivery_by is not NULL"
        if branch_id:
            where_branch_id = " fs.so_created_branch in %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        if company_id:
            where_company_id = " fs.company_id = %s" % str(company_id.id)
        if department_id:
            where_department_id = " quant.product_id in %s" % str(tuple(department_id.ids)).replace(',)', ')')

        query = """select 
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


    where rs.is_closed=false and
    (dsl.diagnosis_status in ('progress', 'complete') or ap.consume_qty = 0 
    or dsl.customer_confirmation='confirmed') 
    """
        # if is_receive:
        # query += """and fs.order_date::DATE between '{}' and '{}'""".format(start_date.strftime(DATETIME_FORMAT),
        #                                                                     end_date.strftime(DATETIME_FORMAT))
        # if is_delivery:
        query += """and fs.order_date::DATE between '{}' and '{}'""".format(start_date.strftime(DATETIME_FORMAT),
                                                                                end_date.strftime(DATETIME_FORMAT))
        where_department_id = " ou.id in %s" % str(tuple(department_id.ids)).replace(',)', ')')
        if employee_id:
            employee_user_ids = tuple(employee_id.mapped('user_id').ids)
            where_employee_id = " slog.receive_by IN %s" % str(tuple(employee_user_ids)).replace(',)', ')')
        # if is_receive:
        #     where_date_check = """slog.receive_date::DATE between '{}' and '{}'""".format(start_date.strftime(DATETIME_FORMAT),
        #                                                                         end_date.strftime(DATETIME_FORMAT))
        # if is_delivery:
        #     where_date_check = """slog.so_delivery_date::DATE between '{}' and '{}'""".format(start_date.strftime(DATETIME_FORMAT),
        #                                                                         end_date.strftime(DATETIME_FORMAT))

        query = """select 
            fs.order_date as so_date,
            fs.order_no as so_name,
            '' as sub_service_order,
            rb.name as csc_name,
            crb.name as current_position,
            ws.name as warranty_status,
            ou.name as department,
            rp.name as dealer,
            crp.name as customer,
            fs.visitor_name as visitor_name,
            fs.phone as customer_phone,
            fs.visitor_phone as visitor_phone,
            fs.email as customer_mail,
            fs.visitor_email as visitor_email,
            pt.name as product,
            fs.imei_no as imei_no,
            '' as new_imei,
            slog.repeated_time_in_last_30_days as days_30_repeat,
            pb.name as brand,
            --pt.detailed_type as product_type,
            pt.type as product_type,
            pm.name as model,
            slog.receive_by_name as receive_by,
            slog.symptoms_name as customer_reported_problems,
            slog.dept_received_date_time as dept_rcv_date,
            slog.assign_to_engineer_by_name as assign_to_engineer_by,
            slog.assign_to_engineer_date as assign_eng_date,
            slog.assign_engineer_user_name as assigned_eng_name,
            slog.diagnosis_by_name as diagnosis_by,
            slog.diagnosis_date_time as diagnosis_date,
            eo.engineer_observation as eng_rep_problem,
            st.name as solution_type,
            slog.repair_by_name as repair_by,
            slog.diagnosis_engineer_location_name as engineer_location,
            drl.learner_id as engineer_id,
            slog.repair_status_name as repair_status,
            slog.diagnosis_engineer_location_name as repair_location,
            slog.sent_to_qc_date_time as sent_to_qc_date,
            slog.qc_received_by_name as qc_receive_by,
            slog.qc_received_date_time as qc_rcv_date,
            slog.qc_engineer_name as qc_engineer_name,
            slog.qc_passed_date_time as qc_pass_date,
            slog.qa_return_date as qa_return_date,
            slog.qa_return_received_by_dept_date as qa_return_received_by_dept_date,
            slog.qc_fail_reason as qc_fail_reason,
            slog.qc_sent_to_csc_date_time as qc_sent_to_csc_date_time,
            slog.csc_received_from_qc_date_time as csc_received_from_qc_date_time,
            slog.parts_query_no as parts_query_no,
            slog.parts_query_date_time as parts_query_date_time,
            slog.price_quotation_sent_date as price_quotation_sent_date,
            slog.price_quotation_sent_to_cx_date_time as price_quotation_sent_to_cx_date_time,
            slog.customer_consent_date_time as customer_consent_date_time,
            slog.purchase_approval_raise_by_name as  purchase_approval_raise_by,
            slog.purchase_approval_date as purchase_approval_raise_date,
            slog.purchase_approval_approve_by_name as purchase_approval_approve_by,
            slog.purchase_approval_approve_date as purchase_approval_approve_date,
            slog.part_claim_order_number as part_claim_order_number,
            slog.parts_order_requester_name as parts_order_requester,
            slog.parts_order_claim_date as parts_claim_date,
            slog.parts_received_date as parts_received_date,
            slog.consumed_parts_name as consumed_parts_name,
            slog.eta as eta,
            slog.repair_tat_ready_for_qc as repair_tat_ready_for_qc,
            slog.repair_tat_ready_for_delivery as repair_tat_ready_for_delivery,
            slog.qc_tat as qc_tat,
            slog.qc_to_csc_tat as qc_to_csc_tat,
            slog.price_quotation_sent_by_dept_date as price_quotation_sent_by_dept_date,
            '' as price_quoat_concern_team_date,
            slog.customer_consent_date_time as customer_approval_date,
            slog.tat_failure_reasons as tat_failure_reasons,
            slog.product_return_reason as product_return_reason,
            slog.return_approve_date_time as return_approve_date_time,
            slog.return_approve_by_name as return_approve_by_name,
            slog.return_approve_date_time as return_approve_date_time,
            slog.transfer_status as transfer_status,
            slog.csc_transfer_by_name as csc_transfer_by_name,
            slog.csc_transfer_no as csc_transfer_no,
            slog.csc_transfer_date as csc_transfer_date,
            slog.ho_transfer_received_by_name as ho_transfer_received_by_name,
            slog.ho_transfer_received_no as ho_transfer_received_no,
            slog.ho_transfer_received_date as ho_transfer_received_date,
            extract (day from slog.ho_transfer_received_date-slog.csc_transfer_date) as csc_transfer_delay,
            slog.ho_transfer_by_name as ho_transfer_by_name,
            slog.ho_transfer_no as ho_transfer_no,
            slog.ho_transfer_date as ho_transfer_date,
            slog.csc_transfer_received_by_name as csc_transfer_received_by,
            slog.csc_transfer_received_no as csc_transfer_received_no,
            slog.csc_transfer_received_date as csc_transfer_received_date,
            extract (day from slog.csc_transfer_received_date-slog.ho_transfer_date) as ho_transfer_delay,
            slog.so_delivery_no as so_delivery_no,
            slog.so_delivery_by_name as so_delivery_by_name,
            slog.so_delivery_date as so_delivery_date,
            extract (day from slog.so_delivery_date-slog.repair_date_time) as delivery_tat_from_repair_date,
            extract (day from slog.so_delivery_date-fs.order_date) as delivery_tat_from_repair_date,
            extract (day from slog.so_delivery_date-slog.so_ready_to_delivery_date_time) as age_from_ready_to_delivery,
            sert.name as service_type,
            fs.severity as severity,
            rpc.name as customer_type,
            slog.customer_advance_pay_amount as customer_advance_pay_amount,
            slog.service_order_invoice_no as service_order_invoice_no,
            slog.service_order_invoice_date as service_order_invoice_date,
            slog.service_order_invoice_generated_by_name as service_order_invoice_generated_by,
            slog.service_order_invoice_approve_by_name as service_order_invoice_approve_by_name,
            slog.service_order_invoice_approve_date as service_order_invoice_approve_date,
            slog.service_order_invoice_date as service_order_invoice_date,
            slog.service_charge as service_charge,
            slog.total_parts_bill as total_parts_bill,
            slog.total_received_amount as total_received_amount,
            slog.discount_amount as discount_amount,
            '' as campaign_name,
            '' as campaign_discount,
            slog.qms_token as qms_token,
            crp.city || ', ' || rcs.name || ', ' || rc.name as customer_address,
            sui.overall_rating as csat_score,
            sui.reason as reason_behind_dsat,
            '' as survey_call_by,
            '' as survey_date,
            '' as product_sales_date_as_per_STBL_erp,
            '' as courier_cn,
            slog.collection_id_logistic_support as collection_id_logistic_support,
            slog.assign_for_collection_date as assign_for_collection_date,
            slog.collection_date as collection_date,
            slog.collection_by as collection_by,
            slog.handover_to_csc_date as handover_to_csc_date,
            slog.collection_note as collection_note,
            slog.remarks as remarks

        from service_transaction_log as slog
        left join field_service fs on fs.id = slog.service_order_id
        left join res_branch rb on rb.id = fs.so_created_branch
        left join res_branch crb on crb.id = fs.branch_name
        left join warranty_status ws on ws.id=fs.warranty_status
        left join operating_unit ou on ou.id=fs.departments
        left join res_partner rp on rp.id=fs.retail
        left join res_partner crp on crp.id=fs.customer_id
        left join product_product pp on pp.id=fs.product_id
        left join product_template pt on pt.id = pp.product_tmpl_id
        left join product_brand pb on pb.id = pt.brand_id
        left join product_model pm on pm.id = pt.product_model_id
        left join diagnosis_repair dr on dr.order_id=fs.id
        left join diagnosis_repair_lines drl on drl.diagnosis_repair=dr.id
        left join engineer_observation eo on eo.id=drl.engineer_observation
        left join solution_type st on st.id = drl.solution_type
        left join service_type sert on sert.id = fs.service_type
        left join res_partner_category rpc on rpc.id = fs.customer_group
        left join res_country_state rcs on rcs.id=crp.state_id
        left join res_country rc on rc.id=crp.country_id
        left join survey_user_input sui on sui.so_id = fs.id
        where {} and {} and {} and {} and {}
    """.format(where_date_check, where_employee_id, where_department_id, where_company_id, where_branch_id)

        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")
        report_name = 'Service Order Delivery Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        # if is_receive:
        worksheet.merge_range('E1:K1', 'Service Order Delivery Report', wbf['header'])
        # if is_delivery:
        #     worksheet.merge_range('E1:K1', 'Service Order Delivery Report', wbf['header'])
        col = 0
        row = 3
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
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Service Order Date", wbf['header_orange'])
        worksheet.write(row, col + 2, "Service Order No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Sub - Service Order No.", wbf['header_orange'])
        worksheet.write(row, col + 4, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 5, "Current Position of SO", wbf['header_orange'])
        worksheet.write(row, col + 6, "Warranty Status", wbf['header_orange'])
        worksheet.write(row, col + 7, "Department", wbf['header_orange'])
        worksheet.write(row, col + 8, "Dealer ", wbf['header_orange'])
        worksheet.write(row, col + 9, "Customer/Company Name", wbf['header_orange'])
        worksheet.write(row, col + 10, "Visitor Name ", wbf['header_orange'])
        worksheet.write(row, col + 11, "Customer/Company Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 12, "Visitor Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 13, "Customer/Company Email", wbf['header_orange'])
        worksheet.write(row, col + 14, "Visitor Email", wbf['header_orange'])
        worksheet.write(row, col + 15, "Product", wbf['header_orange'])
        worksheet.write(row, col + 16, "IMEI/Serial No", wbf['header_orange'])
        worksheet.write(row, col + 17, "New IMEI/Serial No", wbf['header_orange'])
        worksheet.write(row, col + 18, "Repeated Times in last 30 days", wbf['header_orange'])
        worksheet.write(row, col + 19, "Product Brand", wbf['header_orange'])
        worksheet.write(row, col + 20, "Product Type", wbf['header_orange'])
        worksheet.write(row, col + 21, "Product Model", wbf['header_orange'])
        worksheet.write(row, col + 22, "Receive By", wbf['header_orange'])
        worksheet.write(row, col + 23, "Customer Reported Problems", wbf['header_orange'])
        worksheet.write(row, col + 24, "Department Received Date with Time", wbf['header_orange'])
        worksheet.write(row, col + 25, "Assign to engineer by", wbf['header_orange'])
        worksheet.write(row, col + 26, "Assign to engineer Date", wbf['header_orange'])
        worksheet.write(row, col + 27, "Assigned Engineer Name", wbf['header_orange'])
        worksheet.write(row, col + 28, "Diagnosis By", wbf['header_orange'])
        worksheet.write(row, col + 29, "Diagnosis Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 30, "Engineer Reported Problem", wbf['header_orange'])
        worksheet.write(row, col + 31, "Solution Type", wbf['header_orange'])
        worksheet.write(row, col + 32, "Repaired by", wbf['header_orange'])
        worksheet.write(row, col + 33, "Engineer Location", wbf['header_orange'])
        worksheet.write(row, col + 34, "Learner ID/Engineer ID", wbf['header_orange'])
        worksheet.write(row, col + 35, "Repair Status", wbf['header_orange'])
        worksheet.write(row, col + 36, "Repair at Location", wbf['header_orange'])
        worksheet.write(row, col + 37, "Sent to QC Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 38, "QC Received by [Employee]", wbf['header_orange'])
        worksheet.write(row, col + 39, "QC Received Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 40, "QC Engineer Name", wbf['header_orange'])
        worksheet.write(row, col + 41, "QC Pass Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 42, "QA Return Date", wbf['header_orange'])
        worksheet.write(row, col + 43, "QA Return Received by Department Date", wbf['header_orange'])
        worksheet.write(row, col + 44, "QC Fail Reasons", wbf['header_orange'])
        worksheet.write(row, col + 45, "QC Sent to RMA/CSC Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 46, "RMA/CSC received from QC Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 47, "Parts Query No.", wbf['header_orange'])
        worksheet.write(row, col + 48, "Parts Query Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 49, "Price Quotation Sent Date", wbf['header_orange'])
        worksheet.write(row, col + 50, "Price Quotation Sent to Cx Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 51, "Customer Consent Date and time", wbf['header_orange'])
        worksheet.write(row, col + 52, "Purchase Approval Raised by", wbf['header_orange'])
        worksheet.write(row, col + 53, "Purchase Approval Raised Date", wbf['header_orange'])
        worksheet.write(row, col + 54, "Purchase Approval Approved by", wbf['header_orange'])
        worksheet.write(row, col + 55, "Purchase Approval Approved Date", wbf['header_orange'])
        worksheet.write(row, col + 56, "Part Claim/Order Number", wbf['header_orange'])
        worksheet.write(row, col + 57, "Parts order requster", wbf['header_orange'])
        worksheet.write(row, col + 58, "Parts Order/Claim Date", wbf['header_orange'])
        worksheet.write(row, col + 59, "Parts Received Date", wbf['header_orange'])
        worksheet.write(row, col + 60, "Comsumed Parts", wbf['header_orange'])
        worksheet.write(row, col + 61, "ETA [Date]", wbf['header_orange'])
        worksheet.write(row, col + 62, "Repair TAT (Ready for QC)", wbf['header_orange'])
        worksheet.write(row, col + 63, "Repair TAT (Ready to Deliver)", wbf['header_orange'])
        worksheet.write(row, col + 64, "QC TAT", wbf['header_orange'])
        worksheet.write(row, col + 65, "QC to RMA/CSC TAT", wbf['header_orange'])
        worksheet.write(row, col + 66, "Price Quotation sent by Department Date", wbf['header_orange'])
        worksheet.write(row, col + 67, "Price Quotation by concern team  Date", wbf['header_orange'])
        worksheet.write(row, col + 68, "Cutomer Approval Date", wbf['header_orange'])
        worksheet.write(row, col + 69, "TAT Failure Reasons", wbf['header_orange'])
        worksheet.write(row, col + 70, "Products Return Reason", wbf['header_orange'])
        worksheet.write(row, col + 71, "Return Approval Sending Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 72, "Return Approved by", wbf['header_orange'])
        worksheet.write(row, col + 73, "Return Approved Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 74, "Transfer Status", wbf['header_orange'])
        worksheet.write(row, col + 75, "CSC Transfer By [Employee Name]", wbf['header_orange'])
        worksheet.write(row, col + 76, "CSC Transfer No.", wbf['header_orange'])
        worksheet.write(row, col + 77, "CSC Transfer date.", wbf['header_orange'])
        worksheet.write(row, col + 78, "HO Transfer Received by  [Employee Name]", wbf['header_orange'])
        worksheet.write(row, col + 79, "HO Transfer Received No.", wbf['header_orange'])
        worksheet.write(row, col + 80, "HO Transfer Received Date", wbf['header_orange'])
        worksheet.write(row, col + 81, "CSC Transfer Delay", wbf['header_orange'])
        worksheet.write(row, col + 82, "HO Transfer By [Employee Name]", wbf['header_orange'])
        worksheet.write(row, col + 83, "HO Transfer No.", wbf['header_orange'])
        worksheet.write(row, col + 84, "HO Transfer Date", wbf['header_orange'])
        worksheet.write(row, col + 85, "CSC Transfer Received by [Employee Name]", wbf['header_orange'])
        worksheet.write(row, col + 86, "CSC Transfer Received No.", wbf['header_orange'])
        worksheet.write(row, col + 87, "CSC Transfer Received Date", wbf['header_orange'])
        worksheet.write(row, col + 88, "HO Transfer Delay", wbf['header_orange'])
        worksheet.write(row, col + 89, "Service Order Delivery No.", wbf['header_orange'])
        worksheet.write(row, col + 90, "Service Order Delivery by", wbf['header_orange'])
        worksheet.write(row, col + 91, "Service Order Delivery Date", wbf['header_orange'])
        worksheet.write(row, col + 92, "Delivery TAT from Repair Date", wbf['header_orange'])
        worksheet.write(row, col + 93, "Delivery TAT from Service Order Date", wbf['header_orange'])
        worksheet.write(row, col + 94, "Age from Ready to deliver", wbf['header_orange'])
        worksheet.write(row, col + 95, "Service Type", wbf['header_orange'])
        worksheet.write(row, col + 96, "Severity", wbf['header_orange'])
        worksheet.write(row, col + 97, "Customer Type", wbf['header_orange'])
        worksheet.write(row, col + 98, "Customer Advance Paid Amount", wbf['header_orange'])
        worksheet.write(row, col + 99, "Service Order Invoice Number", wbf['header_orange'])
        worksheet.write(row, col + 100, "Service Order Invoice Date", wbf['header_orange'])
        worksheet.write(row, col + 101, "Service Order Invoice Generated by", wbf['header_orange'])
        worksheet.write(row, col + 102, "Service Order Invoice Approved by", wbf['header_orange'])
        worksheet.write(row, col + 103, "Service Order Invoice Approved Date", wbf['header_orange'])
        worksheet.write(row, col + 104, "Service Order Invoice Date", wbf['header_orange'])
        worksheet.write(row, col + 105, "Service Charge", wbf['header_orange'])
        worksheet.write(row, col + 106, "Total Parts Bill", wbf['header_orange'])
        worksheet.write(row, col + 107, "Total Received Amount", wbf['header_orange'])
        worksheet.write(row, col + 108, "Discount Amount", wbf['header_orange'])
        worksheet.write(row, col + 109, "Campaign Name", wbf['header_orange'])
        worksheet.write(row, col + 110, "Campaign Discount", wbf['header_orange'])
        worksheet.write(row, col + 111, "QMS Token", wbf['header_orange'])
        worksheet.write(row, col + 112, "Customer Address", wbf['header_orange'])
        worksheet.write(row, col + 113, "CSAT Score", wbf['header_orange'])
        worksheet.write(row, col + 114, "Reasons Behind DSAT", wbf['header_orange'])
        worksheet.write(row, col + 115, "Survey Call by", wbf['header_orange'])
        worksheet.write(row, col + 116, "Survey Date", wbf['header_orange'])
        worksheet.write(row, col + 117, "Product Sales Date as per STBL ERP", wbf['header_orange'])
        worksheet.write(row, col + 118, "Courier CN", wbf['header_orange'])
        worksheet.write(row, col + 119, "Collection ID (Logistic Support)", wbf['header_orange'])
        worksheet.write(row, col + 120, "Assign for collection Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 121, "Collection Date", wbf['header_orange'])
        worksheet.write(row, col + 122, "Collected by", wbf['header_orange'])
        worksheet.write(row, col + 123, "Handover to CSC Date and Time", wbf['header_orange'])
        worksheet.write(row, col + 124, "Collection Note", wbf['header_orange'])
        worksheet.write(row, col + 125, "Remark", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, value[0].strftime('%Y-%m-%d %H:%M:%S') if value[0] else 0)
            worksheet.write(row, col + 2, value[1])
            worksheet.write(row, col + 3, value[2])
            worksheet.write(row, col + 4, value[3])
            worksheet.write(row, col + 5, value[4])
            worksheet.write(row, col + 6, value[5])
            worksheet.write(row, col + 7, value[6])
            worksheet.write(row, col + 8, value[7])
            worksheet.write(row, col + 9, value[8])
            worksheet.write(row, col + 10, value[9])
            worksheet.write(row, col + 11, value[10])
            worksheet.write(row, col + 12, value[11])
            worksheet.write(row, col + 13, value[12])
            worksheet.write(row, col + 14, value[13])
            worksheet.write(row, col + 15, value[14])
            worksheet.write(row, col + 16, value[15])
            worksheet.write(row, col + 17, value[16])
            worksheet.write(row, col + 18, value[17])
            worksheet.write(row, col + 19, value[18])
            worksheet.write(row, col + 20, value[19])
            worksheet.write(row, col + 21, value[20])
            worksheet.write(row, col + 22, value[21])
            worksheet.write(row, col + 23, value[22])
            worksheet.write(row, col + 24, value[23].strftime('%Y-%m-%d %H:%M:%S') if value[23] else 0)
            worksheet.write(row, col + 25, value[24])
            worksheet.write(row, col + 26, value[25].strftime('%Y-%m-%d %H:%M:%S') if value[25] else 0)
            worksheet.write(row, col + 27, value[26])
            worksheet.write(row, col + 28, value[27])
            worksheet.write(row, col + 29, value[28].strftime('%Y-%m-%d %H:%M:%S') if value[28] else 0)
            # if value[27]:
            #     tat_total_seconds = value[27].total_seconds()  # Total seconds of TAT
            #     days = tat_total_seconds // 86400  # Calculate full days
            #
            #
            #     # Format the TAT as "XX days HH:MM:SS"
            #     tat_str = f"{int(days)} days"
            # else:
            #     tat_str = "0 days "  # Default if no TAT value
            worksheet.write(row, col + 30, value[29])
            worksheet.write(row, col + 31, value[30])
            worksheet.write(row, col + 32, value[31])
            worksheet.write(row, col + 33, value[32])
            worksheet.write(row, col + 34, value[33])
            worksheet.write(row, col + 35, value[34])
            worksheet.write(row, col + 36, value[35])
            worksheet.write(row, col + 37, value[36].strftime('%Y-%m-%d %H:%M:%S') if value[36] else 0)
            worksheet.write(row, col + 38, value[37])
            worksheet.write(row, col + 39, value[38].strftime('%Y-%m-%d %H:%M:%S') if value[38] else 0)
            worksheet.write(row, col + 40, value[39])
            worksheet.write(row, col + 41, value[40].strftime('%Y-%m-%d %H:%M:%S') if value[40] else 0)
            worksheet.write(row, col + 42, value[41].strftime('%Y-%m-%d %H:%M:%S') if value[41] else 0)
            worksheet.write(row, col + 43, value[42].strftime('%Y-%m-%d %H:%M:%S') if value[42] else 0)
            worksheet.write(row, col + 44, value[43])
            worksheet.write(row, col + 45, value[44].strftime('%Y-%m-%d %H:%M:%S') if value[44] else 0)
            worksheet.write(row, col + 46, value[45].strftime('%Y-%m-%d %H:%M:%S') if value[45] else 0)
            worksheet.write(row, col + 47, value[46])
            worksheet.write(row, col + 48, value[47].strftime('%Y-%m-%d %H:%M:%S') if value[47] else 0)
            worksheet.write(row, col + 49, value[48].strftime('%Y-%m-%d %H:%M:%S') if value[48] else 0)
            worksheet.write(row, col + 50, value[49].strftime('%Y-%m-%d %H:%M:%S') if value[49] else 0)
            worksheet.write(row, col + 51, value[50].strftime('%Y-%m-%d %H:%M:%S') if value[50] else 0)
            worksheet.write(row, col + 52, value[51])
            worksheet.write(row, col + 53, value[52].strftime('%Y-%m-%d %H:%M:%S') if value[52] else 0)
            worksheet.write(row, col + 54, value[53])
            worksheet.write(row, col + 55, value[54].strftime('%Y-%m-%d %H:%M:%S') if value[54] else 0)
            worksheet.write(row, col + 56, value[55])
            worksheet.write(row, col + 57, value[56])
            worksheet.write(row, col + 58, value[57].strftime('%Y-%m-%d %H:%M:%S') if value[57] else 0)
            worksheet.write(row, col + 59, value[58].strftime('%Y-%m-%d %H:%M:%S') if value[58] else 0)
            worksheet.write(row, col + 60, value[59])
            worksheet.write(row, col + 61, value[60].strftime('%Y-%m-%d %H:%M:%S') if value[60] else 0)
            worksheet.write(row, col + 62, value[61])
            worksheet.write(row, col + 63, value[62])
            worksheet.write(row, col + 64, value[63])
            worksheet.write(row, col + 65, value[64])
            worksheet.write(row, col + 66, value[65].strftime('%Y-%m-%d %H:%M:%S') if value[65] else 0)
            worksheet.write(row, col + 67, value[66].strftime('%Y-%m-%d %H:%M:%S') if value[66] else 0)
            worksheet.write(row, col + 68, value[67].strftime('%Y-%m-%d %H:%M:%S') if value[67] else 0)
            worksheet.write(row, col + 69, value[68])
            worksheet.write(row, col + 70, value[69])
            worksheet.write(row, col + 71, value[70].strftime('%Y-%m-%d %H:%M:%S') if value[70] else 0)
            worksheet.write(row, col + 72, value[71])
            worksheet.write(row, col + 73, value[72].strftime('%Y-%m-%d %H:%M:%S') if value[72] else 0)
            worksheet.write(row, col + 74, value[73])
            worksheet.write(row, col + 75, value[74])
            worksheet.write(row, col + 76, value[75])
            worksheet.write(row, col + 77, value[76].strftime('%Y-%m-%d %H:%M:%S') if value[76] else 0)
            worksheet.write(row, col + 78, value[77])
            worksheet.write(row, col + 79, value[78])
            worksheet.write(row, col + 80, value[79].strftime('%Y-%m-%d %H:%M:%S') if value[79] else 0)
            worksheet.write(row, col + 81, value[80])
            worksheet.write(row, col + 82, value[81])
            worksheet.write(row, col + 83, value[82])
            worksheet.write(row, col + 84, value[83].strftime('%Y-%m-%d %H:%M:%S') if value[83] else 0)
            worksheet.write(row, col + 85, value[84])
            worksheet.write(row, col + 86, value[85])
            worksheet.write(row, col + 87, value[86].strftime('%Y-%m-%d %H:%M:%S') if value[86] else 0)
            worksheet.write(row, col + 88, value[87])
            worksheet.write(row, col + 89, value[88])
            worksheet.write(row, col + 90, value[89])
            worksheet.write(row, col + 91, value[90].strftime('%Y-%m-%d %H:%M:%S') if value[90] else 0)
            worksheet.write(row, col + 92, value[91])
            worksheet.write(row, col + 93, value[92])
            worksheet.write(row, col + 94, value[93])
            worksheet.write(row, col + 95, value[94])
            worksheet.write(row, col + 96, value[95])
            worksheet.write(row, col + 97, value[96])
            worksheet.write(row, col + 98, value[97])
            worksheet.write(row, col + 99, value[98])
            worksheet.write(row, col + 100, value[99].strftime('%Y-%m-%d %H:%M:%S') if value[99] else 0)
            worksheet.write(row, col + 101, value[100])
            worksheet.write(row, col + 102, value[101])
            worksheet.write(row, col + 103, value[102].strftime('%Y-%m-%d %H:%M:%S') if value[102] else 0)
            worksheet.write(row, col + 104, value[103].strftime('%Y-%m-%d %H:%M:%S') if value[103] else 0)
            worksheet.write(row, col + 105, value[104])
            worksheet.write(row, col + 106, value[105])
            worksheet.write(row, col + 107, value[106])
            worksheet.write(row, col + 108, value[107])
            worksheet.write(row, col + 109, value[108])
            worksheet.write(row, col + 110, value[109])
            worksheet.write(row, col + 111, value[110])
            worksheet.write(row, col + 112, value[111])
            worksheet.write(row, col + 113, value[112])
            worksheet.write(row, col + 114, value[113])
            worksheet.write(row, col + 115, value[114])
            worksheet.write(row, col + 116, value[115])
            worksheet.write(row, col + 117, value[116])
            worksheet.write(row, col + 118, value[117])
            worksheet.write(row, col + 119, value[118])
            worksheet.write(row, col + 120, value[119].strftime('%Y-%m-%d %H:%M:%S') if value[119] else 0)
            worksheet.write(row, col + 121, value[120].strftime('%Y-%m-%d %H:%M:%S') if value[120] else 0)
            worksheet.write(row, col + 122, value[121])
            worksheet.write(row, col + 123, value[122].strftime('%Y-%m-%d %H:%M:%S') if value[122] else 0)
            worksheet.write(row, col + 124, value[123])
            worksheet.write(row, col + 125, value[124])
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