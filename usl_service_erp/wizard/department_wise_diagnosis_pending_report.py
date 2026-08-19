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



class DepartmentWiseDiagnosisPendingReportWizard(models.TransientModel):
    _name = "department.wise.diagnosis.pending"
    _description = "Department Wise Diagnosis Pending Report Wizard"

    start_date = fields.Date(string="Start Date")
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today())
    department_id = fields.Many2many('operating.unit', string='Department', required=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,readonly=True)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)


    def print_excel_report(self):
        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            department_id = rec.department_id.ids
            company_id = rec.company_id.id
            date_condition = "1=1"
            if start_date:
                date_condition = "fs.order_date between '{}' and '{}' ".format(start_date, end_date)


            query ="""select rb.name as css_name,
                o_rb.name as current_position,
                ou.name as department_name,
                fs.order_no as service_order_no,
                fs.order_date  as service_order_date,
                ws.name as warranty_status,
                pt.name as product,
                fs.imei_no as serial_imei,
                '' as new_serial,
                stl.repeated_time_in_last_30_days,
                regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_reported_problem,
                stl.assign_engineer_user_name as assign_engineer_user_name,
                eo.engineer_observation as 	engineer_reported_problem,
                -- rpre.name as repair_by,
                -- d_branch.name as repair_engineer_location,
                -- solt.name as solution_type,
                rs.repair_status as repair_status,
                stl.customer_consent_date_time,
                -- stl.service_charge,
                -- stl.total_parts_bill,
                rpc.name as customer_category,
                sert.name as service_type,
                stl.transfer_to_dept_date_time,
                stl.transfer_received_by_dept_date_time,
                stl.ho_transfer_received_by_name,
                stl.transfer_from_dept_id_name,
                stl.transfer_from_dept_by_name,
                stl.transfer_from_dept_date_time,
                stl.transfer_to_dept_id_name,
                stl.transfer_received_from_dept_by_user_name,
                res_cstm.name as customer_name,
                fs.phone as customer_contact,
                fs.severity,
                regexp_replace(fs.remark, '<[^>]*>', '', 'g') as customer_remarks
 
                    from service_transaction_log stl
                    left join field_service as fs on fs.id = stl.service_order_id
                    left join warranty_status as ws on ws.id = fs.warranty_status
                    left join product_product as pp on pp.id = fs.product_id
                    left join product_template as pt on pt.id = pp.product_tmpl_id
                    left join operating_unit as ou on ou.id = fs.departments
                    left join res_branch as rb on rb.id = fs.branch_name
                    left join res_branch as o_rb on o_rb.id = fs.origin_branch
					left join res_branch rbc on rbc.id = fs.so_created_branch
                    left join repair_status as rs on rs.id = fs.repair_status1
                    -- left join diagnosis_repair as ds on ds.id = stl.diagnosis_id
                    -- left join diagnosis_line_log_rels dllr on dllr.service_transaction_log_id = stl.id 
					left join diagnosis_repair as ds on ds.order_id = fs.id
					left join repair_status as rs_ds on rs_ds.id = ds.repair_status_id
                    left join diagnosis_repair_lines as dsl on dsl.diagnosis_repair = stl.diagnosis_id
                    left join add_part as ap on ap.symptom_id = dsl.symptoms and ap.diagnosis_id = dsl.diagnosis_repair
                    left join product_product pp_part on ap.part_id = pp_part.id
                    left join product_template as pt_part on pt_part.id = pp_part.product_tmpl_id
                    
                    left join possible_solution_lines as psl on psl.id = dsl.possible_solution
 
                    
                    --part claim
                    left join parts_claim_order_line as pcol on pcol.origin = fs.order_no
                    left join parts_claim_order as pco on pco.id = pcol.parts_claim_order_id
                    -- left join approval_log as ap_for_parts on ap_for_parts.origin = pco.name
                    left join engineer_observation as eo on eo.id = dsl.engineer_observation
					left join service_type sert on sert.id = fs.service_type
					left join res_partner_category rpc on rpc.id = fs.customer_group
					left join res_partner res_cstm on res_cstm.id= fs.customer_id
					
                    where 
                    rs.is_closed=false 
                    and dsl.diagnosis_status = 'progress' and rs_ds.repair_status = 'Assigned' and fs.departments in {} and {}
                group by
                rb.name,
                o_rb.name,
                ou.name,
                fs.order_no,
                fs.order_date ,
                ws.name,
                pt.name,
                fs.imei_no,
                stl.repeated_time_in_last_30_days,
                fs.remark,
                stl.assign_engineer_user_name,
                eo.engineer_observation,
                rs.repair_status,
                stl.customer_consent_date_time,
                rpc.name,
                sert.name,
                stl.transfer_to_dept_date_time,
                stl.transfer_received_by_dept_date_time,
                stl.ho_transfer_received_by_name,
                stl.transfer_from_dept_id_name,
                stl.transfer_from_dept_by_name,
                stl.transfer_from_dept_date_time,
                stl.transfer_to_dept_id_name,
                stl.transfer_received_from_dept_by_user_name,
                res_cstm.name,
                fs.phone,
                fs.severity
                """.format(str(tuple(self.department_id.ids)).replace(',)', ')'), date_condition)

            self._cr.execute(query=query)
            result = self._cr.fetchall()

            if not result:
                raise UserError("No data found for the given date range.")

            report_name = 'Department Wise  Diagnosis Pending Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            diagnosis_pending = workbook.add_worksheet(report_name)
            diagnosis_pending.merge_range('E1:K1', 'Department Wise  Diagnosis Pending Report',
                                            wbf['header'])

            col = 0
            row = 3

            columns_dept_wise_diagnosis_pending = [
                ('SL', 5, 1, 0),
                ('CSC Name', 15, 1, 0),
                ('Current Position', 20, 1, 0),
                ('Department Name', 20, 1, 0),
                ('Service Order No.', 20, 1, 0),
                ('Service Order Date', 20, 1, 0),
                ('Warranty Status', 20, 1, 0),
                ('Product', 20, 1, 0),
                ('Serial/IMEI', 20, 1, 0),
                ('New Serial/IMEI', 20, 1, 0),
                ('Repeated Times in last 30 days', 30, 1, 0),
                ('Customer Reported Problem', 30, 1, 0),
                ('Assigned Engineer', 20, 1, 0),
                ('Engineer Reported Problem', 30, 1, 0),
                ('Repair Status', 20, 1, 0),
                ('Customer Approval Date', 30, 1, 0),
                # ('Service Charge', 20, 1, 0),
                # ('Total Parts Bill Amount', 20, 1, 0),
                ('Customer Type', 20, 1, 0),
                ('Service Type', 20, 1, 0),
                ('Transfer to Department Date and Time', 30, 1, 0),
                ('Transfer Received By Department Date and Time', 30, 1, 0),
                ('Transfer Received By Department - Employee Name', 35, 1, 0),
                ('Transfer From Department Name', 30, 1, 0),
                ('Transfer From Department By', 30, 1, 0),
                ('Transfer From Department Date and Time', 35, 1, 0),
                ('Transfer To Department Name', 30, 1, 0),
                ('Transfer Received From Department By', 30, 1, 0),
                # ('Transfer Received From Department Date and Time', 35, 1, 0),
                ('Customer Name', 20, 1, 0),
                ('Customer Contact', 20, 1, 0),
                ('Severity', 20, 1, 0),
                ('Customer Remarks', 30, 1, 0),
                # ('Engineer Remarks', 30, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_dept_wise_diagnosis_pending:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                diagnosis_pending.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                diagnosis_pending.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            row += 1
            # Assuming `result` contains the query result
            current_department = None
            start_row = row
            col_department = 2  # Column index for department_name (adjust if needed)
            count = 0
            for record in result:
                count += 1

                # Handle group changes or single record
                dept = record[col_department]
                if record[col_department] != current_department:
                    # If there's a previous group, merge cells for that department
                    if current_department is not None:
                        diagnosis_pending.merge_range(
                            start_row, col_department + 2, row - 1, col_department + 2, current_department or '', wbf['content']
                        )

                    current_department = record[col_department]
                    start_row = row  # Update the start row for the new group

                diagnosis_pending.write(row, 0, count, wbf['content'])

                # Write all columns dynamically
                for col, value in enumerate(record):
                    # Handle dictionaries (e.g., {'en_US': 'Some Text'})
                    if isinstance(value, dict):
                        value = value.get('en_US', 'N/A')

                    # Handle datetime/date values
                    if isinstance(value, datetime):
                        value = value.strftime("%Y-%m-%d %H:%M:%S")

                    # Write to Excel
                    diagnosis_pending.write(row, col + 1, value or "N/A", wbf['content'])

                row += 1

            # Handle the last group
            if current_department is not None:
                diagnosis_pending.merge_range(
                    start_row, col_department + 1, row - 1, col_department + 1, current_department or '', wbf['content']
                )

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



