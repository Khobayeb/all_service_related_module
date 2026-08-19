# -*- coding: utf-8 -*-
from xlsxwriter import workbook

from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError
from odoo.tools import html2plaintext


class PickupDeliveryReport(models.TransientModel):
    _name = "pickup.delivery.report"
    _description = "Pickup and Delivery Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date', default=fields.Date.today)
    date_categ = fields.Selection(
        [('receive_date', 'Receive Date'), ('delivery_date', 'Delivery Date'), ('repair_date', 'Repair Date')],
        tracking=True)
    customer_id = fields.Many2one('res.partner', string="Customer")
    customer_type = fields.Many2one('res.partner.category', string="Customer Type")
    warranty_status = fields.Many2one('warranty.status', string="Warranty Status")
    repair_status = fields.Many2one('repair.status', string="Repair Status")
    csc_branch = fields.Many2one('res.branch', string="CSC Name")
    dealer_id = fields.Many2one('res.partner', string="Dealer")
    solution_type = fields.Many2one('possible.solution.lines', string="Solution Type")
    service_type = fields.Many2one('service.type',default=lambda self: 16, readonly=1, string='Service Type')
    engineer_id = fields.Many2one('res.partner', string="Engineer")
    receive_by = fields.Many2one('res.partner', string="Receive By")
    delivery_by = fields.Many2one('res.partner', string="Delivery By")
    department_id = fields.Many2one('operating.unit', string="Department")
    brand_id = fields.Many2one('product.brand', string="Brand")
    product_categ = fields.Many2one('product.category', string="Product Type")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)

    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'date_categ': self.date_categ,
                'end_date': self.end_date,
                'customer_id': self.customer_id,
                'customer_type': self.customer_type,
                'warranty_status': self.warranty_status,
                'repair_status': self.repair_status,
                'csc_branch': self.csc_branch,
                'dealer_id': self.dealer_id,
                'solution_type': self.solution_type,
                'service_type': self.service_type,
                'engineer_id': self.engineer_id,
                'receive_by': self.receive_by,
                'delivery_by': self.delivery_by,
                'department_id': self.department_id,
                'brand_id': self.brand_id,
                'product_categ': self.product_categ,
                'company_id': self.company_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        date_categ = data['form']['date_categ']
        customer_id = data['form']['customer_id']
        customer_type = data['form']['customer_type']
        warranty_status = data['form']['warranty_status']
        repair_status = data['form']['repair_status']
        csc_branch = data['form']['csc_branch']
        dealer_id = data['form']['dealer_id']
        solution_type = data['form']['solution_type']
        service_type = data['form']['service_type']
        engineer_id = data['form']['engineer_id']
        receive_by = data['form']['receive_by']
        delivery_by = data['form']['delivery_by']
        department_id = data['form']['department_id']
        brand_id = data['form']['brand_id']
        product_categ = data['form']['product_categ']
        company_id = data['form']['company_id']

        where_csc_branch = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        where_warranty_status = "1=1"
        where_repair_status = "1=1"
        where_customer_id = "1=1"
        where_customer_type = "1=1"
        where_dealer_id = "1=1"
        where_solution_type = "1=1"
        where_service_type = "1=1"
        where_engineer_id = "1=1"
        where_receive_by = "1=1"
        where_delivery_by = "1=1"
        where_brand_id = "1=1"
        where_product_categ = "1=1"
        where_delivery_closed = "1=1"
        where_repair_stage_only = "1=1"
        where_start_date = "1=1"
        where_end_date = "1=1"

        # Date range filter based on selected date category
        date_field = 'fs.order_date'
        if date_categ == 'service_date':
            date_field = 'fs.order_date'
        elif date_categ == 'receive_date':
            date_field = "COALESCE(fs.product_receive_date, sprcv.date_done, sprcv.scheduled_date, fs.order_date)"
        elif date_categ == 'delivery_date':
            date_field = 'fs.delivery_date'
            where_delivery_closed = "rs.is_closed = true"
        elif date_categ == 'repair_date':
            date_field = 'qa.ready_to_del_date'
            where_repair_stage_only = "(rs.is_engineer_activity = true AND rs.is_qa = false AND rs.is_delivery = false AND rs.is_closed = false)"

        if start_date:
            start_str = start_date if isinstance(start_date, str) else start_date.strftime(DATE_FORMAT)
            where_start_date = "(%s)::date >= '%s'" % (date_field, start_str)
        if end_date:
            end_str = end_date if isinstance(end_date, str) else end_date.strftime(DATE_FORMAT)
            where_end_date = "(%s)::date <= '%s'" % (date_field, end_str)

        if csc_branch:
            where_csc_branch = " rb.id = %s" % csc_branch.id
        if company_id:
            where_company_id = " fs.company_id = %s" % company_id.id
        if department_id:
            where_department_id = " fs.departments = %s" % department_id.id
        if customer_id:
            where_customer_id = " fs.customer_id = %s" % customer_id.id
        if customer_type:
            where_customer_type = " fs.customer_group = %s" % customer_type.id
        if warranty_status:
            where_warranty_status = " fs.warranty_status = %s" % warranty_status.id
        if repair_status:
            where_repair_status = " fs.repair_status1 = %s" % repair_status.id
        if dealer_id:
            where_dealer_id = " fs.retail = %s" % dealer_id.id
        if solution_type:
            where_solution_type = (
                    "EXISTS (SELECT 1 FROM possible_solution_rel psrel_f "
                    "INNER JOIN diagnosis_repair_lines dsl_f ON dsl_f.id = psrel_f.solution_line_id "
                    "INNER JOIN diagnosis_repair dr_f ON dr_f.id = dsl_f.diagnosis_repair "
                    "AND dr_f.order_id = fs.id "
                    "WHERE psrel_f.possibletype_id = %s)" % solution_type.id
            )
        if service_type:
            where_service_type = " fs.service_type = %s" % service_type.id
        if engineer_id:
            pid = engineer_id.id
            where_engineer_id = (
                                    "(EXISTS (SELECT 1 FROM assign_engineer_details aed_f "
                                    "JOIN assign_engineer_lines ael_f ON ael_f.engineer_id = aed_f.id "
                                    "JOIN res_users ru_f ON ru_f.id = ael_f.engineer_name "
                                    "WHERE aed_f.order_id = fs.id AND ru_f.partner_id = %s) "
                                    "OR EXISTS (SELECT 1 FROM onsite_engr_assign_line oeal_f "
                                    "JOIN res_users oe_ru_f ON oe_ru_f.id = oeal_f.onsite_engr "
                                    "WHERE oeal_f.so_id = fs.id AND oe_ru_f.partner_id = %s) "
                                    "OR EXISTS (SELECT 1 FROM diagnosis_repair dr_f "
                                    "JOIN diagnosis_repair_lines dsl_f ON dsl_f.diagnosis_repair = dr_f.id "
                                    "JOIN res_users ru_lf ON ru_lf.id = dsl_f.engineer "
                                    "WHERE dr_f.order_id = fs.id AND ru_lf.partner_id = %s))"
                                ) % (pid, pid, pid)
        if receive_by:
            where_receive_by = " rprcv.id = %s" % receive_by.id
        if delivery_by:
            where_delivery_by = " rpdel.id = %s" % delivery_by.id
        if brand_id:
            where_brand_id = " pt.brand_id = %s" % brand_id.id
        if product_categ:
            where_product_categ = " pt.categ_id = %s" % product_categ.id

        # =================== MODIFIED SQL QUERY (added pickup info) ===================
        query = """select 
            fs.order_date as order_date, --0
            fs.order_no as service_order_ref,--1
            fs.old_order_no as old_order_no,--2
            o_rb.name as csc_name,--3
            rb.name as current_position,--4
            fs.imei_no as service_item_imei_no,--5
            STRING_AGG(DISTINCT aprt.defective_sno, ', ') as deffective_imei,--6
            ws.name as warranty_status,--7
            ou.name as department,--8
            (SELECT oud.name FROM operating_unit oud WHERE oud.id = fs.current_department LIMIT 1) AS current_location,--9
            rpdeal.name as dealer,--10
            cust_rp.name as customer_name,--11
            fs.visitor_name as visitor_name,--12
            fs.phone as customer_phone_no,--13
            fs.visitor_phone as visitor_phone,--14
            fs.email as customer_mail,--15
            fs.visitor_email as visitor_email,--16
            pt.name as product,--17
            pt.type as product_type,--18
            pb.name as product_brand,--19
            pm.name as product_model,--20
            STRING_AGG(DISTINCT rprcv.name, ', ') as receive_by,--21
            STRING_AGG(DISTINCT syt.symptom, ', ') AS customer_symptoms,--22
            fs.product_receive_date as dpt_rcv_date,--23
            STRING_AGG(DISTINCT psol.possible_solution, ', ') as possible_solutions_m2m,--24
            (
              SELECT string_agg(sub_n.n, ', ' ORDER BY sub_n.n)
              FROM (
                SELECT DISTINCT rp_s.name AS n
                FROM assign_engineer_details aed_s
                JOIN assign_engineer_lines ael_s ON ael_s.engineer_id = aed_s.id
                JOIN res_users ru_s ON ru_s.id = ael_s.engineer_name
                JOIN res_partner rp_s ON rp_s.id = ru_s.partner_id
                WHERE aed_s.order_id = fs.id AND rp_s.name IS NOT NULL
                UNION
                SELECT DISTINCT oe_rp_s.name AS n
                FROM onsite_engr_assign_line oeal_s
                JOIN res_users oe_ru_s ON oe_ru_s.id = oeal_s.onsite_engr
                JOIN res_partner oe_rp_s ON oe_rp_s.id = oe_ru_s.partner_id
                WHERE oeal_s.so_id = fs.id AND oeal_s.onsite_engr IS NOT NULL
                  AND oe_rp_s.name IS NOT NULL
                UNION
                SELECT DISTINCT le_rp.name AS n
                FROM res_users le_ru
                JOIN res_partner le_rp ON le_rp.id = le_ru.partner_id
                WHERE dsl.engineer IS NOT NULL AND le_ru.id = dsl.engineer AND le_rp.name IS NOT NULL
              ) sub_n
            ) as repaired_by,--25
            STRING_AGG(DISTINCT e_branch.name, ', ') as engineer_location,--26
            MAX(dsl.repair_end) as engineer_delivery_date,--27
            rs.repair_status as repair_status,--28
            STRING_AGG(DISTINCT dspt.name ->> 'en_US', ', ') AS consumed_parts,--29
            (MAX(ds.repair_date_end) - fs.order_date) as repair_tat,--30
            fs.so_transfer as transfer_status,--31
            STRING_AGG(DISTINCT rpdel.name, ', ') as delivery_by,--32
            fs.delivery_date as delivery_date,--33
            rpc.name as customer_type,--34
            styp.name as service_type,--35
            cust_rp.city as customer_city,--36
            rcst.name as customer_state,--37
            rcu.name as customer_country,--38
            fs.remark as customer_remark,--39
            MAX(eo.engineer_observation) as engineer_remarks,--40
            COUNT(DISTINCT fs_sub.id) AS imei_count_last_30_days,--41
            MAX(bp.payment_date) as collection_date, --42
            STRING_AGG(DISTINCT rpbp.name, ', ') as collection_by, --43
            st.name as solution_type_line,   --44
            -- New pickup information (added fields)
            MAX(pu_partner.name) as pickup_man,                     --45
            MAX(pdb.schedule_date) as pickup_date,                  --46
            MAX(pdb.assign_date) as assign_date,                    --47
            MAX(au_partner.name) as assign_by,                       --48
            MAX(pdb.distance) as distance                         --49

        from field_service as fs
        left join symptoms_lines syl on syl.order_id = fs.id
        left join symptoms_type syt on syt.id = syl.symptoms
        LEFT JOIN field_service AS fs_sub
            ON fs.imei_no = fs_sub.imei_no
            AND fs_sub.order_date BETWEEN fs.order_date - INTERVAL '30 days' AND fs.order_date
        left join repair_status as rs on rs.id = fs.repair_status1
        left join diagnosis_repair as ds on ds.order_id = fs.id
        left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = ds.id
        left join solution_type as st on st.id = dsl.solution_type
        left join add_part aprt on aprt.diagnosis_id = ds.id
        left join add_part_stock_lot_rel apspl on apspl.add_part_id = aprt.id
        left join stock_lot spl on spl.id = apspl.stock_lot_id
        left join quality_assurance qa on qa.order_id = fs.id
        left join res_users as rudel on rudel.id=fs.delivery_by
        left join res_partner as rpdel on rpdel.id = rudel.partner_id
        left join so_item_consumption soit on soit.diagnosis_id = ds.id
        left join product_product dspp on dspp.id = soit.product_id
        left join product_template as dspt on dspt.id = dspp.product_tmpl_id
        left join possible_solution_rel psrel on psrel.solution_line_id = dsl.id
        left join possible_solution_lines psol on psol.id = psrel.possibletype_id
        left join res_partner_category rpc on rpc.id = fs.customer_group
        left join service_type styp on styp.id = fs.service_type
        left join add_part as ap on ap.diagnosis_id = ds.id
        left join product_product as ap_pp on ap_pp.id = ap.part_id
        left join product_template as ap_pt on ap_pt.id = ap_pp.product_tmpl_id
        left join usl_purchase_requisition as upr on upr.part_line_id = ap.id
        left join engineer_observation as eo on eo.id = dsl.engineer_observation
        left join warranty_status as ws on ws.id = fs.warranty_status
        left join product_product as pp on pp.id = fs.product_id
        left join product_template as pt on pt.id = pp.product_tmpl_id
        left join product_brand pb ON pb.id = pt.brand_id
        left join product_model pm on pm.id = pt.product_model_id
        left join operating_unit as ou on ou.id = fs.departments
        left join res_branch as rb on rb.id = fs.branch_name
        left join res_branch as o_rb on o_rb.id = fs.so_created_branch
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
        -- Joins for pickup information (pickup.delivery.board)
        left join pickup_delivery_board pdb on pdb.service_order = fs.id and pdb.job_type = 'pickup'
        left join res_users pu on pu.id = pdb.logistic_user_id
        left join res_partner pu_partner on pu_partner.id = pu.partner_id
        left join res_users au on au.id = pdb.assigner_user_id
        left join res_partner au_partner on au_partner.id = au.partner_id

        WHERE {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {} AND {}

        group by
            fs.id,
            fs.order_date,
            fs.order_no,
            fs.old_order_no,
            rb.name,
            o_rb.name,
            fs.imei_no,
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
            pt.type,
            pb.name,
            pm.name,
            fs.product_receive_date,
            rs.repair_status,
            fs.so_transfer,
            fs.delivery_date,
            rpc.name,
            styp.name,
            cust_rp.city,
            rcst.name,
            rcu.name,
            fs.remark,
            dsl.id,
            st.id,
            eo.id
        """.format(
            where_start_date,
            where_end_date,
            where_customer_id,
            where_customer_type,
            where_csc_branch,
            where_company_id,
            where_department_id,
            where_warranty_status,
            where_repair_status,
            where_dealer_id,
            where_solution_type,
            where_service_type,
            where_engineer_id,
            where_receive_by,
            where_delivery_by,
            where_brand_id,
            where_product_categ,
            where_delivery_closed,
            where_repair_stage_only)

        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")

        report_name = 'Pickup and Delivery Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('E1:K1', 'Pickup and Delivery Report', wbf['header'])
        col = 0
        row = 5

        # Update base_widths to include 4 new columns (pickup man, pickup date, assign date, assign by)
        base_widths = [
            5,  # SL
            20,  # Service Order Date
            15,  # Service Order No
            20,  # Sub - Service Order No.
            15,  # CSC Name
            20,  # Current Position of SO
            20,  # Service Item IMEI/Serial No
            15,  # New IMEI/Serial No
            15,  # Warranty Status
            20,  # Department
            20,  # Current Location
            25,  # Dealer
            25,  # Customer/Company Name
            20,  # Visitor Name
            25,  # Customer/Company Mobile Number
            15,  # Visitor Mobile Number
            20,  # Customer/Company Email
            20,  # Visitor Email
            20,  # Product
            20,  # Product Type
            20,  # Product Brand
            20,  # Product Model
            20,  # Receive By
            20,  # Customer Reported Problems
            20,  # Department Received Date with Time
            20,  # Solution Type
            20,  # Repaired by
            20,  # Engineer Location
            20,  # Engineer Delivery Date
            20,  # Repair Status
            20,  # Repair at CSC
            20,  # Consumed Parts
            20,  # Repair TAT (Ready to Deliver)
            20,  # Transfer Status
            20,  # Service Order Delivery by
            20,  # Service Order Delivery Date
            20,  # Customer Type
            20,  # Service Type
            20,  # Customer Address
            20,  # Customer Remarks
            20,  # Engineer Remarks
            20,  # Repeated Times in last 30 days
            20,  # Collection date (logistics support)
            20,  # Collected by
            20,  # Handover to CSC date and time
            20,  # Pickup Man          <-- new
            20,  # Pickup Date         <-- new
            20,  # Assign Date         <-- new
            20,  # Assign By           <-- new
            20,  # Distance          <-- new
        ]
        widths = base_widths[:3] + [15] + base_widths[3:]
        for idx, width in enumerate(widths):
            worksheet.set_column(col + idx, col + idx, width)

        # Write headers (now 49 columns: original up to 45 + 4 new = 49)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "Service Order Date", wbf['header_orange'])
        worksheet.write(row, col + 2, "Service Order No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Old Service Order No", wbf['header_orange'])
        worksheet.write(row, col + 4, "Sub - Service Order No.", wbf['header_orange'])
        worksheet.write(row, col + 5, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Current Position of SO", wbf['header_orange'])
        worksheet.write(row, col + 7, "Service Item IMEI/Serial No", wbf['header_orange'])
        worksheet.write(row, col + 8, "New IMEI/Serial No", wbf['header_orange'])
        worksheet.write(row, col + 9, "Warranty Status", wbf['header_orange'])
        worksheet.write(row, col + 10, "Department", wbf['header_orange'])
        worksheet.write(row, col + 11, "Current Location", wbf['header_orange'])
        worksheet.write(row, col + 12, "Dealer ", wbf['header_orange'])
        worksheet.write(row, col + 13, "Customer/Company Name", wbf['header_orange'])
        worksheet.write(row, col + 14, "Visitor Name", wbf['header_orange'])
        worksheet.write(row, col + 15, "Customer/Company Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 16, "Visitor Mobile Number", wbf['header_orange'])
        worksheet.write(row, col + 17, "Customer/Company Email", wbf['header_orange'])
        worksheet.write(row, col + 18, "Visitor Email", wbf['header_orange'])
        worksheet.write(row, col + 19, "Product", wbf['header_orange'])
        worksheet.write(row, col + 20, "Product Type", wbf['header_orange'])
        worksheet.write(row, col + 21, "Product Brand", wbf['header_orange'])
        worksheet.write(row, col + 22, "Product Model", wbf['header_orange'])
        worksheet.write(row, col + 23, "Receive By", wbf['header_orange'])
        worksheet.write(row, col + 24, "Customer Reported Problems", wbf['header_orange'])
        worksheet.write(row, col + 25, "Department Received Date with Time", wbf['header_orange'])
        worksheet.write(row, col + 26, "Solution Type", wbf['header_orange'])
        worksheet.write(row, col + 27, "Repaired by", wbf['header_orange'])
        worksheet.write(row, col + 28, "Engineer Location", wbf['header_orange'])
        worksheet.write(row, col + 29, "Engineer Delivery date", wbf['header_orange'])
        worksheet.write(row, col + 30, "Repair Status", wbf['header_orange'])
        worksheet.write(row, col + 31, "Repair at CSC", wbf['header_orange'])
        worksheet.write(row, col + 32, "Consumed Parts", wbf['header_orange'])
        worksheet.write(row, col + 33, "Repair TAT (Ready to Deliver)", wbf['header_orange'])
        worksheet.write(row, col + 34, "Transfer Status", wbf['header_orange'])
        worksheet.write(row, col + 35, "Service Order Delivery by", wbf['header_orange'])
        worksheet.write(row, col + 36, "Service Order Delivery Date", wbf['header_orange'])
        worksheet.write(row, col + 37, "Customer Type", wbf['header_orange'])
        worksheet.write(row, col + 38, "Service Type", wbf['header_orange'])
        worksheet.write(row, col + 39, "Customer Address", wbf['header_orange'])
        worksheet.write(row, col + 40, "Customer Remarks", wbf['header_orange'])
        worksheet.write(row, col + 41, "Engineer Remarks", wbf['header_orange'])
        worksheet.write(row, col + 42, "Repeated Times in last 30 days", wbf['header_orange'])
        worksheet.write(row, col + 43, "Collection date (logistics support)", wbf['header_orange'])
        worksheet.write(row, col + 44, "Collected by", wbf['header_orange'])
        worksheet.write(row, col + 45, "Handover to CSC date and time", wbf['header_orange'])
        # New headers
        worksheet.write(row, col + 46, "Pickup Man", wbf['header_orange'])
        worksheet.write(row, col + 47, "Pickup Date", wbf['header_orange'])
        worksheet.write(row, col + 48, "Assign Date", wbf['header_orange'])
        worksheet.write(row, col + 49, "Assign By", wbf['header_orange'])
        worksheet.write(row, col + 50, "Distance", wbf['header_orange'])

        a = 1
        for value in result:
            repaired_raw = value[25]
            if isinstance(repaired_raw, dict):
                repaired_raw = repaired_raw.get('en_US') or next(iter(repaired_raw.values()), '')
            repaired_raw = (repaired_raw or '').strip()
            repaired_names = [p.strip() for p in repaired_raw.split(',') if p.strip()] if repaired_raw else []
            if not repaired_names:
                repaired_names = ['']
            eng_loc_val = value[26]
            if isinstance(eng_loc_val, dict):
                eng_loc_val = eng_loc_val.get('en_US') or next(iter(eng_loc_val.values()), '')
            eng_loc_val = eng_loc_val if eng_loc_val else ''
            loc_parts = [p.strip() for p in str(eng_loc_val).split(',') if p.strip()] if eng_loc_val else []

            for idx, rb_line in enumerate(repaired_names):
                row += 1
                worksheet.write(row, col, a)
                worksheet.write(row, col + 1, value[0].strftime('%Y-%m-%d %H:%M:%S'))
                worksheet.write(row, col + 2, value[1])
                worksheet.write(row, col + 3, value[2] if value[2] else '')
                worksheet.write(row, col + 4, 'null')
                worksheet.write(row, col + 5, value[3])
                worksheet.write(row, col + 6, value[4])
                worksheet.write(row, col + 7, value[5])
                worksheet.write(row, col + 8, value[6])
                worksheet.write(row, col + 9, value[7])
                worksheet.write(row, col + 10, value[8] if value[8] else 0)
                cur_loc = value[9]
                if isinstance(cur_loc, dict):
                    cur_loc = cur_loc.get('en_US') or next(iter(cur_loc.values()), '')
                worksheet.write(row, col + 11, cur_loc if cur_loc else '')
                worksheet.write(row, col + 12, value[10] if value[10] else 0)
                worksheet.write(row, col + 13, value[11] if value[11] else 0)
                worksheet.write(row, col + 14, value[12] if value[12] else 0)
                worksheet.write(row, col + 15, value[13] if value[13] else 0)
                worksheet.write(row, col + 16, value[14] if value[14] else 0)
                worksheet.write(row, col + 17, value[15] if value[15] else 0)
                worksheet.write(row, col + 18, value[16] if value[16] else 0)
                v = value[17]
                if isinstance(v, dict):
                    v = v.get('en_US') or next(iter(v.values()), '')
                worksheet.write(row, col + 19, v if v else 0)
                worksheet.write(row, col + 20, value[18] if value[18] else 0)
                worksheet.write(row, col + 21, value[19] if value[19] else 0)
                worksheet.write(row, col + 22, value[20] if value[20] else 0)
                worksheet.write(row, col + 23, value[21] if value[21] else 0)
                worksheet.write(row, col + 24, value[22] if value[22] else 0)
                worksheet.write(row, col + 25, value[23].strftime('%Y-%m-%d %H:%M:%S') if value[23] else '')
                worksheet.write(row, col + 26, value[44] if value[44] else '')
                worksheet.write(row, col + 27, rb_line)
                if loc_parts and idx < len(loc_parts):
                    loc_line = loc_parts[idx]
                elif len(loc_parts) == 1:
                    loc_line = loc_parts[0]
                else:
                    loc_line = eng_loc_val
                worksheet.write(row, col + 28, loc_line if loc_line else '')
                worksheet.write(row, col + 29, value[27].strftime('%Y-%m-%d %H:%M:%S') if value[27] else '')
                worksheet.write(row, col + 30, value[28] if value[28] else 0)
                worksheet.write(row, col + 31, '')
                worksheet.write(row, col + 32, value[29] if value[29] else 0)
                if value[30]:
                    tat_total_seconds = value[30].total_seconds()
                    days = tat_total_seconds // 86400
                    tat_str = f"{int(days)} days"
                else:
                    tat_str = "0 days"
                worksheet.write(row, col + 33, tat_str)
                worksheet.write(row, col + 34, 'False' if value[31] == 0 else 'True')
                worksheet.write(row, col + 35, value[32] if value[32] else 0)
                worksheet.write(row, col + 36, value[33].strftime('%Y-%m-%d') if value[33] else '')
                customer_type_val = value[34]
                if isinstance(customer_type_val, dict):
                    customer_type_val = customer_type_val.get('en_US') or next(iter(customer_type_val.values()), '')
                worksheet.write(row, col + 37, customer_type_val if customer_type_val else '')
                service_type_val = value[35]
                if isinstance(service_type_val, dict):
                    service_type_val = service_type_val.get('en_US') or next(iter(service_type_val.values()), '')
                worksheet.write(row, col + 38, service_type_val if service_type_val else '')
                worksheet.write(row, col + 39,
                                str(value[36] or '') + ',' + str(value[37] or '') + ',' + str(value[38] or ''))
                worksheet.write(row, col + 40, html2plaintext(value[39]))
                worksheet.write(row, col + 41, value[40] if value[40] else 0)
                worksheet.write(row, col + 42, value[41] if value[41] else 0)
                worksheet.write(row, col + 43, value[42].strftime('%Y-%m-%d %H:%M:%S') if value[42] else '')
                worksheet.write(row, col + 44, value[43] if value[43] else '')
                worksheet.write(row, col + 45, 'null')
                # Write new pickup fields (columns 46,47,48,49)
                worksheet.write(row, col + 46, value[45] if value[45] else '')  # pickup_man
                worksheet.write(row, col + 47,
                                value[46].strftime('%Y-%m-%d') if value[46] else '')  # pickup_date (scheduled)
                worksheet.write(row, col + 48,
                                value[47].strftime('%Y-%m-%d %H:%M:%S') if value[47] else '')  # assign_date
                worksheet.write(row, col + 49, value[48] if value[48] else '')  # assign_by
                worksheet.write(row, col + 50, value[49] if value[49] else '')  # Distance
                a += 1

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