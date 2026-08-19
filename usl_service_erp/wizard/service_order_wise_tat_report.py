# -*- coding: utf-8 -*-
from xlsxwriter import workbook

from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from datetime import datetime
from dateutil.relativedelta import relativedelta
from io import BytesIO
import xlsxwriter
import base64
from odoo.exceptions import UserError


class ServiceOrderTATreport(models.TransientModel):
    _name = "so.tat.report"
    _description = "Service Order Wise TAT Report"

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

        query = """SELECT
            so.order_no AS "service order",
            dept.name AS "department",
            csc.name AS "csc name",
            loc.name AS "repair location",
            so.order_date AS "so confirm date",
            COUNT(drl.id) AS "total repair",
            -- same day repairs (0 day)
            SUM(CASE WHEN date(drl.diagnosis_date) = date(drl.current_date) THEN 1 ELSE 0 END) AS "same day repair qty",
            ROUND(
                CASE 
                    WHEN COUNT(drl.id) > 0 THEN 
                        100.0 * SUM(CASE WHEN date(drl.diagnosis_date) = date(drl.current_date) THEN 1 ELSE 0 END) / COUNT(drl.id)
                    ELSE 0
                END, 
                2
            ) AS "same day in %",
            -- 0-3 days repairs
            SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                     AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '3 days' THEN 1 ELSE 0 END) AS "0-3 days repair qty",
            ROUND(
                CASE 
                    WHEN COUNT(drl.id) > 0 THEN 
                        100.0 * SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                                         AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '3 days' THEN 1 ELSE 0 END) / COUNT(drl.id)
                    ELSE 0
                END,
                2
            ) AS "0-3 days repaired in %",
            -- 0-7 days repairs
            SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                     AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '7 days' THEN 1 ELSE 0 END) AS "0-7 days repair qty",
            ROUND(
                CASE 
                    WHEN COUNT(drl.id) > 0 THEN 
                        100.0 * SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                                         AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '7 days' THEN 1 ELSE 0 END) / COUNT(drl.id)
                    ELSE 0
                END, 
                2
            ) AS "0-7 days repaired in %",
            -- 0-15 days repairs
            SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                     AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '15 days' THEN 1 ELSE 0 END) AS "0-15 days repair qty",
            ROUND(
                CASE 
                    WHEN COUNT(drl.id) > 0 THEN 
                        100.0 * SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                                         AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '15 days' THEN 1 ELSE 0 END) / COUNT(drl.id)
                    ELSE 0
                END, 
                2
            ) AS "0-15 days repaired in %",
            -- 0-21 days repairs
            SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                     AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '21 days' THEN 1 ELSE 0 END) AS "0-21 days repair qty",
            ROUND(
                CASE 
                    WHEN COUNT(drl.id) > 0 THEN 
                        100.0 * SUM(CASE WHEN date(drl.diagnosis_date) > date(drl.current_date)
                                         AND date(drl.diagnosis_date) <= date(drl.current_date) + INTERVAL '21 days' THEN 1 ELSE 0 END) / COUNT(drl.id)
                    ELSE 0
                END, 
                2
            ) AS "0-21 days repaired in %"
        FROM
            field_service AS so
        LEFT JOIN
            operating_unit AS dept ON so.departments = dept.id
        LEFT JOIN
            res_branch AS csc ON so.branch_name = csc.id
        LEFT JOIN
            res_branch AS loc ON so.so_created_branch = loc.id
        LEFT JOIN
            diagnosis_repair AS dr ON so.id = dr.order_id
        LEFT JOIN
            diagnosis_repair_lines AS drl ON dr.id = drl.diagnosis_repair
        WHERE
            so.order_date BETWEEN '{}' AND '{}'
        GROUP BY
            so.order_no, dept.name, csc.name, loc.name, so.order_date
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

        report_name = 'Service Order Wise TAT Report'
        filename = '%s.xlsx' % report_name
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)

        worksheet.merge_range('E1:K1', 'Service Order Wise TAT Report' if not diff_item else 'Service Order Wise TAT Report(Different Item Only)',
                              wbf['header'])

        # Define columns and headers
        columns = [
            "SL", "Service Order", "Department", "CSC Name", "Repair Location", "SO Confirm Date",
            "Total Repair", "Same Day Repair Qty. (0 Day)", "Same Day in %", "(0-3) Days Repair Qty.",
            "(0-3) Days Repaired in %", "(0-7) Days Repair Qty", "(0-7) Days Repaired in %",
            "(0-15) Days Repair Qty.", "(0-15) Days Repaired in %", "(0-21) Days Repair Qty.",
            "(0-21) Days Repaired in %"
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
