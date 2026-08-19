import base64
from io import BytesIO

import xlsxwriter
import xlwt

from odoo import api, fields, models
from odoo.exceptions import ValidationError, UserError
from odoo.tools.safe_eval import datetime
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64


class CsatRecoveryReportWizard(models.TransientModel):
    _name = "csat.recovery.report.wizard"
    _description = "Csat Recovery Report Wizard"

    date_from = fields.Date(string="Date From", default=fields.Date.today)
    date_to = fields.Date(string="Date To", default=fields.Date.today)
    department = fields.Many2one('operating.unit',string="Department")

    datas = fields.Binary(string="Excel File", readonly=True)
    datas_fname = fields.Char(string="Filename")

    def get_xlsx_report(self):
        query = """
            SELECT
                survey.id AS survey_id,
                br.name AS csc_name,
                ou.name AS department,
                so.order_no,
                so.order_date,
                pt.name AS product,
                pb.name AS brand,
                so.imei_no AS serial_imei,
                ws.name AS warranty_status,
                ptr.name AS customer,
                ptr.mobile AS contact,
                ptr.email AS email,
                ptrc.name AS customer_type,
                st.name AS service_type,
                stl.receive_by_name AS receive_by,
                rs.repair_status,
                so.delivery_date,
                stl.so_delivery_by_name,
                suil.question_id AS question_id,
                CASE 
                    WHEN sqa.value IS NOT NULL THEN sqa.value::text
                    ELSE suil.value_char_box
                END AS answer,
                br.name AS delivery_location,
                string_agg(rp.name, ', ') AS repaired_by,
                string_agg(slt.name, ', ') AS solution_type,
                survey.reason AS why_dissatisfied,
                crs.status AS recovery_status,
                survey.action_taken AS solution_for_satisfaction,
                survey.csc_remarks AS csc_remarks,
                survey.feedback_date AS csc_feedback_date,
                survey.feedback_tat AS feedback_tat,
                survey.sqa_verification AS sqa_verification,
                survey.recovery_remarks AS recovery_remarks
            FROM survey_user_input AS survey
            LEFT JOIN survey_user_input_line AS suil ON suil.user_input_id = survey.id
            LEFT JOIN field_service AS so ON so.id = survey.so_id
            LEFT JOIN res_branch AS br ON br.id = so.branch_name
            LEFT JOIN operating_unit AS ou ON ou.id = so.departments
            LEFT JOIN product_product AS pr ON pr.id = so.product_id
            LEFT JOIN product_template AS pt ON pt.id = pr.product_tmpl_id
            LEFT JOIN product_brand AS pb ON pb.id = pt.brand_id
            LEFT JOIN warranty_status AS ws ON ws.id = so.warranty_status
            LEFT JOIN res_partner AS ptr ON ptr.id = so.customer_id
            LEFT JOIN res_partner_category AS ptrc ON ptrc.id = so.customer_group
            LEFT JOIN service_type AS st ON st.id = so.service_type
            LEFT JOIN service_transaction_log AS stl ON so.id = stl.service_order_id
            LEFT JOIN repair_status AS rs ON rs.id = so.repair_status1
            LEFT JOIN survey_question_answer AS sqa ON sqa.id = suil.suggested_answer_id
            LEFT JOIN diagnosis_repair AS dr ON dr.order_id = so.id
            LEFT JOIN diagnosis_repair_lines AS drl ON drl.diagnosis_repair = dr.id
            LEFT JOIN res_users AS ru ON ru.id = drl.engineer
            LEFT JOIN res_partner AS rp ON rp.id = ru.partner_id
            LEFT JOIN solution_type AS slt ON slt.id = drl.solution_type
            LEFT JOIN csat_recovery_status AS crs ON crs.id = survey.recovery_status
            WHERE survey.is_dissatisfied = True
        """

        if self.date_from and self.date_to:
            query += " AND so.order_date::DATE between '{}' and '{}'".format(self.date_from.strftime(DATETIME_FORMAT),
                                        self.date_to.strftime(DATETIME_FORMAT))

        if self.department:
            query += " AND ou.id = {}".format(self.department.id)


        query += """
            GROUP BY survey.id, br.name, ou.name, so.order_no, so.order_date, pt.name, pb.name,
                     so.imei_no, ws.name, ptr.name, ptr.mobile, ptr.email, ptrc.name, st.name,
                     stl.receive_by_name, rs.repair_status, so.delivery_date, stl.so_delivery_by_name,
                     suil.question_id, sqa.value, suil.value_char_box, why_dissatisfied, crs.status,
                     solution_for_satisfaction, csc_remarks, csc_feedback_date, feedback_tat,
                     sqa_verification, survey.recovery_remarks
            ORDER BY ou.name, so.order_no
        """

        self.env.cr.execute(query)
        data = self.env.cr.dictfetchall()

        grouped_data = {}
        question_titles = {}

        if not data:
            raise UserError('No data found for the given date range.')

        for record in data:
            survey_id = record.get('survey_id')
            department = record.get('department')

            if department not in grouped_data:
                grouped_data[department] = {}
            if survey_id not in grouped_data[department]:
                grouped_data[department][survey_id] = {
                    **{key: record.get(key) for key in record if key not in ['question_id', 'answer']},
                    'answers': {}
                }

            question_id = record.get('question_id')
            if question_id and question_id not in question_titles:
                self.env.cr.execute("SELECT title FROM survey_question WHERE id = %s", (question_id,))
                question_text = self.env.cr.fetchone()
                if question_text:
                    question_titles[question_id] = question_text[0]

            if question_id:
                grouped_data[department][survey_id]['answers'][question_titles[question_id]] = record.get('answer')

        output = BytesIO()
        workbook = xlsxwriter.Workbook(output)
        date_format = workbook.add_format({'num_format': 'yyyy-mm-dd'})
        text_wrap_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})
        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#FFDDC1',
            'text_wrap': True,
            'valign': 'vcenter',
            'align': 'center',
            'font_color': 'black',
            'border': 1
        })
        title_format = workbook.add_format({
            'bold': True,
            'bg_color': '#E6F4EA',
            'font_size': 14,
            'align': 'center',
            'valign': 'vcenter',
            'border': 0
        })

        fixed_headers = ['CSC Name', 'Order No', 'Order Date', 'Product', 'Brand', 'Serial IMEI',
                         'Warranty Status', 'Customer', 'Contact', 'Email', 'Customer Type',
                         'Service Type', 'Solution Type', 'Received By', 'Repair Status', 'Repaired By',
                         'Delivery Location', 'Delivery Date', 'Delivery By']

        new_fixed_headers = [
            'Why Dissatisfied', 'Recovery Status', 'Solution for Satisfaction',
            'CSC Remarks', 'CSC Feedback Date', 'Feedback TAT',
            'SQA Verification', 'Recovery Remarks'
        ]

        for department, surveys in grouped_data.items():
            worksheet = workbook.add_worksheet(department[:31])
            dynamic_headers = list({title for survey in surveys.values() for title in survey['answers'].keys()})
            headers = fixed_headers + dynamic_headers + new_fixed_headers

            max_lengths = {header: len(header) for header in headers}

            worksheet.merge_range(0, 0, 0, len(headers) - 1, f"CSAT Recovery Report: {department}", title_format)

            for col, header in enumerate(headers):
                worksheet.write(1, col, header, header_format)

            for row_idx, (survey_id, survey_data) in enumerate(surveys.items(), start=2):
                answers = survey_data.pop('answers', {})
                # Write fixed header data
                for col_idx, header in enumerate(fixed_headers):
                    value = survey_data.get(header.lower().replace(" ", "_"))
                    if header == 'Order Date':
                        worksheet.write_datetime(row_idx, col_idx, value, date_format)
                    else:
                        worksheet.write(row_idx, col_idx, value, text_wrap_format)
                    max_lengths[header] = max(max_lengths[header], len(str(value)))

                # Write dynamic header data
                for col_idx, question in enumerate(dynamic_headers, start=len(fixed_headers)):
                    answer = answers.get(question, '')
                    worksheet.write(row_idx, col_idx, answer, text_wrap_format)
                    max_lengths[question] = max(max_lengths.get(question, 0), len(str(answer)))

                # Write new fixed header data
                for col_idx, header in enumerate(new_fixed_headers, start=len(fixed_headers) + len(dynamic_headers)):
                    value = survey_data.get(header.lower().replace(" ", "_"))
                    if header == 'CSC Feedback Date' and value:
                        try:
                            if isinstance(value, str):
                                value = fields.Datetime.from_string(value)
                            worksheet.write_datetime(row_idx, col_idx, value, date_format)
                        except Exception:
                            worksheet.write(row_idx, col_idx, str(value), text_wrap_format)
                    else:
                        worksheet.write(row_idx, col_idx, value, text_wrap_format)
                    max_lengths[header] = max(max_lengths.get(header, 0), len(str(value)))

            for col_idx, header in enumerate(headers):
                worksheet.set_column(col_idx, col_idx, max_lengths[header] + 2)

        workbook.close()

        attachment = self.env['ir.attachment'].create({
            'name': 'csat_recovery_report.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.getvalue()),
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}/csat_recovery_report.xlsx',
            'target': 'self',
        }