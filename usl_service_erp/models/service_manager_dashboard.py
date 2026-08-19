# -*- coding: utf-8 -*-
import datetime
import calendar
from collections import defaultdict
from datetime import timedelta, datetime, date
from dateutil.relativedelta import relativedelta
import pandas as pd
from pytz import utc
from odoo import models, fields, api, _
from odoo.http import request
from odoo.tools import float_utils
from odoo.exceptions import ValidationError

ROUNDING_FACTOR = 16


class ServiceManagerDashboard(models.Model):
    _name = 'service.manager.dashboard'


    @api.model
    def engineer_so_data(self):
        uid = request.session.uid
        user = self.env["res.users"].browse(uid)
        operating_ids= user.operating_unit_ids.ids
        operating_id= user.default_operating_unit_id.id
        if operating_id:
            department_id=str(tuple(operating_ids)).replace(',)', ')')
        else:
            department_id = str(tuple(operating_id)).replace(',)', ')')

        count_not_assigned_so = """select COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE fs.company_id = {} AND rs.id IN (44,25,22) and ou.id in {}""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_not_assigned_so)
        total_not_assigned_so = self._cr.fetchall()

        count_assigned_so=""" SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE fs.company_id = {} AND rs.id IN (23) and ou.id in {}""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_assigned_so)
        total_assigned_so = self._cr.fetchall()

        count_in_progress_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE dr.company_id = {} AND rs.id IN (24) and ou.id in {}""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_in_progress_so)
        total_count_in_progress_so = self._cr.fetchall()

        count_repair_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			LEFT JOIN diagnosis_repair_lines as drl on drl.diagnosis_repair = dr.id
			WHERE dr.company_id = {} AND rs.id IN (27) and ou.id in {} AND drl.diagnosis_status ='complete'""".format(
             self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_repair_so)
        total_count_repair_so = self._cr.fetchall()

        count_qa_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE dr.company_id = {} AND rs.id IN (33) and ou.id in {}""".format(
            self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_qa_so)
        total_count_qa_so = self._cr.fetchall()

        count_re_qa_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE fs.company_id = {} AND rs.id IN (30) and ou.id in {}""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_re_qa_so)
        total_count_re_qa_so = self._cr.fetchall()

        count_re_delivery_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE fs.company_id = {} AND rs.id IN (31) and ou.id in {}""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_re_delivery_so)
        total_count_re_delivery_so = self._cr.fetchall()

        count_complete_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			WHERE fs.company_id = {} AND rs.id IN (26) and ou.id in {}""".format(
            self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_complete_so)
        total_count_complete_so = self._cr.fetchall()

        count_allocated_so = """select fs.order_no as order_no,fs.order_date as order_date,rb.name as origin_branch, rbs.name as branch_name,fs.imei_no as imei_no,
               rs.repair_status as repair_status,rp.name as customer_name,ou.name as department,fs.p_delivery_date as p_delivery_date, rps.name as engineer_name,dr.assign_engineer_id as assign_engineer_id,
               item_receive_branch as item_receive_branch,branch_name as branch_name, repair_status1 as repair_status1,customer_id as customer_id,departments as departments, dr.userid as userid, fs.priority as priority
               from field_service as fs 
               left join res_branch as rb on rb.id = fs.item_receive_branch
               left join res_branch as rbs on rbs.id = fs.branch_name
               left join repair_status as rs on rs.id = fs.repair_status1
               left join res_partner as rp on rp.id = fs.customer_id
               left join operating_unit as ou on ou.id = fs.departments
               left join assign_engineer_details as aed on aed.order_id = fs.id
               left join assign_engineer_lines as ael on ael.engineer_id = aed.id
               left join res_users as ru on ru.id = ael.engineer_name
	           left join res_partner as rps on rps.id = ru.partner_id
	           left join diagnosis_repair as dr on dr.assign_engineer_id = aed.id where fs.company_id = {} and ou.id in {} and ael.engineer_name IS NOT NULL
	           AND rs.id IN (24,32) order by priority,order_date""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_allocated_so)
        total_allocated_so = self._cr.fetchall()

        # count_engineer_workload = """select fs.order_no as order_no,fs.order_date as order_date,rb.name as origin_branch, rbs.name as branch_name,fs.imei_no as imei_no,
        #        rs.repair_status as repair_status,rp.name as customer_name,ou.name as department,fs.p_delivery_date as p_delivery_date,dr.assign_engineer_id as assign_engineer_id,
        #        item_receive_branch as item_receive_branch,branch_name as branch_name, repair_status1 as repair_status1,customer_id as customer_id,departments as departments,ael.engineer_name as engineer_name,rps.name AS engineer_name, dr.userid as userid
        #        from field_service as fs
        #        left join res_branch as rb on rb.id = fs.item_receive_branch
        #        left join res_branch as rbs on rbs.id = fs.branch_name
        #        left join repair_status as rs on rs.id = fs.repair_status1
        #        left join res_partner as rp on rp.id = fs.customer_id
        #        left join operating_unit as ou on ou.id = fs.departments
        #        left join assign_engineer_details as aed on aed.order_id = fs.id
        #        left join assign_engineer_lines as ael on ael.engineer_id = aed.id
		# 	   left join res_users AS ru ON ru.id = ael.engineer_name
	    #        left join res_partner as rps on rps.id = ru.partner_id
	    #        left join diagnosis_repair as dr on dr.assign_engineer_id = aed.id where fs.company_id = {} and ou.id in {} and ael.engineer_name is not null
		# 	   group by fs.order_no ,fs.order_date,rb.name , rbs.name ,fs.imei_no,
        #        rs.repair_status ,rp.name,ou.name,fs.p_delivery_date,dr.assign_engineer_id,
        #        item_receive_branch ,branch_name , repair_status1 ,customer_id ,departments, ael.engineer_name ,dr.userid,rps.name""".format(
        #          self.env.user.company_id.id,department_id)
        count_engineer_workload = """SELECT rps.name AS engineer_name,ou.name AS department,COUNT(ou.id) AS department_wise_count
            FROM field_service AS fs
            LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
            LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
            LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
            LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
            LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
            LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
            LEFT JOIN res_users AS ru ON ru.id = ael.engineer_name
            LEFT JOIN res_partner AS rps ON rps.id = ru.partner_id
            LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
            WHERE dr.company_id = {}  AND ou.id IN {}  AND ael.engineer_name IS NOT NULL  AND rs.id in (23,32,24)
            GROUP BY  ou.name, rps.name
            ORDER BY department, rps.name""".format(self.env.user.company_id.id,department_id)
        self._cr.execute(query=count_engineer_workload)
        total_engineer_workload = self._cr.fetchall()
        # engineer_name = list(set([row[0] for row in total_engineer_workload]))
        # engineer_department = list(set([row[1] for row in total_engineer_workload]))
        # engineer_workload = list(set([row[2] for row in total_engineer_workload]))
        # engineer_data = {}
        #
        # # Loop through the results and organize them by engineer and department
        # for row in total_engineer_workload:
        #     engineer_name = row[0]
        #     department = row[1]
        #     department_wise_count = row[2]
        #
        #     # If the engineer is not already in the dictionary, add them
        #     if engineer_name not in engineer_data:
        #         engineer_data[engineer_name] = {}
        #
        #         # Store the department count for this engineer
        #     engineer_data[engineer_name][department] = department_wise_count
        #
        #     # List of all departments (to ensure every engineer has all departments listed)
        # all_departments = list(set([row[1] for row in total_engineer_workload]))
        #
        #     # Prepare the structured data for return
        # output_data = []
        # department_counts = []
        #
        # # Collect engineer data in a structured format
        # for engineer_name, departments in engineer_data.items():
        #     for department in all_departments:
        #         count = departments.get(department, 0)
        #         department_counts.append({
        #                     'department': department,
        #                     'count': count
        #                 })
        #         output_data.append({
        #                 'engineer_name': engineer_name,
        #                 'department': department,
        #                 'count': count
        #             })
        # engineer_data = {}
        # all_departments = list(set(item['department'] for item in output_data))
        #
        # # Reorganize the data
        # for item in output_data:
        #     engineer_name = item['engineer_name']
        #     department = item['department']
        #     count = item['count']
        #
        #     if engineer_name not in engineer_data:
        #         engineer_data[engineer_name] = {dept: 0 for dept in all_departments}
        #
        #     engineer_data[engineer_name][department] = count
        #
        # # Final data to pass to the template
        # final_output = [
        #     {'engineer_name': name, 'departments': data}
        #     for name, data in engineer_data.items()
        # ]
        # Initialize dictionaries for organizing data
        engineer_data = {}
        all_departments = list(set([row[1] for row in total_engineer_workload]))

        # Loop through the results to populate engineer data
        for row in total_engineer_workload:
            engineer_name = row[0]
            department = row[1]
            department_wise_count = row[2]

            # If the engineer is not already in the dictionary, add them
            if engineer_name not in engineer_data:
                engineer_data[engineer_name] = {dept: 0 for dept in all_departments}

            # Update the count for the department
            engineer_data[engineer_name][department] = department_wise_count

        # Prepare the structured data for the template
        final_output = [
            {'engineer_name': name, 'departments': data}
            for name, data in engineer_data.items()
        ]

        # Flatten the final output for use in multiple formats (if needed)
        output_data = []
        for name, departments in engineer_data.items():
            for department, count in departments.items():
                output_data.append({
                    'engineer_name': name,
                    'department': department,
                    'count': count
                })

        # Prepare department counts for summary (if required)
        department_counts = [
            {'department': department, 'count': sum(data[department] for data in engineer_data.values())}
            for department in all_departments
        ]

        # print('department_counts-----------------------', department_counts)
        # print('output_data-----------------------',output_data)
        # print('all_departments-----------------------',all_departments)
        # print('final_output-----------------------',final_output)
        return {
            'total_not_assigned_so': total_not_assigned_so if total_not_assigned_so else 0,
            'total_assigned_so': total_assigned_so if total_assigned_so else 0,
            'total_count_in_progress_so': total_count_in_progress_so if total_count_in_progress_so else 0,
            'total_count_repair_so': total_count_repair_so if total_count_repair_so else 0,
            'total_count_qa_so': total_count_qa_so if total_count_qa_so else 0,
            'total_count_re_qa_so': total_count_re_qa_so if total_count_re_qa_so else 0,
            'total_count_re_delivery_so': total_count_re_delivery_so if total_count_re_delivery_so else 0,
            'total_count_complete_so': total_count_complete_so if total_count_complete_so else 0,
            'total_allocated_so': total_allocated_so,
            # 'total_engineer_name': output_data,
            # 'engineer_department': all_departments,
            # 'engineer_workload': department_counts,
            'total_engineer_name': final_output,
            'engineer_department': all_departments,
            'engineer_workload': department_counts,
        }

    @api.model
    def get_chart_data(self,year,month):
        uid = request.session.uid
        user = self.env["res.users"].browse(uid)
        operating_ids = user.operating_unit_ids.ids
        operating_id = user.default_operating_unit_id.id
        if operating_id:
            department_id = str(tuple(operating_ids)).replace(',)', ')')
        else:
            department_id = str(tuple(operating_id)).replace(',)', ')')
        if month=='':
            current_date = datetime.date.today()
            month = current_date.month
        else:
            month = month

        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)

        spike_chart = """select fs.order_date as order_date,COUNT(fs.order_no) AS total_orders
            --rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            --dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			where Extract('YEAR' FROM fs.order_date)={} and Extract('MONTH' FROM fs.order_date)={} and fs.company_id = {} and ou.id in {} and rs.id in (26)
			group by fs.order_date
			--rs.repair_status,fs.order_no ,rb.name,rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date
			order by order_date""".format(int(year),int(month), self.env.user.company_id.id,department_id)
        self._cr.execute(query=spike_chart)
        chart_data = self._cr.fetchall()
        # labels = []
        # dat = []
        labels = [row[0] for row in chart_data]
        dat = [row[1] for row in chart_data]

        return {'labels': labels, 'dat': dat}

    @api.model
    def get_chart_year_data(self, year):
        uid = request.session.uid
        user = self.env["res.users"].browse(uid)
        operating_ids = user.operating_unit_ids.ids
        operating_id = user.default_operating_unit_id.id
        if operating_id:
            department_id = str(tuple(operating_ids)).replace(',)', ')')
        else:
            department_id = str(tuple(operating_id)).replace(',)', ')')
        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)
        spike_chart = """select EXTRACT(MONTH FROM fs.order_date) AS month,COUNT(fs.order_no) AS total_orders
            --,rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            --dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            --fs.customer_id, fs.departments      
            FROM field_service AS fs
            LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
            LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
            LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
            LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
            LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
            LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
            LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
            where Extract('YEAR' FROM fs.order_date)={} AND fs.company_id = {} and ou.id in {} and rs.id in (26)
            GROUP BY EXTRACT(MONTH FROM fs.order_date)
            --group by rs.repair_status,fs.order_no ,rb.name,
            --rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
            --fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date, EXTRACT(MONTH FROM fs.order_date)
            ORDER BY month""".format(int(year),self.env.user.company_id.id,department_id)
        self._cr.execute(query=spike_chart)
        chart_data = self._cr.fetchall()
        dat = [row[1] for row in chart_data]
        labels = [calendar.month_name[int(row[0])] for row in chart_data]
        return {'labels': labels, 'dat': dat }

    @api.model
    def get_chart_assign_vs_complete_data(self, year, month):
        uid = request.session.uid
        if month == '':
            current_date = datetime.date.today()
            month = current_date.month
        else:
            month = month
        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)

        # bar_chart = """select rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
        #         dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1,
        #         fs.customer_id, fs.departments
    	# 		FROM field_service AS fs
    	# 		LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
    	# 		LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
    	# 		LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
    	# 		LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
    	# 		LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
    	# 		LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
    	# 		LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
    	# 		LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
    	# 		where Extract('YEAR' FROM fs.order_date)={} and Extract('MONTH' FROM fs.order_date)={} and ael.engineer_name = {} AND dr.company_id = {}
    	# 		group by rs.repair_status,fs.order_no ,rb.name,
    	# 		rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
    	# 		fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date""".format(int(year),
        #                                                                                                  int(month),
        #                                                                                                  uid,
        #                                                                                                  self.env.user.company_id.id)
        # self._cr.execute(query=bar_chart)
        # chart_data = self._cr.fetchall()
        bar_chart =""" select rps.name as engineer_name, COUNT(*) FILTER (WHERE rs.id in (23,32,24,29,35,34,28,27,30,38,31,26)) AS assigned_count,
            COUNT(*) FILTER (WHERE rs.id IN (26)) AS completed_count
            FROM field_service AS fs
            LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
            LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
            LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
            LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
            left join res_users as ru on ru.id = ael.engineer_name
	        left join res_partner as rps on rps.id = ru.partner_id
            LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
            WHERE EXTRACT(YEAR FROM fs.order_date) = {} AND EXTRACT(MONTH FROM fs.order_date) = {} AND dr.company_id = {}
            GROUP BY rps.name""".format(int(year),int(month), self.env.user.company_id.id)
        self._cr.execute(query=bar_chart)
        chart_data = self._cr.fetchall()
        # labels = []
        labels = [row[0] for row in chart_data]
        # labels = ["Assigned", "Completed"]
        # assign_data = [0]
        assign_data = [row[1] for row in chart_data]
        # complete_data = [0]
        complete_data = [row[2] for row in chart_data]
        #
        # for row in chart_data:
        #     if row[0] == 'Assigned':
        #         assign_data[0] = row[1]
        #     elif row[0] in ['Closed/Delivered']:
        #         complete_data[0] += row[2]

        # dat = [row[1] for row in chart_data]

        return {'labels': labels, 'assign_data': assign_data,'complete_data':complete_data}

    @api.model
    def get_chart_tat_data(self, year, month):
        uid = request.session.uid
        user = self.env["res.users"].browse(uid)
        operating_ids = user.operating_unit_ids.ids
        operating_id = user.default_operating_unit_id.id
        if operating_id:
            department_id = str(tuple(operating_ids)).replace(',)', ')')
        else:
            department_id = str(tuple(operating_id)).replace(',)', ')')
        if month == '':
            current_date = datetime.date.today()
            month = current_date.month
        else:
            month = month

        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)

        tat_chart = """select rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
                    dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
                    fs.customer_id, fs.departments      
        			FROM field_service AS fs
        			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
        			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
        			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
        			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
        			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
        			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
        			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
        			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
        			where Extract('YEAR' FROM fs.order_date)={} and Extract('MONTH' FROM fs.order_date)={} and dr.company_id = {} and ou.id in {}
        			group by rs.repair_status,fs.order_no ,rb.name,
        			rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
        			fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date""".format(int(year),int(month), self.env.user.company_id.id,department_id)
        self._cr.execute(query=tat_chart)
        chart_data = self._cr.fetchall()
        # labels = []
        # dat = []
        labels = [row[3] for row in chart_data]
        dat = [row[1] for row in chart_data]

        return {'labels': labels, 'dat': dat}



























