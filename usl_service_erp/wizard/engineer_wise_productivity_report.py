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


class EngineerWiseProductivityReport(models.TransientModel):
    _name = 'engineer.wise.productivity.report'
    _description = 'Engineer Wise Productivity Report'

    start_date = fields.Date(string="Start Date", required=True)
    end_date = fields.Date(string="End Date", required=True, default=lambda self: fields.Date.today())
    department_id = fields.Many2many('operating.unit', string='Department')
    branch_id = fields.Many2one('res.branch', string="CSS Name")
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
        readonly=True,
    )
    engineer_id = fields.Many2many(
        'res.users',
        string="Engineer",
        domain="[('id','in',default_engineer_ids)]",
    )
    default_engineer_ids = fields.Many2many('res.users', compute="compute_default_engineers")

    @api.depends('start_date', 'end_date', 'branch_id')
    def compute_default_engineers(self):
        """Pre-fill engineers with all service engineers, optionally filtered by branch."""
        service_group = self.env.ref('usl_service_erp.group_service_engineer', raise_if_not_found=False)
        for rec in self:
            domain = []
            if service_group:
                domain.append(('groups_id', 'in', service_group.id))
            users = self.env['res.users'].search(domain)
            if rec.branch_id:
                # Filter engineers by selected branch if relation exists
                users = users.filtered(
                    lambda u: getattr(u, 'branch_id', False) == rec.branch_id
                    or rec.branch_id in getattr(u, 'branch_ids', [])
                )
            rec.default_engineer_ids = users.ids

    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        def sql_in_clause(ids, field):
            if not ids:
                return "1=0"  # Always false
            if len(ids) == 1:
                return f"{field} = {ids[0]}"
            return f"{field} in {tuple(ids)}"

        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            department_id = rec.department_id.ids
            company_id = rec.company_id.id

            branch_id = "1=1"
            if rec.branch_id:
                branch_id = "fs.branch_name = {}".format(rec.branch_id.id)
            dept_condition = "1=1"
            if department_id:
                dept_condition = "fs.departments in {}".format(str(tuple(department_id)).replace(',)', ')'))
            date_condition = "1=1"
            if start_date and end_date:
                date_condition = "DATE(fs.order_date) between '{}' and '{}' ".format(start_date, end_date)

            if rec.engineer_id:
                eng_condition = "ru.id in {}".format(str(tuple(rec.engineer_id.ids)).replace(',)', ')'))
            else:
                eng_condition = "ru.id in {}".format(str(tuple(rec.default_engineer_ids.ids)).replace(',)', ')'))

            # Total Assigned in the selected time frame
            categories = ['Laptop', 'Desktop', 'Motherboard', 'Printer', 'Speaker',
                          'HDD', 'Router', 'Memory Module', 'Monitor', 'Networking Items',
                          'IP Cam', 'UPS', 'Onsite']
            categ_ids = self.env['product.category'].search([('name', 'in', categories)])
            categ_condition = sql_in_clause(categ_ids.ids, "pc.id")
            query = """select fs.departments,count(fs.id),ru.id ,pc.name
                from res_users ru
                left join res_partner rp on rp.id = ru.partner_id
                left join assign_engineer_lines asl on asl.engineer_name= ru.id
                left join assign_engineer_details aed on aed.id = asl.engineer_id
                left join field_service fs on fs.id =  aed.order_id
                left join product_product pp on fs.product_id = pp.id
                left join product_template pt on pt.id = pp.product_tmpl_id
                left join product_category pc on pc.id = pt.categ_id
                left join repair_status rs on rs.id = fs.repair_status1
                where fs.id is not null and fs.state = 'confirm' 
                and rs.repair_status = 'Assigned'
                and {date_condition} and {dept_condition} and {branch_id} and {eng_condition} and {categ_condition}

                group by fs.departments,pc.id,ru.id,rp.name ,pc.name""".format(
    date_condition=date_condition,
    dept_condition=dept_condition,
    branch_id=branch_id,
    eng_condition=eng_condition,
    categ_condition=categ_condition,
)

            self._cr.execute(query=query)
            result1 = self._cr.fetchall()


            if self.department_id:
                departments = self.department_id
            else:
                departments = self.env['operating.unit'].search([('company_id','=',self.env.company.id)])
            if rec.engineer_id:
                engineer_ids = rec.engineer_id
            else:
                engineer_ids = rec.default_engineer_ids

            user_dict = defaultdict(lambda: defaultdict(lambda: {category: 0 for category in categories}))

            for dept in departments:
                for user in engineer_ids:
                    # user_dict[dept.id][user]
                    for category in categories:
                        user_dict[dept.id][user.id][category] = 0

            # ✅ Fill dictionary with actual query results
            for department, count, user, category in result1:
                user_dict[department][user][category] = count

            # Convert defaultdict to normal dictionary
            assign_selected_timeframe = {dept: {user: dict(categories) for user, categories in engineers.items()} for dept, engineers in user_dict.items()}

            dept_wise_engineer_dict = defaultdict(lambda: defaultdict(lambda: {category: {'workload': 0, 'hour_utilization': 0} for category in categories}))
            for dept in departments:
                dept_and_category_wise_workload = {}
                # Fetch workload per category for the department
                for categ in categ_ids:
                    category_wise_workload_record = self.env['engineer.work.load'].search([
                        ('product_category_id', '=', categ.id),
                        ('department', '=', dept.id)
                    ])

                    # Ensure all categories are present
                    dept_and_category_wise_workload[categ.name] = category_wise_workload_record.work_load if category_wise_workload_record else 0

                # Assign engineers and their workload per category under each department
                for engineer in engineer_ids:
                    for category in categ_ids:
                        workload = dept_and_category_wise_workload.get(category.name,0)
                        dept_wise_engineer_dict[dept.id][engineer.id][category.name] = {
                            'workload':workload,
                            'hour_utilization':workload / 8,
                        }
                        # dept_wise_engineer_dict[dept.id][engineer.id][category.name] = workload
                        # dept_wise_engineer_dict[dept.id][engineer.id]['hour_utilization'] = workload / 8
            dept_wise_engineer_dict = {dept: dict(engineers) for dept, engineers in dept_wise_engineer_dict.items()}

            # Daily Repair Capacity AND Per hour utilization  END

            # Repaired in the selected time frame
            query = """select departments,eng_id,categ_name,sum(dr_cmplt) as dr_cmplt,sum(qc_cmplt) as qc_cmplt from (
					select fs.departments,ru.id as eng_id,pc.name as categ_name,count(fs.id) as dr_cmplt, 0 as qc_cmplt
                        from res_users ru
                        left join diagnosis_repair_lines drl on drl.engineer = ru.id
                        left join diagnosis_repair dr on dr.id = drl.diagnosis_repair
                        left join field_service fs on fs.id = dr.order_id
                        left join product_product pp on fs.product_id = pp.id
                        left join product_template pt on pt.id = pp.product_tmpl_id
                        left join product_category pc on pc.id = pt.categ_id
                        where fs.id is not null and fs.state = 'confirm' 
                        and drl.diagnosis_status ='complete' 
                         and {date_condition} and {dept_condition} and {branch_id} and {eng_condition} and {categ_condition}
                            group by fs.departments,pc.id,ru.id,pc.name
							
					union all 
					
					select fs.departments,ru.id,pc.name as categ_name,0 as dr_cmplt,count(fs.id) as qc_cmplt
						from res_users ru
						left join diagnosis_repair_lines drl on drl.engineer = ru.id
						left join diagnosis_repair dr on dr.id = drl.diagnosis_repair
						left join field_service fs on fs.id = dr.order_id
						left join product_product pp on fs.product_id = pp.id
						left join product_template pt on pt.id = pp.product_tmpl_id
						left join product_category pc on pc.id = pt.categ_id
						left join repair_status rs on rs.id = fs.repair_status1
						where fs.id is not null and fs.state = 'confirm' 
						and drl.diagnosis_status ='complete' and rs.repair_status = 'Ready To Deliver'
						and {date_condition} and {dept_condition} and {branch_id} and {eng_condition} and {categ_condition}
					 group by fs.departments,pc.id,ru.id,pc.name
							
						) as rt
						group by departments,eng_id,categ_name
                            """.format(
    date_condition=date_condition,
    dept_condition=dept_condition,
    branch_id=branch_id,
    eng_condition=eng_condition,
    categ_condition=categ_condition,
)
            # date_condition, dept_condition, branch_id, eng_condition, str(tuple(categ_ids.ids)).replace(',)', ')')
            self._cr.execute(query=query)
            result = self._cr.fetchall()

            # user_dict = defaultdict(lambda: {category: 0 for category in categories})
            # Initialize dictionary with all departments, engineers, and categories
            repair_user_dict = defaultdict(lambda: defaultdict(lambda: {category: {'dr_cmplt': 0, 'qc_cmplt': 0} for category in categories}))



            # Ensure all departments, engineers, and categories exist in the dictionary
            for department in departments:  # List of all departments
                for user in engineer_ids:  # List of all engineers
                    for category in categories:
                        # Set default values if not already present
                        repair_user_dict[department.id][user.id][category] = {'dr_cmplt': 0, 'qc_cmplt': 0}

            # Populate with actual data from result
            for department, user, category, dr_cmplt, qc_cmplt in result:
                repair_user_dict[department][user][category] = {
                    'dr_cmplt': dr_cmplt,
                    'qc_cmplt': qc_cmplt,
                }

            # Convert to normal dict
            repair_user_dict = {dept: {user: dict(categories) for user, categories in engineers.items()} for dept, engineers in repair_user_dict.items()}

            report_name = 'Serial Wise Repeated Repair Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            engineer_wise_productivity = workbook.add_worksheet(report_name)
            engineer_wise_productivity.merge_range('E1:K1', 'Engineer Wise Productivity Report ', wbf['header'])

            col = 0
            row = 3

            columns_so_invoice_report = [
                ('SL', 5, 1, 0),
                ('Engineer ID', 15, 1, 0),
                ('Repair Engineer Name', 25, 1, 0),
                ('Engineer Location', 20, 1, 0),
                ('Department', 25, 1, 0),
                ('Attendance ', 25, 1, 0),
                ('Working Hours', 15, 1, 0),

            ]

            column_map_dict = dict()
            for column in columns_so_invoice_report:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                engineer_wise_productivity.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                engineer_wise_productivity.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            product_categ= [
                ('Laptop', 15, 1, 0),
                ('Desktop', 15, 1, 0),
                ('Motherboard', 15, 1, 0),
                ('Printer', 15, 1, 0),
                ('Speaker', 15, 1, 0),
                ('HDD', 15, 1, 0),
                ('Router', 15, 1, 0),
                ('Memory Module', 15, 1, 0),
                ('Monitor', 15, 1, 0),
                ('Networking Items', 15, 1, 0),
                ('IP Cam', 15, 1, 0),
                ('UPS', 15, 1, 0),
                ('Onsite', 15, 1, 0),
            ]

            engineer_wise_productivity.merge_range('H3:T3', 'Total Assigned in the selected time frame', wbf['header2'])
            engineer_wise_productivity.merge_range('U3:AG3', 'Daily Repair Capacity', wbf['header3'])
            engineer_wise_productivity.merge_range('AH3:AT3', 'Per hour utilization', wbf['header4'])
            engineer_wise_productivity.merge_range('AU3:BG3', 'Repaired in the selected time frame', wbf['header5'])
            engineer_wise_productivity.merge_range('BH3:BT3', 'Repaired in the selected time frame( QC Passed)', wbf['header7'])
            engineer_wise_productivity.merge_range('BU3:CG3', 'Utilized Hour', wbf['header6'])

            for i in range(6):
                col -= 1
                column_map_dict = dict()
                for column in product_categ:
                    column_name = column[0]
                    column_width = column[1]
                    row_add = column[2]
                    column_add = column[3]
                    engineer_wise_productivity.set_column(col, col + column_add, column_width)
                    column_map_dict[column_name] = col
                    engineer_wise_productivity.write(row, col, column_name, wbf['header_orange'])
                    col += (1 + column_add)
                col += 1
            col -= 1

            # Set column width before writing
            engineer_wise_productivity.set_column(col, col, 20)
            engineer_wise_productivity.set_column(col + 1, col + 1, 30)

            # Merge and write data
            engineer_wise_productivity.merge_range(row, col, row - 1, col, 'Total Utilized Hour', wbf['header4'])
            engineer_wise_productivity.merge_range(row, col + 1, row - 1, col + 1, 'Average Productivity Utilization in %',
                                        wbf['header4'])

            row += 1
            temp_row = row
            col = 0
            count = 0
            temp_col = 0
            eng_wise_working_hour = {}
            for department,engineers in assign_selected_timeframe.items():
                col = 0
                department_record = self.env['operating.unit'].search([('id','=',department)])
                engineer_wise_productivity.merge_range('B%s:CI%s' % (row+1, row+1), department_record.name, wbf['header4'])
                row+= 1
                # engineer_wise_productivity.merge_range(row, col + 1, row - 1, col + 1, department_record.name,wbf['header4'])
                for eng, categories_data in engineers.items():
                    count += 1
                    user_rec = self.env['res.users'].search([('id','=',eng)])
                    employee_attendance_rec = self.env['hr.attendance'].search([
                        ('employee_id', '=', user_rec.employee_id.id),
                        ('check_in', '>=', start_date.strftime(DATETIME_FORMAT)),
                        ('check_in', '<=', (end_date + timedelta(days=1)).strftime(DATETIME_FORMAT)),
                    ])  # ,('delay_status','in',['P','L','LE','E'])
                    employee_attendance_count = len(employee_attendance_rec)

                    engineer_wise_productivity.write(row, col, count, wbf['content'])
                    # Engineer ID column: show employee code if available
                    engineer_code = getattr(user_rec.employee_id, 'employee_code', False) or ''
                    engineer_wise_productivity.write(row, col + 1, engineer_code, wbf['content'])
                    engineer_wise_productivity.write(row, col+2, user_rec.partner_id.name, wbf['content'])
                    engineer_wise_productivity.write(row, col+3, user_rec.branch_id.name, wbf['content'])
                    engineer_wise_productivity.write(row, col+4, department_record.name, wbf['content'])
                    engineer_wise_productivity.write(row, col+5, employee_attendance_count, wbf['content'])
                    working_hours = 0
                    if employee_attendance_rec and employee_attendance_rec.resource_calendar_ids:
                        working_hours = employee_attendance_count * employee_attendance_rec.resource_calendar_ids.hour_per_day
                        eng_wise_working_hour[eng] = working_hours
                    engineer_wise_productivity.write(row, col+6, working_hours, wbf['content'])
                    temp1 = col
                    for categ in categories:
                        engineer_wise_productivity.write(row, col + 7, categories_data[categ], wbf['content'])
                        col += 1
                    temp_col = col + 6
                    col = 0
                    row += 1
                col = 0
                row+= 1


            row = temp_row
            # row += 1
            col = temp_col
            temp_col2 = 0
            for department, engineers in dept_wise_engineer_dict.items():
                col = temp_col
                row += 1
                for eng, categories_data in engineers.items():
                    for categ in categories:
                        engineer_wise_productivity.write(row, col + 1, categories_data[categ]['workload'], wbf['content'])
                        engineer_wise_productivity.write(row, col + 1 + 13, categories_data[categ]['hour_utilization'], wbf['content'])
                        col += 1
                    temp_col2 = col + 13
                    col = temp_col
                    row += 1
                # col = 0
                row += 1

            row = temp_row
            col = temp_col2

            for department, engineers in repair_user_dict.items():
                col = temp_col2
                row += 1
                for eng, categories_data in engineers.items():
                    total_utilization_hour = 0
                    for categ in categories:
                        engineer_wise_productivity.write(row, col + 1, categories_data[categ]['dr_cmplt'], wbf['content'])
                        engineer_wise_productivity.write(row, col + 1 + 13, categories_data[categ]['qc_cmplt'], wbf['content'])
                        hour_utilization = dept_wise_engineer_dict.get(department, {}).get(eng, {}).get(categ, {}).get('hour_utilization', 0)
                        if hour_utilization !=0:
                            division_result = categories_data[categ]['dr_cmplt'] / hour_utilization
                            total_utilization_hour += division_result
                            engineer_wise_productivity.write(row, col + 1 + 26, division_result , wbf['content'])
                        else:
                            engineer_wise_productivity.write(row, col + 1 + 26, 0, wbf['content'])
                        col += 1
                    engineer_wise_productivity.write(row, col + 1 + 26,total_utilization_hour, wbf['content'])
                    if eng_wise_working_hour and eng_wise_working_hour[eng]:
                        engineer_wise_productivity.write(row, col + 1 + 27, (total_utilization_hour/eng_wise_working_hour[eng]) * 100, wbf['content'])
                    else:
                        engineer_wise_productivity.write(row, col + 1 + 27, 0 * 100, wbf['content'])
                    col = temp_col2
                    row += 1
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
            'orange': '#F0B420',
            'red': '#FF0000',
            'yellow': '#F6FA03',
        }

        wbf = {}
        wbf['header'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#B0BFB5', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()

        wbf['header2'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#25E4EA', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header2'].set_border()

        wbf['header3'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#F0B420', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header3'].set_border()
        wbf['header4'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#CAF020', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header4'].set_border()
        wbf['header5'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#4BC7D6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header5'].set_border()
        wbf['header6'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#AE4BD6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header6'].set_border()
        wbf['header7'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#DAF7A6', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header7'].set_border()

        wbf['merge_content'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': '#FFFFFF', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header'].set_border()
        wbf['header2'].set_border()

        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#D7D1DA', 'font_color': '#000000',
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

