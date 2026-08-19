from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from dateutil import relativedelta
from datetime import datetime, date
from odoo.exceptions import UserError
import json

class EngineerActivityDetailsReportWizard(models.TransientModel):
    _name = "engineer.activity.details.report"
    _description = "engineer activity details Report"


    date_from = fields.Date(string="Work From Date")
    date_to = fields.Date(string="Work To Date")
    engineer_id = fields.Many2many("res.users", string="Engineer Name")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def action_print_excel_report(self):
        for rec in self:
            engineer_ids = rec.engineer_id.ids
            if not rec.engineer_id:
                engineer_group = self.env['res.groups'].search([('name', '=', 'Service Engineer')], limit=1)
                engineer_ids = self.env['res.users'].search([('groups_id', 'in', [engineer_group.id])]).ids

            if not engineer_ids:
                raise UserError("No engineers found for the selected criteria.")

            # Build WHERE conditions & parameters
            where_clauses = [
                # "rs.is_closed = false",
                "fs.state = 'confirm'",
                "dsl.engineer in %s",
            ]
            params = [tuple(engineer_ids)]

            # Filter by engineer work date (diagnosis/repair complete), not service order receive date
            if rec.date_from or rec.date_to:
                diagnosis_work_date = "COALESCE(dsl.diagnosis_end, ds.date_end)"
                repair_work_date = "COALESCE(dsl.repair_end, ds.repair_date_end)"
                work_date_conditions = []

                for work_date_expr in (diagnosis_work_date, repair_work_date):
                    condition_parts = [f"{work_date_expr} IS NOT NULL"]
                    if rec.date_from:
                        condition_parts.append(f"{work_date_expr}::date >= %s")
                        params.append(rec.date_from)
                    if rec.date_to:
                        condition_parts.append(f"{work_date_expr}::date <= %s")
                        params.append(rec.date_to)
                    work_date_conditions.append(" AND ".join(condition_parts))

                where_clauses.append("(" + " OR ".join(work_date_conditions) + ")")
            if rec.company_id:
                where_clauses.append("fs.company_id = %s")
                params.append(rec.company_id.id)

            query = """select rb.name as csc_name,
                    o_rb.name as current_position,
                    fs.order_date as order_date,
                    fs.order_no as service_order_ref,
                    pt.name as product,
                    fs.imei_no AS serial_imei,
                    STRING_AGG(DISTINCT sic.new_serial, ', ') AS new_serial_imei,
                    ws.name as warranty_status,
                    rs.repair_status as repair_status,
                    ou.name as department,
                    rp_customer.name as customer_name,
                    fs.phone as customer_contact,
                    rpc.name as customer_type,
                    regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_remarks,
                    stl.assign_engineer_user_name as assign_engineer_name,
                    COALESCE(
                        MIN(ael.assign_date),
                        (
                            SELECT MIN(ael_f.assign_date)
                            FROM assign_engineer_details aed_f
                            JOIN assign_engineer_lines ael_f ON ael_f.engineer_id = aed_f.id
                            WHERE aed_f.order_id = fs.id
                              AND ael_f.engineer_name = dsl.engineer
                              AND ael_f.assign_date IS NOT NULL
                        ),
                        (
                            SELECT MIN(onsite_assign.assign_date)
                            FROM (
                                SELECT COALESCE(oeal.assign_date, oeb.assign_date) AS assign_date
                                FROM diagnosis_repair dr_link
                                JOIN diagnosis_repair_lines dsl_link ON dsl_link.diagnosis_repair = dr_link.id
                                JOIN onsite_engr_board oeb ON oeb.id = dsl_link.onsite_job_id
                                LEFT JOIN onsite_engr_assign_line oeal ON oeal.id = oeb.assign_line_id
                                WHERE dr_link.order_id = fs.id
                                  AND dsl_link.engineer = dsl.engineer
                                  AND COALESCE(oeal.assign_date, oeb.assign_date) IS NOT NULL
                                UNION ALL
                                SELECT oeal.assign_date
                                FROM onsite_engr_board oeb
                                JOIN onsite_engr_assign_line oeal ON oeal.id = oeb.assign_line_id
                                WHERE oeb.service_order = fs.id
                                  AND oeb.onsite_engineer = dsl.engineer
                                  AND oeal.assign_date IS NOT NULL
                                UNION ALL
                                SELECT oeb.assign_date
                                FROM onsite_engr_board oeb
                                WHERE oeb.service_order = fs.id
                                  AND oeb.onsite_engineer = dsl.engineer
                                  AND oeb.assign_date IS NOT NULL
                                UNION ALL
                                SELECT oeal.assign_date
                                FROM onsite_engr_assign_line oeal
                                LEFT JOIN onsite_engr_assign oea ON oea.id = oeal.assign_onsite_engr_id
                                WHERE COALESCE(oeal.so_id, oea.service_order) = fs.id
                                  AND oeal.onsite_engr = dsl.engineer
                                  AND oeal.assign_date IS NOT NULL
                            ) AS onsite_assign
                        ),
                        MAX(stl.assign_to_engineer_date)
                    ) as assign_to_engineer_date,
                    COALESCE(rp_line_engineer.name, array_to_string(
                        ARRAY(
                            SELECT DISTINCT trim(name)
                            FROM unnest(string_to_array(stl.diagnosis_by_name, ',')) AS diagnosis_name(name)
                            WHERE trim(name) != ''
                        ), ', '
                    )) as diagnosis_by_name,
                    stl.diagnosis_date_time as diagnosis_start_date,
                    ds.date_end,
                    eo.engineer_observation as engineer_remarks,
                    dsl.remarks as remarks,
                    COALESCE(rp_line_engineer.name, array_to_string(
                        ARRAY(
                            SELECT DISTINCT trim(name)
                            FROM unnest(string_to_array(stl.repair_by_name, ',')) AS repair_name(name)
                            WHERE trim(name) != ''
                        ), ', '
                    )) as repair_by_name,
                    ds.repair_date_start,
                    COALESCE(
                        ds.repair_date_end,
                        dr_order.max_repair_date_end,
                        MAX(dsl.repair_end),
                        stl.product_return_to_customer_date,
                        stl.return_approve_date_time,
                        fs.delivery_date,
                        dr_order.max_write_date
                    ) AS date_end,
                    eng_rb.name as repair_eng_location,
                    STRING_AGG(DISTINCT slnt.name, ', ') AS solution_type,
                    ds.repair_date_end as ready_for_qc_date_time,
                    stl.sent_to_qc_date_time as sent_to_qc_date_time,
                    TO_CHAR(ds.repair_date_end - ds.repair_date_start, 'DD "days" HH24:MI:SS') AS repair_tat_ready_for_qc,
                    stl.repair_tat_ready_for_delivery as repair_tat_ready_for_delivery,
                    '' as service_order_tat,
                    fs.delivery_date,
                    stl.qc_received_by_name as qc_received_by_name,
                    stl.qc_received_date_time as qc_received_date_time,
                    rp_eng.name as qc_engineer_name,
                    stl.qc_passed_date_time as qc_passed_date_time,
                    stl.qa_return_date as qa_return_date,
                    stl.qa_return_received_date_time as qa_return_received_by_dept_date,
                    STRING_AGG(DISTINCT qfr.name, ', ') as qc_fail_reason,
                    stl.qc_sent_to_csc_date_time as qc_sent_to_csc_date_time,
                    stl.csc_received_from_qc_date_time as csc_received_from_qc_date_time,
                    CASE
                        WHEN stl.qc_passed_date_time IS NOT NULL
                             AND COALESCE(stl.qc_received_date_time, stl.sent_to_qc_date_time) IS NOT NULL
                        THEN (stl.qc_passed_date_time::date - COALESCE(stl.qc_received_date_time, stl.sent_to_qc_date_time)::date)
                    END as qc_tat,
                    CASE
                        WHEN stl.csc_received_from_qc_date_time IS NOT NULL
                             AND stl.qc_sent_to_csc_date_time IS NOT NULL
                        THEN (stl.csc_received_from_qc_date_time::date - stl.qc_sent_to_csc_date_time::date)
                    END as qc_to_csc_tat,
                    STRING_AGG(DISTINCT csl.requisition_no, ', ') as parts_query_no,
                    STRING_AGG(DISTINCT pr.requisition_date::text, ', ') as parts_query_date_time,
                    STRING_AGG(DISTINCT cq.create_date::text, ', ') as price_quotation_sent_date,
                    stl.price_quotation_sent_by_dept_date as price_quotation_sent_by_dept_date,
                    '' as price_quotation_by_concern_team_date,
                    '' as price_quotation_sent_to_cx_date_time,
                    STRING_AGG(DISTINCT dsl.confirmation_date::text, ', ') as customer_consent_date_time,
                    stl.customer_consent_approval_date as customer_consent_approval_date,
                    stl.purchase_approval_raise_by_name as purchase_approval_raise_by_name,
                    stl.purchase_approval_date as purchase_approval_date,
                    stl.purchase_approval_approve_by_name as purchase_approval_approve_by_name,
                    stl.purchase_approval_approve_date as purchase_approval_approve_date,
                    stl.part_claim_order_number as part_claim_order_number,
                    ltl.pq_create_by as parts_order_requester,
                    pco.date as parts_claim_date,
                    STRING_AGG(DISTINCT sic.create_date::text, ', ') as parts_received_date,
                    STRING_AGG(DISTINCT COALESCE(pt_consume.name->>'en_US', pt_consume.name::text), ', ') AS consume_parts,
                    stl.eta as eta,
                   CASE
    WHEN stl.product_return_reason IS NOT NULL
         AND stl.product_return_reason != ''
        THEN stl.product_return_reason

    WHEN dsl.diagnosis_reason IS NOT NULL
         AND dsl.diagnosis_reason != ''
        THEN dsl.diagnosis_reason

    ELSE rtp.name
END AS product_return_reason,
                    stl.return_approval_sending_date_time as return_approval_sending_date_time,
                    COALESCE(stl.return_approve_by_name, STRING_AGG(DISTINCT rp_return_approve_by.name::text, ', ')) as return_approve_by_name,
                    stl.return_approve_date_time as return_approve_date_time,
                    stl.service_charge as service_charge,
                    stl.total_parts_bill as total_parts_bill,
                    stl.transfer_to_dept_date_time as transfer_to_dept_date_time,
                    stl.transfer_received_by_dept_date_time as transfer_received_by_dept_date_time,
                    stl.transfer_received_from_dept_by_user_name as transfer_received_by_dept_emp_name,
                    stl.transfer_from_dept_id_name as transfer_from_dept_name,
                    stl.transfer_from_dept_by_name as transfer_from_dept_by_name,
                    stl.transfer_from_dept_date_time as transfer_from_dept_date_time,
                    stl.transfer_to_dept_id_name as transfer_to_dept_name,
                    stl.transfer_received_from_dept_by_user_name as transfer_received_from_dept_by,
                    stl.transfer_received_by_dept_date_time as transfer_received_by_dept_date_time,
                    st.name as service_type,
                    fs.severity as severity,
                    COUNT(DISTINCT fs_sub.id) AS imei_count_last_30_days
                    
                    
                                        from service_transaction_log stl
                                        left join field_service as fs on fs.id = stl.service_order_id
                                        left join warranty_status as ws on ws.id = fs.warranty_status
                                        left join product_product as pp on pp.id = fs.product_id
                                        left join product_template as pt on pt.id = pp.product_tmpl_id
                                        left join operating_unit as ou on ou.id = fs.departments
                                        left join res_branch as rb on rb.id = fs.branch_name
                                        left join res_branch as o_rb on o_rb.id = fs.origin_branch
                                        left join repair_status as rs on rs.id = fs.repair_status1
                                        left join communication_media cm on cm.id =  fs.communication_media
                                        LEFT JOIN field_service AS fs_sub
                                            ON fs.imei_no = fs_sub.imei_no
                                            AND fs_sub.order_date BETWEEN fs.order_date - INTERVAL '30 days' AND fs.order_date
                                        left join diagnosis_repair as ds on ds.id = stl.diagnosis_id
                                        left join (
                                            select
                                                order_id,
                                                max(repair_date_end) as max_repair_date_end,
                                                max(write_date) as max_write_date
                                            from diagnosis_repair
                                            group by order_id
                                        ) dr_order on dr_order.order_id = fs.id
                                        -- left join diagnosis_line_log_rels dllr on dllr.service_transaction_log_id = stl.id 
                                        left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = stl.diagnosis_id
                                        left join res_users as ru_line_engineer on ru_line_engineer.id = dsl.engineer
                                        left join res_partner as rp_line_engineer on rp_line_engineer.id = ru_line_engineer.partner_id
                                        left join assign_engineer_details as aed on aed.order_id = fs.id
                                        left join assign_engineer_lines as ael on ael.engineer_id = aed.id
                                            and ael.engineer_name = dsl.engineer
                                            and (
                                                ael.diagnosis_repair_line_id = dsl.id
                                                or (
                                                    ael.diagnosis_repair_id = stl.diagnosis_id
                                                    and ael.symptom_id = dsl.symptoms
                                                )
                                            )
                                        left join solution_type slnt on slnt.id = dsl.solution_type
                                        left join reason_type rtp on rtp.id = dsl.failed_reason
                                        left join res_branch as eng_rb on eng_rb.id = ds.branch_location_id
                                    -- add parts
                                        left join add_part as ap on ap.symptom_id = dsl.symptoms and ap.diagnosis_id = dsl.diagnosis_repair
                                        left join product_product pp_part on ap.part_id = pp_part.id
                                        left join product_template as pt_part on pt_part.id = pp_part.product_tmpl_id
                                    -- consume_parts
                                        left join so_item_consumption sic on sic.part_line_id = ap.id
                                        left join product_product pp_consume on pp_consume.id = sic.product_id
                                        left join product_template pt_consume on pt_consume.id = pp_consume.product_tmpl_id
                                        
                                        left join possible_solution_lines as psl on psl.id = dsl.possible_solution
                                        left join line_transaction_log ltl on ltl.transaction_id = ap.id and ltl.transaction_type = 'price_query'
                                        
                                        left join usl_purchase_requisition as upr on upr.part_line_id = ltl.transaction_id
                                        
                                    -- Parts Query
                                        left join competitive_statement_line as csl on csl.diagnosis_repair_id = stl.diagnosis_id
                                        left join usl_purchase_requisition as pr on pr.service_order_id = stl.service_order_id
                                        left join collected_quotation as cq on cq.requisition_id = pr.id
                                        
                                    
                                    -- QC Engineer
                                        left join assign_qa_engineer_line as aqel on aqel.order_id = stl.service_order_id
                                        left join quality_assurance_details_lines as qadl on qadl.order_id = stl.service_order_id
                                        left join qc_failed_reason as qfr on qfr.id = qadl.qc_failed_reason
                                        left join res_users as ru on ru.id = aqel.engineer_name
                                        left join res_partner as rp_eng on rp_eng.id = ru.partner_id
                                        
                                    -- purchase approval user and datetime
                                        left join purchase_order as po on po.requisition_id = upr.id
                                        left join approval_log as alg on alg.origin = po.name and alg.type='purchase'
                                        
                                    --part claim
                                        left join parts_claim_order_line as pcol on pcol.origin = fs.order_no
                                        left join parts_claim_order as pco on pco.id = pcol.parts_claim_order_id
                                        -- left join approval_log as ap_for_parts on ap_for_parts.origin = pco.name
                                        left join engineer_observation as eo on eo.id = dsl.engineer_observation
                                        
                                        left join res_partner as rp_customer on rp_customer.id = fs.customer_id
                                        left join res_users as ru_return_approve_by on ru_return_approve_by.id = stl.return_approve_by
                                        left join res_partner as rp_return_approve_by on rp_return_approve_by.id = ru_return_approve_by.partner_id
                                        left join res_partner_category rpc on rpc.id = fs.customer_group 
                                        left join service_type st on st.id = fs.service_type
                    
                                         where 
                                         {} 
                                        group by 
                    fs.id,
                    dsl.engineer,
                    dr_order.max_repair_date_end,
                    dr_order.max_write_date,
                    rb.name,
                    o_rb.name,
                    ou.name,
                    fs.order_no,
                    fs.order_date,
                    ws.name,
                    pt.name,
                    fs.imei_no,
                    fs.remark,
                    stl.assign_engineer_user_name,
                    rp_line_engineer.name,
                    stl.diagnosis_by_name,
                    stl.diagnosis_date_time,
                    ds.date_end,
                    eo.engineer_observation,
                    stl.repair_by_name,
                    ds.repair_date_start,
                    ds.repair_date_end,
                    eng_rb.name,
                    rs.repair_status,
                    stl.sent_to_qc_date_time,
                    stl.qc_received_by_name,
                    stl.qc_received_date_time,
                    stl.qc_engineer_name ,
                    stl.qc_passed_date_time,
                    stl.qa_return_date,
                    stl.qa_return_received_date_time,
                    stl.qc_fail_reason,
                    stl.qc_sent_to_csc_date_time,
                    stl.csc_received_from_qc_date_time,
                    stl.customer_consent_date_time,
                    stl.purchase_approval_raise_by_name,
                    stl.purchase_approval_date ,
                    stl.purchase_approval_approve_by_name,
                    stl.purchase_approval_approve_date,
                    stl.part_claim_order_number,
                    ltl.pq_create_by,
                    pco.date,
                    alg.approve_date,
                    stl.eta,
                    stl.price_quotation_sent_by_dept_date ,
                    stl.repair_tat_ready_for_qc,
                    stl.repair_tat_ready_for_delivery,
                    stl.customer_consent_approval_date,
                    stl.product_return_reason,
                    stl.return_approval_sending_date_time,
                    stl.return_approve_by_name,
                    stl.return_approve_date_time,
                    rs.repair_status,
                    stl.service_charge,
                    stl.total_parts_bill,
                    rpc.name,
                    st.name,
                    stl.transfer_to_dept_date_time,
                    stl.transfer_received_by_dept_date_time,
                    stl.transfer_from_dept_id_name,
                    stl.transfer_from_dept_by_name,
                    stl.transfer_from_dept_date_time,
                    stl.transfer_to_dept_id_name,
                    stl.transfer_received_from_dept_by_user_name,
                    stl.transfer_received_by_dept_date_time,
                    rp_customer.name,
                    fs.phone,
                    fs.severity,
                    eo.engineer_observation,
                    dsl.remarks,
                    dsl.diagnosis_reason,
                    fs.delivery_date,
                    rp_eng.name,
                    rtp.name,
                    stl.product_return_to_customer_date
                    """.format(" and ".join(where_clauses))

            self._cr.execute(query=query, params=tuple(params))
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the selected engineer work date range.")

            report_name = 'Engineer Activity Details Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            engineer_activity = workbook.add_worksheet(report_name)
            engineer_activity.merge_range('E1:K1', 'Engineer Activity Details Report', wbf['header'])
            engineer_activity.merge_range('E2:G2', 'Work From Date: %s' % (rec.date_from or ''), wbf['header'])
            engineer_activity.merge_range('H2:K2', 'Work To Date: %s' % (rec.date_to or ''), wbf['header'])

            col = 0
            row = 5
            # engineer_activity.set_column(col, col, 5)
            columns_engineer_activity = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Current Position', 15, 1, 0),
                ('Service Order Date', 20, 1, 0),
                ('Service Order No.', 20, 1, 0),
                ('Product', 20, 1, 0),
                ('Serial/IMEI', 20, 1, 0),
                ('New Serial/IMEI', 20, 1, 0),
                ('Warranty Status', 20, 1, 0),
                ('Repair Status', 20, 1, 0),
                ('Department Name', 20, 1, 0),
                ('Customer Name', 20, 1, 0),
                ('Customer Contact', 20, 1, 0),
                ('Customer Type', 20, 1, 0),
                ('Customer Remarks', 25, 1, 0),
                ('Assigned Engineer', 20, 1, 0),
                ('Assigned Engineer Date', 30, 1, 0),
                ('Diagnosis by', 20, 1, 0),
                ('Diagnosis Start time', 20, 1, 0),
                ('Diagnosis Completed time', 20, 1, 0),
                ('Engineer Observation', 25, 1, 0),
                ('Remarks', 25, 1, 0),
                ('Repair by', 20, 1, 0),
                ('Repair Start time', 20, 1, 0),
                ('Repair Completed time', 20, 1, 0),
                ('Repair engineer location', 25, 1, 0),
                ('Solution Type', 20, 1, 0),
                ('Ready for QC Date and Time', 30, 1, 0),
                ('Sent to QC Date and Time', 30, 1, 0),
                ('Repair TAT (Ready for QC)', 30, 1, 0),
                ('Repair TAT (Ready to Deliver)', 35, 1, 0),
                ('Service Order TAT', 20, 1, 0),
                ('Delivery Date', 30, 1, 0),
                ('QC Received by [Employee]', 30, 1, 0),
                ('QC Received Date and Time', 30, 1, 0),
                ('QC Engineer Name', 20, 1, 0),
                ('QC Pass Date and Time', 30, 1, 0),
                ('QA Return Date', 20, 1, 0),
                ('QA Return Received by Department Date', 40, 1, 0),
                ('QC Fail Reasons', 25, 1, 0),
                ('QC Sent to RMA/CSC Date and Time', 40, 1, 0),
                ('RMA/CSC received from QC Date and Time', 40, 1, 0),
                ('QC TAT', 15, 1, 0),
                ('QC to RMA/CSC TAT', 20, 1, 0),
                ('Parts Query No.', 20, 1, 0),
                ('Parts Query Date and Time', 30, 1, 0),
                ('Price Quotation Sent Date', 30, 1, 0),
                ('Price Quotation sent by Department Date', 40, 1, 0),
                ('Price Quotation by concern team Date', 40, 1, 0),
                ('Price Quotation Sent to Cx Date and Time', 40, 1, 0),
                ('Customer Consent Date and time', 35, 1, 0),
                ('Customer Approval Date', 30, 1, 0),
                ('Purchase Approval Raised by', 30, 1, 0),
                ('Purchase Approval Raised Date', 30, 1, 0),
                ('Purchase Approval Approved by', 30, 1, 0),
                ('Purchase Approval Approved Date', 35, 1, 0),
                ('Part Claim/Order Number', 25, 1, 0),
                ('Parts order requester', 25, 1, 0),
                ('Parts Order/Claim Date', 30, 1, 0),
                ('Parts Received Date', 30, 1, 0),
                ('Consumed Parts', 25, 1, 0),
                ('ETA [Date]', 15, 1, 0),
                ('Products Return Reason', 25, 1, 0),
                ('Return Approval Sending Date and Time', 40, 1, 0),
                ('Return Approved by', 25, 1, 0),
                ('Return Approved Date and Time', 35, 1, 0),
                ('Service Charge', 20, 1, 0),
                ('Total Parts Bill Amount', 30, 1, 0),
                ('Transfer to Department Date and Time', 40, 1, 0),
                ('Transfer received by Department Date and Time', 40, 1, 0),
                ('Transfer received by Department - Employee Name', 40, 1, 0),
                ('Transfer from department name', 30, 1, 0),
                ('Transfer from department by', 30, 1, 0),
                ('Transfer from department date and time', 40, 1, 0),
                ('Transfer to department name', 30, 1, 0),
                ('Transfer received from department by', 35, 1, 0),
                ('Transfer received from department date and time', 40, 1, 0),
                ('Service Type', 20, 1, 0),
                ('Severity', 15, 1, 0),
                ('Repeated Times in last 30 days', 30, 1, 0),

            ]

            column_map_dict = dict()
            for column in columns_engineer_activity:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                engineer_activity.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                engineer_activity.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 0
            a = 1
            for values in result:
                row += 1
                engineer_activity.write(row, col, a)
                a += 1
                # for i in range(len(values)):
                #     if isinstance(values[i], datetime):
                #         engineer_activity.write(row, col + i + 1, values[i].strftime('%Y-%m-%d %H:%M:%S'))
                #     else:
                #         engineer_activity.write(row, col + i + 1, values[i])
                #     i += 1

                for i in range(len(values)):
                    cell_value = values[i]
                    if isinstance(cell_value, datetime):
                        cell_value = cell_value.strftime('%Y-%m-%d %H:%M:%S')
                    elif isinstance(cell_value, date):
                        cell_value = cell_value.strftime('%Y-%m-%d %H:%M:%S')
                    elif isinstance(cell_value, dict):
                        cell_value = cell_value.get('en_US', '') or cell_value.get(list(cell_value.keys())[0],
                                                                                   '') or str(
                            cell_value)  # or str(cell_value)
                    engineer_activity.write(row, col + i + 1, cell_value)

            # a = 1
            # for value in result:
            #     row += 1
            #     worksheet.write(row, col, a)
            #     worksheet.write(row, col + 1, value[0])
            #     worksheet.write(row, col + 2, value[1])
            #     worksheet.write(row, col + 3, value[2].strftime('%Y-%m-%d %H:%M:%S'))
            #     worksheet.write(row, col + 4, value[3])
            #     worksheet.write(row, col + 5, value[4])
            #     worksheet.write(row, col + 6, value[5])
            #     worksheet.write(row, col + 7, value[6])
            #     worksheet.write(row, col + 8, value[7])
            #     worksheet.write(row, col + 9, value[8] if value[8] else 0)
            #     worksheet.write(row, col + 10, value[9] if value[9] else 0)
            #     worksheet.write(row, col + 11, value[10] if value[10] else 0)
            #     worksheet.write(row, col + 12, value[16] if value[16] else 0)
            #     worksheet.write(row, col + 13, value[11] if value[11] else 0)
            #     # worksheet.write(row, col+14, value[12])
            #     if value[12]:
            #         tat_total_seconds = value[12].total_seconds()  # Total seconds of TAT
            #         days = tat_total_seconds // 86400  # Calculate full days
            #
            #         # Format the TAT as "XX days HH:MM:SS"
            #         tat_str = f"{int(days)} days"
            #     else:
            #         tat_str = "0 days "  # Default if no TAT value
            #
            #     worksheet.write(row, col + 14, tat_str)
            #     worksheet.write(row, col + 15, value[13])
            #     worksheet.write(row, col + 16, value[14])
            #     worksheet.write(row, col + 17, value[15])
            #     a = a + 1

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