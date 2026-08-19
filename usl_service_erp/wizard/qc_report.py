from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime, date
from odoo.exceptions import UserError


class QCReportWizard(models.TransientModel):
    _name = "qc.report"
    _description = "QC Report"


    date_from = fields.Date(string="From Date")
    date_to = fields.Date(string="To Date",default=fields.Date.today())
    service_order_id = fields.Many2many("field.service", string="Service Order")
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)


    def action_print_excel_report(self):
        for rec in self:
            # Build dynamic WHERE clause based on wizard filters
            where_clauses = ["rs.is_closed=false"]
            params = []

            # Date range filter on Service Order Date
            if rec.date_from:
                where_clauses.append("fs.order_date::date >= %s")
                params.append(rec.date_from)
            if rec.date_to:
                where_clauses.append("fs.order_date::date <= %s")
                params.append(rec.date_to)

            # Company filter
            if rec.company_id:
                where_clauses.append("fs.company_id = %s")
                params.append(rec.company_id.id)

            # Service Order filter
            if rec.service_order_id:
                where_clauses.append("fs.id in %s")
                params.append(tuple(rec.service_order_id.ids))

            where_clause = " and ".join(where_clauses)

            # One row per service order — child data pre-aggregated in CTEs (avoids join explosion).
            query = """WITH                         diag_agg AS (
                            SELECT
                                dr.order_id,
                                MAX(eo.engineer_observation) AS engineer_reported_problem,
                                STRING_AGG(DISTINCT slt.name, ', ') AS solution_type
                            FROM diagnosis_repair dr
                            JOIN diagnosis_repair_lines drl ON drl.diagnosis_repair = dr.id
                            LEFT JOIN engineer_observation eo ON eo.id = drl.engineer_observation
                            LEFT JOIN solution_type slt ON slt.id = drl.solution_type
                            GROUP BY dr.order_id
                        ),
                        new_serial_agg AS (
                            SELECT
                                sic.so_id,
                                STRING_AGG(DISTINCT sic.new_serial, ', ') AS new_serial_imei
                            FROM so_item_consumption sic
                            WHERE sic.new_serial IS NOT NULL
                              AND TRIM(sic.new_serial) != ''
                            GROUP BY sic.so_id
                        ),
                        remarks_agg AS (
                            SELECT
                                dr.order_id,
                                STRING_AGG(DISTINCT drl.remarks, ', ') AS remarks_for_qc_team
                            FROM diagnosis_repair dr
                            JOIN diagnosis_repair_lines drl ON drl.diagnosis_repair = dr.id
                            WHERE drl.remarks IS NOT NULL
                              AND TRIM(drl.remarks) != ''
                            GROUP BY dr.order_id
                        ),
                        qa_category_agg AS (
                            SELECT
                                qa.order_id,
                                STRING_AGG(DISTINCT qc_cat.category, ', ') AS qa_category_name
                            FROM quality_assurance qa
                            JOIN qc_category qc_cat ON qc_cat.id = qa.qc_category_list
                            WHERE qc_cat.category IS NOT NULL
                            GROUP BY qa.order_id
                        ),
                        qa_desc_agg AS (
                            SELECT
                                qa.order_id,
                                STRING_AGG(
                                    DISTINCT COALESCE(qcl.name, qacl.description1), ', '
                                ) AS qa_description_check,
                                COUNT(DISTINCT COALESCE(qcl.name, qacl.description1)) AS qc_checklist_number
                            FROM quality_assurance qa
                            JOIN quality_assurance_category_lines qacl ON qacl.qc_id = qa.id
                            LEFT JOIN qc_category_lines qcl ON qcl.id = qacl.description
                            WHERE COALESCE(qcl.name, qacl.description1) IS NOT NULL
                            GROUP BY qa.order_id
                        )
                        SELECT
                        rb.name as csc_name,
                        o_rb.name as current_position,                            -- 2  Current Position
                        ou.name as department,                                    -- 3  Department Name
                        fs.order_no as service_order_ref,                         -- 4  Service Order No.
                        fs.order_date as order_date,                              -- 5  Service Order Date
                        COALESCE(fs.reclaimed_so, '') as sub_service_order_no,    -- 6  Sub-Service Order no.
                        ws.name as warranty_status,                               -- 7  Warranty Status
                        (pt.name ->> 'en_US') as product,                           -- 8  Product
                        fs.imei_no AS serial_imei,
                        ns.new_serial_imei,
                        stl.repeated_time_in_last_30_days as repeated_times_in_30_days, -- 11 Repeated Times in last 30 days
                        fs.severity as severity,                                  -- 12 Severity
                        regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_reported_problem, -- 13 Customer reported Problem
                        stl.diagnosis_by_name as diagnosis_by,                    -- 14 Diagnosis by
                        stl.diagnosis_date_time as diagnosis_date_time,
                        da.engineer_reported_problem,
                        da.solution_type,
                        rs.repair_status as repair_status,                        -- 18 Repair Status
                        stl.repair_by_name as repair_by,                          -- 19 Repair By
                        stl.diagnosis_engineer_location_name as engineer_location,
                        ra.remarks_for_qc_team,
                        stl.send_to_ready_for_qc_date_time as send_to_ready_for_qc_date_time, -- 22 Ready for QC Date and time
                        split_part(stl.consumed_parts_name, ',', 1) as consumed_part_01,      -- 23 Consumed Parts-01
                        split_part(stl.consumed_parts_name, ',', 2) as consumed_part_02,      -- 24 Consumed Parts-02
                        split_part(stl.consumed_parts_name, ',', 3) as consumed_part_03,      -- 25 Consumed Parts-03
                        split_part(stl.consumed_parts_name, ',', 4) as consumed_part_04,      -- 26 Consumed Parts-04
                        split_part(stl.consumed_parts_name, ',', 5) as consumed_part_05,      -- 27 Consumed Parts-05
                        split_part(stl.consumed_parts_name, ',', 6) as consumed_part_06,      -- 28 Consumed Parts-06
                        split_part(stl.consumed_parts_name, ',', 7) as consumed_part_07,      -- 29 Consumed Parts-07
                        stl.sent_to_qc_date_time as sent_to_qc_date_time,         -- 30 Sent to QC Date and Time
                        stl.qc_received_by_name as qc_received_by,                -- 31 QC Received by [Employee]
                        stl.qc_received_date_time as qc_received_date_time,       -- 32 QC Received Date and Time
                        stl.qc_engineer_name as qc_engineer_name,                 -- 33 QC Engineer Name
                        stl.qc_passed_date_time as qc_passed_date_time,           -- 34 QC Pass Date and Time
                        stl.qa_return_date as qa_return_date,                     -- 35 QA Return Date
                        stl.qc_fail_reason as qc_fail_reason,                     -- 36 QC Fail Reasons
                        stl.qa_return_received_date_time as send_back_to_department_date_time, -- 37 Send back to Department Date and time
                        stl.qa_return_received_by_dept_date as qa_return_received_by_dept_date, -- 38 QA Return Received by Department Date and time
                        COALESCE(stl.qa_engineers_name, stl.send_to_ready_for_qc_by_name) as ready_to_deliver_by, -- 39 Ready to deliver by
                        COALESCE(stl.send_to_ready_for_qc_by_dept_name, ou.name) as ready_to_deliver_by_qc_team_or_dept, -- 40 Ready to deliver by QC Team or Department
                        stl.so_ready_to_delivery_date_time as ready_to_deliver_status_change_date_time, -- 41 Ready to deliver status change date and time
                        stl.qc_sent_to_csc_date_time as qc_sent_to_csc_date_time, -- 42 QC Sent to RMA/CSC Date and Time
                        stl.csc_received_from_qc_date_time as csc_received_from_qc_date_time, -- 43 RMA/CSC received from QC Date and Time
                        stl.qa_remarks as remarks_by_qc_team,                     -- 44 Remarks by/from QC Team
                        (rpc.name ->> 'en_US') as customer_type,                  -- 45 Customer Type
                        st.name as service_type,                                  -- 46 Service Type
                        rp_customer.name as customer,                             -- 47 Customer
                        fs.item_receive_status as customer_item,                  -- 48 Customer Item
                        irb.name as item_receive_branch,                         -- 49 Item Receive Branch
                        fs.product_receive_date as product_receive,               -- 51 Product Receive
                        fs.delivery_date as delivery_date,                        -- 52 Delivery Date
                        stl.assign_engineer_user_name as engineer_name,           -- 53 Engineer Name
                        stl.assign_to_engineer_date as eng_assign,                -- 54 Eng Assign
                        stl.transfer_to_dept_date_time as department_transfer,    -- 55 Department transfer
                        stl.qa_engineer_assign_date_time as qa_assign,            -- 56 QA Assign
                        CASE WHEN fs.qa_check THEN 'Yes' ELSE 'No' END as qa_check,
                        qca.qa_category_name,
                        qda.qa_description_check,
                        qda.qc_checklist_number,
                        CASE
                            WHEN stl.qc_passed_date_time IS NOT NULL
                                 AND COALESCE(stl.qc_received_date_time, stl.sent_to_qc_date_time) IS NOT NULL
                            THEN (stl.qc_passed_date_time::date - COALESCE(stl.qc_received_date_time, stl.sent_to_qc_date_time)::date)
                        END as qc_tat,                                            -- 59 QC TAT
                        CASE
                            WHEN fs.delivery_date IS NOT NULL AND fs.order_date IS NOT NULL
                            THEN (fs.delivery_date::date - fs.order_date::date)
                            WHEN stl.so_ready_to_delivery_date_time IS NOT NULL AND fs.order_date IS NOT NULL
                            THEN (stl.so_ready_to_delivery_date_time::date - fs.order_date::date)
                        END as service_order_tat
                        FROM service_transaction_log stl
                        INNER JOIN field_service fs ON fs.id = stl.service_order_id
                        INNER JOIN repair_status rs ON rs.id = fs.repair_status1
                        LEFT JOIN warranty_status ws ON ws.id = fs.warranty_status
                        LEFT JOIN product_product pp ON pp.id = fs.product_id
                        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
                        LEFT JOIN operating_unit ou ON ou.id = fs.departments
                        LEFT JOIN res_branch rb ON rb.id = fs.branch_name
                        LEFT JOIN res_branch o_rb ON o_rb.id = fs.origin_branch
                        LEFT JOIN res_branch irb ON irb.id = fs.item_receive_branch
                        LEFT JOIN res_partner rp_customer ON rp_customer.id = fs.customer_id
                        LEFT JOIN res_partner_category rpc ON rpc.id = fs.customer_group
                        LEFT JOIN service_type st ON st.id = fs.service_type
                        LEFT JOIN diag_agg da ON da.order_id = fs.id
                        LEFT JOIN new_serial_agg ns ON ns.so_id = fs.id
                        LEFT JOIN remarks_agg ra ON ra.order_id = fs.id
                        LEFT JOIN qa_category_agg qca ON qca.order_id = fs.id
                        LEFT JOIN qa_desc_agg qda ON qda.order_id = fs.id
                        WHERE {where_clause}
                        ORDER BY fs.order_date DESC, fs.order_no DESC
            """.format(where_clause=where_clause)

            self._cr.execute(query=query, params=params)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'QC Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp, {'in_memory': True, 'constant_memory': True})
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            quality_control = workbook.add_worksheet(report_name)
            quality_control.merge_range('E1:K1', 'QC Report', wbf['header'])

            col = 0
            row = 5
            # quality_control.set_column(col, col, 5)
            columns_qc_report = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Current Position', 15, 1, 0),
                ('Department Name', 20, 1, 0),
                ('Service Order No.', 20, 1, 0),
                ('Service Order Date', 20, 1, 0),
                ('Sub-Service Order no.', 20, 1, 0),
                ('Warranty Status', 20, 1, 0),
                ('Product', 20, 1, 0),
                ('Serial/IMEI', 20, 1, 0),
                ('New Serial/IMEI', 20, 1, 0),
                ('Repeated Times in last 30 days', 35, 1, 0),
                ('Severity', 15, 1, 0),
                ('Customer reported Problem', 30, 1, 0),
                ('Diagnosis by', 20, 1, 0),
                ('Diagnosis Date and time', 30, 1, 0),
                ('Engineer Reported Problem', 30, 1, 0),
                ('Solution Type', 20, 1, 0),
                ('Repair Status', 20, 1, 0),
                ('Repair By', 20, 1, 0),
                ('Engineer Location', 25, 1, 0),
                ('Remarks for QC Team', 30, 1, 0),
                ('Ready for QC Date and time', 30, 1, 0),
                ('Consumed Parts-01', 25, 1, 0),
                ('Consumed Parts-02', 25, 1, 0),
                ('Consumed Parts-03', 25, 1, 0),
                ('Consumed Parts-04', 25, 1, 0),
                ('Consumed Parts-05', 25, 1, 0),
                ('Consumed Parts-06', 25, 1, 0),
                ('Consumed Parts-07', 25, 1, 0),
                ('Sent to QC Date and Time', 30, 1, 0),
                ('QC Received by [Employee]', 30, 1, 0),
                ('QC Received Date and Time', 30, 1, 0),
                ('QC Engineer Name', 20, 1, 0),
                ('QC Pass Date and Time', 30, 1, 0),
                ('QA Return Date', 20, 1, 0),
                ('QC Fail Reasons', 25, 1, 0),
                ('Send back to Department Date and time', 40, 1, 0),
                ('QA Return Received by Department Date and time', 40, 1, 0),
                ('Ready to deliver by', 25, 1, 0),
                ('Ready to deliver by QC Team or Department', 40, 1, 0),
                ('Ready to deliver status change date and time', 40, 1, 0),
                ('QC Sent to RMA/CSC Date and Time', 40, 1, 0),
                ('RMA/CSC received from QC Date and Time', 40, 1, 0),
                ('Remarks by/from QC Team', 30, 1, 0),
                ('Customer Type', 20, 1, 0),
                ('Service Type', 20, 1, 0),
                ('Customer', 20, 1, 0),
                ('Customer Item', 20, 1, 0),
                ('Item Receive Branch', 25, 1, 0),
                ('Product Receive', 25, 1, 0),
                ('Delivery Date', 25, 1, 0),
                ('Engineer Name', 25, 1, 0),
                ('Eng Assign', 25, 1, 0),
                ('Department transfer', 30, 1, 0),
                ('QA Assign', 25, 1, 0),
                ('QA Check', 15, 1, 0),
                ('QA Category Name', 25, 1, 0),
                ('QA description check', 30, 1, 0),
                ('Qc Checklist Number', 20, 1, 0),
                ('QC TAT', 15, 1, 0),
                ('Service Order TAT', 20, 1, 0)

            ]

            column_map_dict = dict()
            for column in columns_qc_report:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                quality_control.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                quality_control.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 0
            a = 1
            for values in result:
                row += 1
                row_data = [a]
                for cell_value in values:
                    if isinstance(cell_value, datetime):
                        cell_value = cell_value.strftime('%Y-%m-%d %H:%M:%S')
                    elif isinstance(cell_value, date):
                        cell_value = cell_value.strftime('%Y-%m-%d')
                    elif isinstance(cell_value, dict):
                        cell_value = cell_value.get('en_US') or next(iter(cell_value.values()), '')
                    row_data.append(cell_value)
                quality_control.write_row(row, col, row_data)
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
