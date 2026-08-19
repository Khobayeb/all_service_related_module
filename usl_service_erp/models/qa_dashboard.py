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
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
import xlsxwriter
import base64

ROUNDING_FACTOR = 16


class EngineerQaDashboard(models.Model):
    _name = 'qa.dashboard'

    @api.model
    def engineer_qa_data(self):
        uid = request.session.uid
        # employee_obj = self.env['hr.employee'].sudo().search([('user_id', '=', uid)])
        # engineer_id = employee_obj.id
        count_receive_pending_so = """select COUNT(*) AS total_count from stock_picking as sp
        left join field_service_stock_picking_rel as rel on sp.id = rel.stock_picking_id
        left join  field_service as fs on fs.id = rel.field_service_id
        left join repair_status as rs on rs.id = fs.repair_status1
        left join quality_assurance as qa on qa.order_id = fs.id
        left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
        left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
        left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
        where sp.company_id = {} and sp.custom_operation_transfer = true and sp.state!= 'done'""".format(
            self.env.user.company_id.id)
        self._cr.execute(query=count_receive_pending_so)
        total_count_receive_pending_qa = self._cr.fetchall()

        count_qc_so = """select COUNT(*) AS total_count,qa.repair_status_id from  field_service as fs 
        left join repair_status as rs on rs.id = fs.repair_status1
        left join quality_assurance as qa on qa.order_id = fs.id
        left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
        left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
        left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
        where fs.company_id ={} and rs.id in (27) group by qa.repair_status_id """.format(self.env.user.company_id.id)
        self._cr.execute(query=count_qc_so)
        total_count_qc = self._cr.fetchall()

        count_qa_so = """ select COUNT(*) AS total_count,qa.repair_status_id from field_service as fs
                left join repair_status as rs on rs.id = fs.repair_status1
                left join quality_assurance as qa on qa.order_id = fs.id
                left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
                left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
                left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
                where rs.id in (108) and fs.company_id = {} group by qa.repair_status_id""".format(
            self.env.user.company_id.id)
        self._cr.execute(query=count_qa_so)
        total_count_qa_assign = self._cr.fetchall()

        count_qa_reopen = """ select COUNT(*) AS total_count,qa.repair_status_id from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where rs.id in (30) and fs.company_id = {} group by qa.repair_status_id""".format(
            self.env.user.company_id.id)
        self._cr.execute(query=count_qa_reopen)
        total_count_qa_reopen = self._cr.fetchall()

        count_qa_complete = """ select COUNT(*) AS total_count,qa.repair_status_id from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and qadl.qa_status = 'complete' and qa.repair_status_id in (31) group by qa.repair_status_id  """.format(
            self.env.user.company_id.id)
        self._cr.execute(query=count_qa_complete)
        total_count_qa_complete = self._cr.fetchall()

        count_qa_ready = """select COUNT(*) AS total_count,qa.repair_status_id from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and qadl.qa_status = 'complete' and qa.repair_status_id in (31) group by qa.repair_status_id  """.format(
            self.env.user.company_id.id)
        self._cr.execute(query=count_qa_ready)
        count_qa_ready = self._cr.fetchall()

        count_qa_delivered_transfer = """select COUNT(*) AS total_count from stock_picking as sp
            left join field_service_stock_picking_rel as rel on sp.id = rel.stock_picking_id
            left join  field_service as fs on fs.id = rel.field_service_id
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and qadl.qa_status = 'complete' and sp.state!= 'done' and rs.id in (31)""".format(self.env.user.company_id.id)
        self._cr.execute(query=count_qa_delivered_transfer)
        total_count_qa_delivered_transfer = self._cr.fetchall()

        count_delivered_qa = """select COUNT(*) AS total_count,fs.repair_status1 from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where rs.id in (26) and fs.company_id = {} group by fs.repair_status1""".format(self.env.user.company_id.id)
        self._cr.execute(query=count_delivered_qa)
        total_count_delivered_qa = self._cr.fetchall()

        return {

            'total_count_receive_pending_qa': total_count_receive_pending_qa if total_count_receive_pending_qa else 0,
            'total_count_qc': total_count_qc if total_count_qc else 0,
            'total_count_qa_assign': total_count_qa_assign if total_count_qa_assign else 0,
            'total_count_qa_reopen': total_count_qa_reopen if total_count_qa_reopen else 0,
            'total_count_qa_complete': total_count_qa_complete if total_count_qa_complete else 0,
            'count_qa_ready': count_qa_ready if count_qa_ready else 0,
            'total_count_qa_delivered_transfer': total_count_qa_delivered_transfer if total_count_qa_delivered_transfer else 0,
            'total_count_delivered_qa': total_count_delivered_qa if total_count_delivered_qa else 0,
        }

    @api.model
    def get_chart_data(self, from_date, to_date):
        # uid = request.session.uid
        if isinstance(from_date, str):
            from_date = datetime.strptime(from_date, '%Y-%m-%d').date()
        if isinstance(to_date, str):
            to_date = datetime.strptime(to_date, '%Y-%m-%d').date()
        start_date = from_date
        end_date = to_date
        data_pending = """select 'Receive Pending',COUNT(*) AS total_count from stock_picking as sp
                left join field_service_stock_picking_rel as rel on sp.id = rel.stock_picking_id
                left join  field_service as fs on fs.id = rel.field_service_id
                left join repair_status as rs on rs.id = fs.repair_status1
                left join quality_assurance as qa on qa.order_id = fs.id
                left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
                left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
                left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
                where sp.company_id = {} and sp.create_date::DATE between '{}' and '{}' and sp.custom_operation_transfer = true and sp.state!= 'done'
                union all
               
            select  'QC Pending',COUNT(*) AS total_count from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and fs.order_date::DATE between '{}' and '{}' and  rs.id  in (27)
            
            union all
            
            select 'Delivery Pending',COUNT(*) AS total_count from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and qadl.qa_status = 'complete' and  rs.id not in (31) and fs.order_date::DATE between '{}' and '{}' """.format(
            self.env.user.company_id.id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'),
            self.env.user.company_id.id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'),
            self.env.user.company_id.id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
        self._cr.execute(query=data_pending)
        pending_data = self._cr.fetchall()
        labels = [row[0] for row in pending_data]
        delivery_pending = [row[1] for row in pending_data]

        return {'labels': labels, 'delivery_pending': delivery_pending}

    @api.model
    def get_qc_status_data(self, from_date, to_date):
        #     uid = request.session.uid
        if isinstance(from_date, str):
            from_date = datetime.strptime(from_date, '%Y-%m-%d').date()
        if isinstance(to_date, str):
            to_date = datetime.strptime(to_date, '%Y-%m-%d').date()
        start_date = from_date
        end_date = to_date

        bar_chart = """select 'Assigned',COUNT(*) FILTER (WHERE rs.id = 108) AS assigned_count
            from field_service as fs
            left join res_branch as rb on rb.id = fs.item_receive_branch
            left join res_branch as rbs on rbs.id = fs.branch_name
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
			left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
			left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and fs.create_date::DATE between '{}' and '{}'
            
            union all
            
            select 'Completed', COUNT(*) FILTER (WHERE rs.id = 26) AS completed_count
            from field_service as fs
            left join res_branch as rb on rb.id = fs.item_receive_branch
            left join res_branch as rbs on rbs.id = fs.branch_name
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
			left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
			left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and fs.create_date::DATE between '{}' and '{}' """.format(
            self.env.user.company_id.id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'),
            self.env.user.company_id.id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))
        self._cr.execute(query=bar_chart)
        chart_data = self._cr.fetchall()
        labels = [row[0] for row in chart_data]
        qc_status = [row[1] for row in chart_data]
        return {'labels': labels, 'qc_status': qc_status}

    @api.model
    def get_chart_tat_data(self):
        # uid = request.session.uid
        # if month == '':
        #     current_date = datetime.date.today()
        #     month = current_date.month
        # else:
        #     month = month
        #
        # if year == "":
        #     year = datetime.date.today().year
        # else:
        #     year = int(year)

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
        			where fs.company_id = {}
        			group by rs.repair_status,fs.order_no ,rb.name,
        			rbs.name,fs.imei_no,rp.name, ou.name,fs.p_delivery_date,dr.assign_engineer_id,fs.item_receive_branch,
        			fs.branch_name, fs.repair_status1,fs.customer_id, fs.departments,fs.order_date""".format(
            self.env.user.company_id.id)
        self._cr.execute(query=tat_chart)
        chart_data = self._cr.fetchall()
        labels = [row[3] for row in chart_data]
        dat = [row[1] for row in chart_data]

        return {'labels': labels, 'dat': dat}

    @api.model
    def get_chart_qc_complete_data(self, from_date, to_date):
        # uid = request.session.uid
        if isinstance(from_date, str):
            from_date = datetime.strptime(from_date, '%Y-%m-%d').date()
        if isinstance(to_date, str):
            to_date = datetime.strptime(to_date, '%Y-%m-%d').date()
        start_date = from_date
        end_date = to_date
        spike_chart = """select fs.create_date::DATE AS completion_date, COUNT(*) AS total_count from field_service as fs
            left join repair_status as rs on rs.id = fs.repair_status1
            left join quality_assurance as qa on qa.order_id = fs.id
            left join quality_assurance_details_lines as qadl on qadl.quality_assurance_id = qa.id
            left join assign_qa_engineer as aqe on aqe.id = qa.assign_qa_engineer_id
            left join assign_qa_engineer_line as aqel on aqel.engineer_id = aqe.id
            where fs.company_id = {} and qadl.qa_status = 'complete' and fs.create_date::DATE between '{}' and '{}'
			GROUP BY fs.create_date::DATE ORDER BY completion_date;""".format(self.env.user.company_id.id,
                                                                              start_date.strftime('%Y-%m-%d'),
                                                                              end_date.strftime('%Y-%m-%d'))
        self._cr.execute(query=spike_chart)
        chart_data = self._cr.fetchall()
        dat = [row[1] for row in chart_data]
        labels = [row[0] for row in chart_data]
        return {'labels': labels, 'dat': dat}
