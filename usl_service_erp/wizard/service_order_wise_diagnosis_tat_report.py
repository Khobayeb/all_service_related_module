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


class ServiceOrderDiagnosisTATreport(models.TransientModel):
    _name = "diagnosis.tat.report"
    _description = "Service Order Wise Diagnosis TAT Report"

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True, default=fields.Date.today)
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)
    diff_item = fields.Boolean(string="Different Item Only")

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'diff_item': self.diff_item,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        diff_item = data['form']['diff_item']

        query = """select 
        so.order_no as "service order",
        dept.name as "department",
        csc.name as "csc name",
        loc.name as "diagnosis location",
        so.order_date as "so confirm date",
        count(drl.id) as "total diagnosis",
        
        -- same day diagnosis (0 day)
        sum(case when date(drl.diagnosis_date) = date(so.order_date) then 1 else 0 end) as "same day diagnosis qty",
        round(
            case 
                when count(drl.id) > 0 then 
                    100.0 * sum(case when date(drl.diagnosis_date) = date(so.order_date) then 1 else 0 end) / count(drl.id)
                else 0
            end, 
            2
        ) as "same day in %",
        
        -- 0-3 days diagnosis
        sum(case when date(drl.diagnosis_date) > date(so.order_date)
                 and date(drl.diagnosis_date) <= date(so.order_date) + interval '3 days' then 1 else 0 end) as "0-3 days diagnosis qty",
        round(
            case 
                when count(drl.id) > 0 then 
                    100.0 * sum(case when date(drl.diagnosis_date) > date(so.order_date)
                                     and date(drl.diagnosis_date) <= date(so.order_date) + interval '3 days' then 1 else 0 end) / count(drl.id)
                else 0
            end, 
            2
        ) as "0-3 days diagnosis in %",
        
        -- 0-7 days diagnosis
        sum(case when date(drl.diagnosis_date) > date(so.order_date)
                 and date(drl.diagnosis_date) <= date(so.order_date) + interval '7 days' then 1 else 0 end) as "0-7 days diagnosis qty",
        round(
            case 
                when count(drl.id) > 0 then 
                    100.0 * sum(case when date(drl.diagnosis_date) > date(so.order_date)
                                     and date(drl.diagnosis_date) <= date(so.order_date) + interval '7 days' then 1 else 0 end) / count(drl.id)
                else 0
            end, 
            2
        ) as "0-7 days diagnosis in %",
        
        -- 0-15 days diagnosis
        sum(case when date(drl.diagnosis_date) > date(so.order_date)
                 and date(drl.diagnosis_date) <= date(so.order_date) + interval '15 days' then 1 else 0 end) as "0-15 days diagnosis qty",
        round(
            case 
                when count(drl.id) > 0 then 
                    100.0 * sum(case when date(drl.diagnosis_date) > date(so.order_date)
                                     and date(drl.diagnosis_date) <= date(so.order_date) + interval '15 days' then 1 else 0 end) / count(drl.id)
                else 0
            end, 
            2
        ) as "0-15 days diagnosis in %",
        
        -- 0-21 days diagnosis
        sum(case when date(drl.diagnosis_date) > date(so.order_date)
                 and date(drl.diagnosis_date) <= date(so.order_date) + interval '21 days' then 1 else 0 end) as "0-21 days diagnosis qty",
        round(
            case 
                when count(drl.id) > 0 then 
                    100.0 * sum(case when date(drl.diagnosis_date) > date(so.order_date)
                                     and date(drl.diagnosis_date) <= date(so.order_date) + interval '21 days' then 1 else 0 end) / count(drl.id)
                else 0
            end, 
            2
        ) as "0-21 days diagnosis in %"
        from diagnosis_repair as dr
        left join
            diagnosis_repair_lines as drl on dr.id = drl.diagnosis_repair  -- join with diagnosis_repair_lines
        left join
            field_service as so on dr.order_id = so.id  -- join with field_service (service order)
        left join
            operating_unit as dept on so.departments = dept.id
        left join
            res_branch as csc on so.branch_name = csc.id
        left join
            res_branch as loc on so.so_created_branch = loc.id

        where 
        drl.diagnosis_status = 'progress'  
        and so.order_date between '{}' AND '{}'  
        group by
        so.order_no, dept.name, csc.name, loc.name, so.order_date;
        """.format(
            start_date.strftime('%Y-%m-%d'),
            end_date.strftime('%Y-%m-%d')
        )

        if diff_item:
            query += " HAVING ptd.list_price IS NOT NULL"

        self._cr.execute(query)
        result = self._cr.fetchall()

        if not result:
            raise UserError("No data found for the given date range.")

        report_name = 'Service Order Wise Diagnosis TAT Report'
        filename = '%s.xlsx' % report_name
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)

        worksheet.merge_range('E1:K1', 'Service Order Wise Diagnosis TAT Report' if not diff_item else 'Service Order Wise Diagnosis TAT Report(Different Item Only)',
                              wbf['header'])

        # Define columns and headers
        columns = [
            "SL", "Service Order", "Department", "CSC Name", "Diagnosis Repair Location", "SO Confirm Date",
            "Total Diagnosis", "Same Day Diagnosis Qty. (0 Day)", "Same Day in %", "(0-3) Days Diagnosis Qty.",
            "(0-3) Days Diagnosis in %", "(0-7) Days Diagnosis Qty", "(0-7) Days Diagnosis in %",
            "(0-15) Days Diagnosis Qty.", "(0-15) Days Diagnosis in %", "(0-21) Days Diagnosis Qty.",
            "(0-21) Days Diagnosis in %"
        ]

        row, col = 5, 0
        for idx, header in enumerate(columns):
            worksheet.write(row, col + idx, header, wbf['header_orange'])

        # Write data
        for a, value in enumerate(result, 1):
            row += 1
            worksheet.write(row, col, a)
            for i, val in enumerate(value):
                worksheet.write(row, col + i + 1, val if val else 0)

        workbook.close()
        out = base64.encodebytes(fp.getvalue())
        self.write({'datas': out, 'datas_fname': filename})
        fp.close()

        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': f'web/content/?model={self._name}&id={self.id}&field=datas&download=true&filename={filename}'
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
        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['orange'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['header_yellow'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['yellow'], 'font_color': '#000000',
             'font_name': 'Georgia'})
        wbf['footer'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
        return wbf, workbook
