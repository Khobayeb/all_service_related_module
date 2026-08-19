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


class ServiceOrderPendingWizard(models.TransientModel):
    _name = 'service.order.pending.wizard'
    _description = 'Service Order Pending Wizard'

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self:self.env.company.id)
    department_id = fields.Many2one('operating.unit',string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)
    engineer_wise = fields.Boolean(string="Engineer Wise")
    department_wise = fields.Boolean(string="Department Wise")
    repair_status_id = fields.Many2many('repair.status', string="Repair Status")
    aging_days = fields.Integer('Aging Days')

    @staticmethod
    def _normalize_row_value_for_key(value):
        """Convert potentially unhashable values (dict/list) into hashable ones."""
        if isinstance(value, dict):
            return tuple(sorted((k, ServiceOrderPendingWizard._normalize_row_value_for_key(v)) for k, v in value.items()))
        if isinstance(value, list):
            return tuple(ServiceOrderPendingWizard._normalize_row_value_for_key(v) for v in value)
        return value

    @classmethod
    def _deduplicate_rows(cls, rows):
        """Preserve order while removing duplicate SQL rows."""
        unique_rows = []
        seen = set()
        for row in rows:
            row_key = tuple(cls._normalize_row_value_for_key(value) for value in row)
            if row_key in seen:
                continue
            seen.add(row_key)
            unique_rows.append(row)
        return unique_rows

    @staticmethod
    def _deduplicate_by_service_order(rows):
        """
        Keep one row per service order number.
        The query ordering decides which row is kept first (latest/highest priority).
        """
        unique_rows = []
        seen_orders = set()
        for row in rows:
            service_order_no = row[0]
            if service_order_no in seen_orders:
                continue
            seen_orders.add(service_order_no)
            unique_rows.append(row)
        return unique_rows

    @staticmethod
    def _display_value(value):
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith('{') and stripped.endswith('}'):
                try:
                    import json
                    value = json.loads(stripped)
                except Exception:
                    return value
        if isinstance(value, dict):
            if not value:
                return ''
            return value.get('en_US', '') or value.get(list(value.keys())[0], '') or str(value)
        if isinstance(value, (list, tuple)):
            return ', '.join(
                str(ServiceOrderPendingWizard._display_value(item)) for item in value if item
            )
        return value if value else ''

    @staticmethod
    def _display_datetime(value):
        if not value:
            return ''
        return value.strftime('%Y-%m-%d %H:%M:%S') if hasattr(value, 'strftime') else value

    @staticmethod
    def _display_number(value):
        return value if value else 0

    def _service_order_pending_report_columns(self):
        return [
            {'header': 'SL', 'width': 5, 'value': None},
            {'header': 'CSC Name', 'width': 15, 'value': lambda record: self._display_value(record[2])},
            {'header': 'Current Position', 'width': 20, 'value': lambda record: self._display_value(record[3])},
            {'header': 'Service Order Date', 'width': 20, 'value': lambda record: self._display_datetime(record[1])},
            {'header': 'Service Order No.', 'width': 20, 'value': lambda record: self._display_value(record[0])},
            {'header': 'Product', 'width': 25, 'value': lambda record: self._display_value(record[8])},
            {'header': 'Serial/IMEI', 'width': 25, 'value': lambda record: self._display_value(record[9])},
            {'header': 'Warranty Status', 'width': 20, 'value': lambda record: self._display_value(record[10])},
            {'header': 'Department', 'width': 20, 'value': lambda record: self._display_value(record[4])},
            {'header': 'Customer Name', 'width': 15, 'value': lambda record: self._display_value(record[5])},
            {'header': 'Mobile', 'width': 15, 'value': lambda record: self._display_value(record[6])},
            {'header': 'Email', 'width': 20, 'value': lambda record: self._display_value(record[7])},
            {'header': 'Repair Status', 'width': 20, 'value': lambda record: self._display_value(record[18])},
            {'header': 'TAT', 'width': 20, 'value': lambda record: self._display_number(record[19])},
            {'header': 'Old Order No.', 'width': 15, 'value': lambda record: self._display_value(record[60])},
            {'header': 'Engineer Name', 'width': 25, 'value': lambda record: self._display_value(record[11])},
            {'header': 'Engineer Location', 'width': 15, 'value': lambda record: self._display_value(record[12])},
            {'header': 'Assign to engineer Date', 'width': 20, 'value': lambda record: self._display_datetime(record[13])},
            {'header': 'Diagnosis By', 'width': 20, 'value': lambda record: self._display_value(record[14])},
            {'header': 'Diagnosis Date', 'width': 20, 'value': lambda record: self._display_datetime(record[15])},
            {'header': 'Customer Reported Problem', 'width': 20, 'value': lambda record: self._display_value(record[16])},
            {'header': 'Engineer Reported Problems', 'width': 20, 'value': lambda record: self._display_value(record[17])},
            {'header': 'Pending Parts Name', 'width': 20, 'value': lambda record: self._display_value(record[20])},
            {'header': 'ETA', 'width': 20, 'value': lambda record: self._display_datetime(record[21])},
            {'header': 'Repair By', 'width': 20, 'value': lambda record: self._display_value(record[22])},
            {'header': 'Repair By Engineer Location', 'width': 20, 'value': lambda record: self._display_value(record[23])},
            {'header': 'Repair Date', 'width': 20, 'value': lambda record: self._display_datetime(record[24])},
            {'header': 'Engineer Remarks', 'width': 20, 'value': lambda record: self._display_value(record[46])},
            {'header': 'Customer Remarks', 'width': 20, 'value': lambda record: self._display_value(record[45])},
            {'header': 'Remarks', 'width': 20, 'value': lambda record: self._display_value(record[61])},
            {'header': 'Parts Query No.', 'width': 20, 'value': lambda record: self._display_value(record[56])},
            {'header': 'Parts Query Date and Time', 'width': 20, 'value': lambda record: self._display_datetime(record[50])},
            {'header': 'Price Quotation Sent Date', 'width': 20, 'value': lambda record: self._display_datetime(record[48])},
            {'header': 'Price Quotation Sent to Cx Date and Time', 'width': 20, 'value': lambda record: self._display_datetime(record[49])},
            {'header': 'Customer Consent Date and time', 'width': 20, 'value': lambda record: self._display_datetime(record[51])},
            {'header': 'Purchase Approval Raised by', 'width': 20, 'value': lambda record: self._display_value(record[52])},
            {'header': 'Purchase Approval Raised Date', 'width': 20, 'value': lambda record: self._display_datetime(record[53])},
            {'header': 'Purchase Approval Approved by', 'width': 20, 'value': lambda record: self._display_value(record[54])},
            {'header': 'Purchase Approval Approved Date', 'width': 20, 'value': lambda record: self._display_datetime(record[55])},
            {'header': 'Part Claim/Order Number', 'width': 20, 'value': lambda record: self._display_value(record[57])},
            {'header': 'Parts Order/Claim Date', 'width': 20, 'value': lambda record: self._display_datetime(record[58])},
            {'header': 'Parts Received Date', 'width': 20, 'value': lambda record: self._display_datetime(record[59])},
            {'header': 'Customer Type', 'width': 20, 'value': lambda record: self._display_value(record[26])},
            {'header': 'Solution Type', 'width': 20, 'value': lambda record: self._display_value(record[27])},
            {'header': 'Possible Solution', 'width': 25, 'value': lambda record: self._display_value(record[62])},
            {'header': 'Service Type', 'width': 20, 'value': lambda record: self._display_value(record[28])},
            {'header': 'Severity', 'width': 20, 'value': lambda record: self._display_value(record[29])},
            {'header': 'Transfer Status', 'width': 20, 'value': lambda record: self._display_value(record[30])},
            {'header': 'CSC Transfer By', 'width': 20, 'value': lambda record: self._display_value(record[31])},
            {'header': 'CSC Transfer No.', 'width': 20, 'value': lambda record: self._display_value(record[32])},
            {'header': 'CSC Transfer Date', 'width': 20, 'value': lambda record: self._display_datetime(record[33])},
            {'header': 'HO Transfer Received by', 'width': 20, 'value': lambda record: self._display_value(record[34])},
            {'header': 'HO Transfer Received No.', 'width': 20, 'value': lambda record: self._display_value(record[32])},
            {'header': 'HO Transfer Received Date', 'width': 20, 'value': lambda record: self._display_datetime(record[35])},
            {'header': 'CSC Transfer Delay', 'width': 20, 'value': lambda record: self._display_value(record[36])},
            {'header': 'HO Transfer By [Employee Name]', 'width': 20, 'value': lambda record: self._display_value(record[37])},
            {'header': 'HO Transfer No.', 'width': 20, 'value': lambda record: self._display_value(record[38])},
            {'header': 'HO Transfer Date.', 'width': 20, 'value': lambda record: self._display_datetime(record[39])},
            {'header': 'CSC Transfer Received by', 'width': 20, 'value': lambda record: self._display_value(record[40])},
            {'header': 'CSC Transfer Received No.', 'width': 20, 'value': lambda record: self._display_value(record[38])},
            {'header': 'CSC Transfer Received Date', 'width': 20, 'value': lambda record: self._display_datetime(record[41])},
            {'header': 'HO Transfer Delay', 'width': 20, 'value': lambda record: self._display_value(record[42])},
            {'header': 'Repeated Times in last 30 days', 'width': 20, 'value': lambda record: self._display_number(record[43])},
        ]

    def _write_pending_report_headers(self, worksheet, row, col, columns, wbf):
        for index, column in enumerate(columns):
            worksheet.write(row, col + index, column['header'], wbf['header_orange'])

    def _write_pending_report_row(self, worksheet, row, col, serial_no, record, columns, wbf):
        for index, column in enumerate(columns):
            value = serial_no if column['value'] is None else column['value'](record)
            if isinstance(value, (dict, list, tuple)):
                value = self._display_value(value)
            worksheet.write(row, col + index, value, wbf['data_text'])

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
                'engineer_wise':self.engineer_wise,
                'department_wise':self.department_wise,
                'repair_status_id':self.repair_status_id,
                'aging_days':self.aging_days,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        # Handle case when dates are not provided
        if not start_date or not end_date:
            # You can either set default dates here or modify the query to handle NULL dates
            if not start_date:
                start_date = datetime.strptime('2025-10-10', '%Y-%m-%d').date()
            if not end_date:
                end_date = fields.Date.today()

        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        engineer_wise = data['form']['engineer_wise']
        department_wise = data['form']['department_wise']
        repair_status_id = data['form']['repair_status_id']
        aging_days = data['form']['aging_days']
        where_conditions = [
            "log_rs.is_closed = false",
            "COALESCE(fs.order_date, fs.create_date)::DATE between %s and %s",
        ]
        params = [start_date, end_date]
        if branch_id:
            where_conditions.append("fs.origin_branch = ANY(%s)")
            params.append(branch_id.ids)
        if company_id:
            where_conditions.append("fs.company_id = ANY(%s)")
            params.append(company_id.ids)
        if department_id:
            where_conditions.append("fs.departments = ANY(%s)")
            params.append(department_id.ids)
        if repair_status_id:
            where_conditions.append("fs.repair_status1 = ANY(%s)")
            params.append(repair_status_id.ids)
        if aging_days:
            where_conditions.append("EXTRACT(DAY FROM CURRENT_TIMESTAMP - COALESCE(fs.order_date, fs.create_date)) >= %s")
            params.append(aging_days)
        query = """
            WITH latest_stl AS (
                SELECT DISTINCT ON (service_order_id)
                    *
                FROM service_transaction_log
                ORDER BY service_order_id, id DESC
            ),
            symptoms AS (
                SELECT
                    sym_lines.order_id,
                    STRING_AGG(DISTINCT sym_type.symptom, ',') AS customer_reported_problem
                FROM symptoms_lines AS sym_lines
                JOIN symptoms_type AS sym_type ON sym_type.id = sym_lines.symptoms
                GROUP BY sym_lines.order_id
            ),
            latest_remark AS (
                SELECT DISTINCT ON (rm_hs.order_id)
                    rm_hs.order_id,
                    rm_ln.remarks
                FROM remarks_history AS rm_hs
                JOIN remarks_lines AS rm_ln ON rm_ln.remark_id = rm_hs.id
                ORDER BY rm_hs.order_id, rm_ln.remarked_date DESC
            ),
            latest_diag AS (
                SELECT DISTINCT ON (dl_log.service_transaction_log_id)
                    dl_log.service_transaction_log_id,
                    dr_l.id AS diagnosis_repair_lines_id,
                    dr_l.solution_type,
                    dr_l.remarks
                FROM diagnosis_line_log_rels AS dl_log
                JOIN diagnosis_repair_lines AS dr_l ON dr_l.id = dl_log.diagnosis_repair_lines_id
                ORDER BY dl_log.service_transaction_log_id, dr_l.id DESC
            ),
            diag_possible_solution AS (
                SELECT
                    ld.service_transaction_log_id,
                    STRING_AGG(DISTINCT COALESCE(
                        NULLIF(to_jsonb(psl.possible_solution)->>'en_US', ''),
                        NULLIF(trim(both '"' FROM to_jsonb(psl.possible_solution)::text), '')
                    ), ', ') AS possible_solution
                FROM latest_diag AS ld
                LEFT JOIN possible_solution_rel AS psr ON psr.solution_line_id = ld.diagnosis_repair_lines_id
                LEFT JOIN possible_solution_lines AS psl ON psl.id = psr.possibletype_id
                GROUP BY ld.service_transaction_log_id
            )
            SELECT DISTINCT ON (fs.order_no)
                fs.order_no as service_order_no,
                COALESCE(fs.order_date, fs.create_date) as order_date,
                csc_rb.name as csc_name,
                current_rb.name as current_position,
                dept.name as department,
                fs_rp.name as customer,
                fs.phone as mobile,
                fs.email as email,
                fs_pt.name as product,
                fs.imei_no as imei_no,
                fs_ws.name as warranty_status,
                stl.assign_engineer_user_name as engineer_name,
                csc_rb.name as engineer_location,
                stl.assign_to_engineer_date as assign_engineer_date,
                stl.diagnosis_by_name as diagnosis_by,
                stl.diagnosis_date_time as diagnosis_date,
                sym.customer_reported_problem as customer_reported_problem,
                stl.engineer_observation as engineer_reported_problem,
                log_rs.repair_status as repair_status,
                EXTRACT(DAY FROM CURRENT_TIMESTAMP - COALESCE(fs.order_date, fs.create_date)) AS pending_duration,
                stl.pending_parts_name as pending_parts_name,
                fs.p_delivery_date as eta,
                stl.repair_by_name as repair_by,
                current_rb.name as repair_location,
                stl.repair_date_time as repair_date,
                stl.customer_consent_date_time as customer_consent_date_time,
                fs_rpc.name as customer_type,
                fs_st.name as solution_type,
                fs_srt.name as service_type,
                fs.severity as severity,
                stl.transfer_status as transfer_status,
                stl.csc_transfer_by_name as csc_transfer_by,
                stl.csc_transfer_no as csc_transfer_no,
                stl.csc_transfer_date as csc_transfer_date,
                stl.ho_transfer_received_by_name as ho_transfer_received_by,
                stl.ho_transfer_received_date as ho_transfer_received_date,
                extract(day from stl.ho_transfer_received_date - COALESCE(fs.order_date, fs.create_date)) as csc_transfer_delay,
                stl.ho_transfer_by_name as ho_transfer_by,
                stl.ho_transfer_no as ho_transfer_no,
                stl.ho_transfer_date as ho_transfer_date,
                stl.csc_transfer_received_by_name as csc_transfer_received_by,
                stl.csc_transfer_received_date as cs_transfer_received_date,
                extract(day from stl.csc_transfer_received_date - COALESCE(fs.order_date, fs.create_date)) as ho_transfer_delay,
                stl.repeated_time_in_last_30_days as repeated_time_in_last_30_days,
                stl.transfer_received_by_dept_date_time as tech_ops_receive_date,
                regexp_replace(fs.remark, E'<[^>]*>', '', 'g') AS customer_remarks,
                rm.remarks as engineer_remarks,
                stl.price_quotation_no as pq_name,
                stl.price_quotation_sent_date as pq_date,
                stl.price_quotation_sent_to_cx_date_time as pq_sent_to_cx,
                stl.parts_query_date_time as p_query_date,
                stl.customer_consent_date_time as cust_con_date,
                stl.purchase_approval_raise_by_name as pur_app_raised_by,
                stl.purchase_approval_date as pur_app_raised_date,
                stl.purchase_approval_approve_by_name as pur_app_approve_by,
                stl.purchase_approval_approve_date as pur_app_approve_date,
                stl.parts_query_no as p_query_name,
                stl.part_claim_order_number as part_claim_no,
                stl.parts_order_claim_date as part_claim_date,
                stl.parts_received_date as parts_receive_date,
                fs.old_order_no as old_order_no,
                ld.remarks as remarks,
                dps.possible_solution as possible_solution
            FROM field_service AS fs
            LEFT JOIN latest_stl AS stl ON stl.service_order_id = fs.id
            LEFT JOIN symptoms AS sym ON sym.order_id = fs.id
            LEFT JOIN latest_remark AS rm ON rm.order_id = fs.id
            LEFT JOIN latest_diag AS ld ON ld.service_transaction_log_id = stl.id
            LEFT JOIN diag_possible_solution AS dps ON dps.service_transaction_log_id = stl.id
            LEFT JOIN res_branch AS current_rb ON current_rb.id = fs.branch_name
            LEFT JOIN res_branch AS csc_rb ON csc_rb.id = fs.origin_branch
            LEFT JOIN operating_unit AS dept ON dept.id = fs.departments
            LEFT JOIN res_partner AS fs_rp ON fs_rp.id = fs.retail
            LEFT JOIN product_product AS fs_pp ON fs_pp.id = fs.product_id
            LEFT JOIN product_template AS fs_pt ON fs_pt.id = fs_pp.product_tmpl_id
            LEFT JOIN warranty_status AS fs_ws ON fs_ws.id = fs.warranty_status
            LEFT JOIN res_partner_category AS fs_rpc ON fs_rpc.id = fs.customer_group
            LEFT JOIN solution_type AS fs_st ON fs_st.id = ld.solution_type
            LEFT JOIN service_type AS fs_srt ON fs_srt.id = fs.service_type
            LEFT JOIN repair_status AS log_rs ON log_rs.id = fs.repair_status1
            WHERE {where_clause}
            ORDER BY fs.order_no DESC, stl.diagnosis_date_time DESC NULLS LAST, stl.repair_date_time DESC NULLS LAST
            """.format(where_clause=" and ".join(where_conditions))

        self._cr.execute(query, tuple(params))
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given date range.")

        if self.department_wise and not self.engineer_wise:
            report_name = 'Department Wise Service Order Pending Report'
        elif not self.department_wise and self.engineer_wise:
            report_name = 'Engineer Wise Service Order Pending Report'
        elif self.engineer_wise and self.department_wise:
            report_name = 'Engineer and Department Wise Service Order Report'
        else:
            report_name = 'Service Order Pending Report'

        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)

        worksheet.merge_range('E1:K1', report_name, wbf['header'])
        col = 0
        row = 5
        report_columns = self._service_order_pending_report_columns()
        for index, column in enumerate(report_columns):
            worksheet.set_column(col + index, col + index, column['width'])
        if department_wise and not engineer_wise:
            departments = {}
            for value in result:
                department = value[4]
                if department not in departments:
                    departments[department] = []
                departments[department].append(value)
            row = 6
            for department, department_data in departments.items():
                worksheet.merge_range(row, col, row, col + 5, f"Department: {department}", wbf['header'])
                row += 2
                self._write_pending_report_headers(worksheet, row, col, report_columns, wbf)
                row += 1
                for idx, record in enumerate(department_data, start=1):
                    self._write_pending_report_row(worksheet, row, col, idx, record, report_columns, wbf)
                    row += 1
                row += 2
        elif engineer_wise and not department_wise:
            engineers = {}
            for value in result:
                engineer = value[11]
                if engineer not in engineers:
                    engineers[engineer] = []
                engineers[engineer].append(value)
            row = 6
            for engineer, engineer_data in engineers.items():
                worksheet.merge_range(row, col, row, col + 5, f"Engineer: {engineer}", wbf['header'])
                row += 2
                self._write_pending_report_headers(worksheet, row, col, report_columns, wbf)
                row += 1
                for idx, record in enumerate(engineer_data, start=1):
                    self._write_pending_report_row(worksheet, row, col, idx, record, report_columns, wbf)
                    row += 1
                row += 2
        elif department_wise and engineer_wise:
            dept_engineer = {}
            for value in result:
                department = value[4]
                engineer = value[11]
                if department not in dept_engineer:
                    dept_engineer[department] = {}
                if engineer not in dept_engineer[department]:
                    dept_engineer[department][engineer] = []
                dept_engineer[department][engineer].append(value)
            row = 6
            for dept, engineer_data in dept_engineer.items():
                worksheet.merge_range(row, col, row, col + 5, f"Department: {dept}", wbf['header'])
                row += 1
                for engineer, data in engineer_data.items():
                    worksheet.merge_range(row, col, row, col + 5, f"Engineer: {engineer}", wbf['sub_header'])
                    row += 2
                    self._write_pending_report_headers(worksheet, row, col, report_columns, wbf)
                    row += 1
                    for idx, record in enumerate(data, start=1):
                        self._write_pending_report_row(worksheet, row, col, idx, record, report_columns, wbf)
                        row += 1
                    row += 2
        else:
            self._write_pending_report_headers(worksheet, row, col, report_columns, wbf)
            a = 1
            for record in result:
                row += 1
                self._write_pending_report_row(worksheet, row, col, a, record, report_columns, wbf)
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
            {'bold': 1, 'align': 'center', 'bg_color': '#12cd02', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['sub_header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#cdfec9', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['sub_header'].set_border()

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
        wbf['data_text'] = workbook.add_format({'align': 'center'})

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