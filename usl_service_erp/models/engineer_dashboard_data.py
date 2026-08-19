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


class EngineerDashboard(models.Model):
    _name = 'engineer.dashboard'


    @api.model
    def engineer_so_data(self):
        uid = request.session.uid
        # employee_obj = self.env['hr.employee'].sudo().search([('user_id', '=', uid)])
        # engineer_id = employee_obj.id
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
			WHERE fs.company_id = {} AND rs.id IN (44)""".format(self.env.user.company_id.id)
        self._cr.execute(query=count_not_assigned_so)
        total_not_assigned_so = self._cr.fetchall()

        count_assigned_so=""" SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,ael.engineer_name,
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
			WHERE ael.engineer_name = {} AND fs.company_id = {} AND rs.id IN (23)""".format(
                uid, self.env.user.company_id.id)
        self._cr.execute(query=count_assigned_so)
        total_assigned_so = self._cr.fetchall()

        count_in_progress_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,ael.engineer_name,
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
			WHERE ael.engineer_name = {} AND dr.company_id = {} AND rs.id IN (24)""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_in_progress_so)
        total_count_in_progress_so = self._cr.fetchall()

        count_repair_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,ael.engineer_name,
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
			WHERE ael.engineer_name = {} AND dr.company_id = {} AND rs.id IN (27) AND drl.diagnosis_status ='complete'""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_repair_so)
        total_count_repair_so = self._cr.fetchall()

        count_qa_so = """ SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,aqel.engineer_name,
            aqel.engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			--LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			--LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			--LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
			left join assign_qa_engineer as aqe on aqe.order_id = fs.id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
			left join quality_assurance as qa on aqe.id= qa.assign_qa_engineer_id
			left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
			WHERE aqel.engineer_name = {} AND fs.company_id = {} AND rs.id IN (33,108)""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_qa_so)
        total_count_qa_so = self._cr.fetchall()

        count_re_qa_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,aqel.engineer_name,
            aqel.engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			--LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			--LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			--LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			left join assign_qa_engineer as aqe on aqe.order_id = fs.id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
			left join quality_assurance as qa on aqe.id= qa.assign_qa_engineer_id
			left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
			WHERE aqel.engineer_name = {} AND fs.company_id = {} AND rs.id IN (30)""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_re_qa_so)
        total_count_re_qa_so = self._cr.fetchall()

        count_re_delivery_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,aqel.engineer_name,
           aqel.engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			--LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			--LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			--LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			left join assign_qa_engineer as aqe on aqe.order_id = fs.id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
			left join quality_assurance as qa on aqe.id= qa.assign_qa_engineer_id
			left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
			WHERE aqel.engineer_name = {} AND fs.company_id = {} AND rs.id IN (31)""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_re_delivery_so)
        total_count_re_delivery_so = self._cr.fetchall()

        count_complete_so = """SELECT COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no,
            rs.repair_status, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,ael.engineer_name,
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
			WHERE ael.engineer_name = {} AND fs.company_id = {} AND rs.id IN (26)""".format(
            uid, self.env.user.company_id.id)
        self._cr.execute(query=count_complete_so)
        total_count_complete_so = self._cr.fetchall()

        count_allocated_so = """select fs.order_no as order_no,fs.order_date as order_date,rb.name as origin_branch, rbs.name as branch_name,fs.imei_no as imei_no,
               rs.repair_status as repair_status,rp.name as customer_name,ou.name as department,fs.p_delivery_date as p_delivery_date,dr.assign_engineer_id as assign_engineer_id,
               item_receive_branch as item_receive_branch,branch_name as branch_name, repair_status1 as repair_status1,customer_id as customer_id,departments as departments, dr.userid as userid
               from field_service as fs 
               left join res_branch as rb on rb.id = fs.item_receive_branch
               left join res_branch as rbs on rbs.id = fs.branch_name
               left join repair_status as rs on rs.id = fs.repair_status1
               left join res_partner as rp on rp.id = fs.customer_id
               left join operating_unit as ou on ou.id = fs.departments
               left join assign_engineer_details as aed on aed.order_id = fs.id
               left join assign_engineer_lines as ael on ael.engineer_id = aed.id
	           left join diagnosis_repair as dr on dr.assign_engineer_id = aed.id where ael.engineer_name = {} and fs.company_id = {} and rs.id IN (23,24,32)""".format(
                uid, self.env.user.company_id.id)
        self._cr.execute(query=count_allocated_so)
        total_allocated_so = self._cr.fetchall()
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
        }

    @api.model
    def get_chart_data(self,year,month):
        uid = request.session.uid
        if month=='':
            current_date = datetime.date.today()
            month = current_date.month
        else:
            month = month

        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)

        spike_chart = """select fs.order_date as order_date,COUNT(*) OVER() AS total_records
            --rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            --dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments      
			FROM field_service AS fs
			LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
			LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
			LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
			LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
			LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
			--LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			--LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			--LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id 
			where Extract('YEAR' FROM fs.order_date)={} and Extract('MONTH' FROM fs.order_date)={} and ael.engineer_name = {} AND fs.company_id = {} AND rs.id in (26)
			group by fs.order_date order by order_date
			--rs.repair_status,fs.order_no ,rb.name,rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
			--fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date
			""".format(int(year),int(month),uid, self.env.user.company_id.id)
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
        if year == "":
            year = datetime.date.today().year
        else:
            year = int(year)
        spike_chart = """select EXTRACT(MONTH FROM fs.order_date) AS month,COUNT(*) OVER() AS total_records
            --rs.repair_status,COUNT(*) OVER() AS total_records,fs.order_no, fs.order_date, rb.name AS origin_branch, rbs.name AS branch_name, fs.imei_no, rp.name AS customer_name, ou.name AS department, fs.p_delivery_date,
            --dr.assign_engineer_id, fs.item_receive_branch, fs.branch_name, fs.repair_status1, 
            --fs.customer_id, fs.departments      
            FROM field_service AS fs
            LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
            LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
            LEFT JOIN res_partner AS rp ON rp.id = fs.customer_id
            LEFT JOIN operating_unit AS ou ON ou.id = fs.departments
            --LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
            --LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
            --LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
            LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id  
            where Extract('YEAR' FROM fs.order_date)={} and ael.engineer_name = {} AND fs.company_id = {} AND rs.id in (26)
            group by EXTRACT(MONTH FROM fs.order_date)
            --rs.repair_status,fs.order_no ,rb.name,rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
            --fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date, EXTRACT(MONTH FROM fs.order_date) ORDER BY EXTRACT(MONTH FROM fs.order_date)
            ORDER BY month""".format(int(year),uid,self.env.user.company_id.id)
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
        bar_chart =""" select rs.repair_status, COUNT(*) FILTER (WHERE rs.id = 23) AS assigned_count,
            COUNT(*) FILTER (WHERE rs.id IN (26)) AS completed_count
            FROM field_service AS fs
            LEFT JOIN res_branch AS rb ON rb.id = fs.item_receive_branch
            LEFT JOIN res_branch AS rbs ON rbs.id = fs.branch_name
            LEFT JOIN repair_status AS rs ON rs.id = fs.repair_status1
            --LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
            --LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
            --LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id
            LEFT JOIN assign_engineer_details AS aed ON aed.order_id = fs.id
			LEFT JOIN assign_engineer_lines AS ael ON ael.engineer_id = aed.id
			LEFT JOIN diagnosis_repair AS dr ON dr.assign_engineer_id = aed.id  
            WHERE EXTRACT(YEAR FROM fs.order_date) = {} AND EXTRACT(MONTH FROM fs.order_date) = {} AND ael.engineer_name = {} AND dr.company_id = {}
            GROUP BY rs.repair_status""".format(int(year),int(month),uid, self.env.user.company_id.id)
        self._cr.execute(query=bar_chart)
        chart_data = self._cr.fetchall()
        # labels = []
        # labels = [row[3] for row in chart_data]
        labels = ["Assigned", "Completed"]
        assign_data = [0]
        complete_data = [0]

        for row in chart_data:
            if row[0] == 'Assigned':
                assign_data[0] = row[1]
            elif row[0] in ['Canceled/Delivered', 'Closed/Delivered']:
                complete_data[0] += row[2]

        # dat = [row[1] for row in chart_data]

        return {'labels': labels, 'assign_data': assign_data,'complete_data':complete_data}

    @api.model
    def get_chart_tat_data(self, year, month):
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
        			where Extract('YEAR' FROM fs.order_date)={} and Extract('MONTH' FROM fs.order_date)={} and ael.engineer_name = {} AND dr.company_id = {} 
        			group by rs.repair_status,fs.order_no ,rb.name,
        			rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
        			fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date""".format(int(year),
                                                                                                             int(month),
                                                                                                             uid,
                                                                                                             self.env.user.company_id.id)
        self._cr.execute(query=tat_chart)
        chart_data = self._cr.fetchall()
        # labels = []
        # dat = []
        labels = [row[3] for row in chart_data]
        dat = [row[1] for row in chart_data]

        return {'labels': labels, 'dat': dat}



























