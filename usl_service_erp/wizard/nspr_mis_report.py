# -*- coding: utf-8 -*-
from odoo import models, fields
from io import BytesIO
import xlsxwriter
import base64
from odoo.exceptions import UserError


class NsprMisReport(models.TransientModel):
    _name = "nspr.mis.report"
    _description = "Nspr MIS Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)
    diff_item = fields.Boolean(string="Different Item Only")

    def print_excel_report(self):
        start_date = self.start_date
        end_date = self.end_date
        diff_item = self.diff_item
        branch_id = self.branch_id
        company_id = self.company_id
        department_id = self.department_id

        # Literal % must be %% for psycopg2 (otherwise IndexError with execute(params))
        # Include cancelled NSPRs even if move lines were removed (INNER JOIN would drop them).
        where_parts = [
            "sp.name ILIKE 'NSPR%%'",
            "(sm.id IS NOT NULL OR sp.state = 'cancel')",
        ]
        query_params = []

        if start_date:
            where_parts.append(
                "(sp.scheduled_date::DATE >= %s OR (sp.state = 'cancel' AND sp.scheduled_date IS NULL))"
            )
            query_params.append(start_date)
        if end_date:
            where_parts.append(
                "(sp.scheduled_date::DATE <= %s OR (sp.state = 'cancel' AND sp.scheduled_date IS NULL))"
            )
            query_params.append(end_date)
        if branch_id:
            where_parts.append("sp.branch_id = %s")
            query_params.append(branch_id.id)
        if company_id:
            where_parts.append("sp.company_id = %s")
            query_params.append(company_id.id)
        if department_id:
            where_parts.append("sp.operating_unit_id = %s")
            query_params.append(department_id.id)

        where_sql = " AND ".join(where_parts)

        having_sql = ""
        if diff_item:
            having_sql = """
            HAVING (
                SELECT MAX(ptd_lp.list_price)
                FROM stock_move_line sml_lp
                JOIN product_product ppd_lp ON ppd_lp.id = sml_lp.product_id
                JOIN product_template ptd_lp ON ptd_lp.id = ppd_lp.product_tmpl_id
                WHERE spd.id IS NOT NULL
                  AND sml_lp.picking_id = spd.id
                  AND sml_lp.product_id = pp.id
            ) IS NOT NULL
            """

        query = """
        SELECT
            (array_agg(rb.name ORDER BY sm.id))[1] AS csc,
            sp.name AS nspr_job_no,
            sp.scheduled_date AS receive_date,
            (array_agg(rpc.name ORDER BY sm.id))[1] AS customer_name,
            (array_agg(pt.name ORDER BY sm.id))[1] AS receive_item_name,
            (array_agg(pb.name ORDER BY sm.id))[1] AS brand,
            (array_agg(pc.name ORDER BY sm.id))[1] AS category,
            COALESCE(SUM(sm.quantity), 0) AS receive_qty,
            COALESCE((
                SELECT SUM(sml_d.quantity)
                FROM stock_move_line sml_d
                WHERE spd.id IS NOT NULL
                  AND sml_d.picking_id = spd.id
                  AND sml_d.product_id = pp.id
            ), 0) AS delivery_qty,
            spd.scheduled_date AS delivery_date,
            (array_agg(rpr.name ORDER BY sm.id))[1] AS received_by,
            (array_agg(rprd.name ORDER BY sm.id))[1] AS delivery_by,
            MAX(spd.name) AS delivery_no,
            (CURRENT_DATE - sp.scheduled_date) AS tat,
            (SELECT ptd_i.name
             FROM stock_move_line sml_i
             JOIN product_product ppd_i ON ppd_i.id = sml_i.product_id
             JOIN product_template ptd_i ON ptd_i.id = ppd_i.product_tmpl_id
             WHERE spd.id IS NOT NULL
               AND sml_i.picking_id = spd.id
               AND sml_i.product_id = pp.id
             ORDER BY sml_i.id
             LIMIT 1) AS delivery_item_name,
            (SELECT MAX(ptd_a.list_price)
             FROM stock_move_line sml_a
             JOIN product_product ppd_a ON ppd_a.id = sml_a.product_id
             JOIN product_template ptd_a ON ptd_a.id = ppd_a.product_tmpl_id
             WHERE spd.id IS NOT NULL
               AND sml_a.picking_id = spd.id
               AND sml_a.product_id = pp.id) AS amount,
            MAX(sp.remark) AS remarks
        FROM stock_picking sp
        LEFT JOIN stock_move_line sm ON sm.picking_id = sp.id
        LEFT JOIN product_product pp ON pp.id = sm.product_id
        LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
        LEFT JOIN stock_picking spd ON spd.origin = sp.name AND spd.non_serial_delivery = 'true'
        LEFT JOIN res_branch rb ON rb.id = sp.branch_id
        LEFT JOIN res_users rur ON rur.id = sp.create_uid
        LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
        LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
        LEFT JOIN product_brand pb ON pb.id = pt.brand_id
        LEFT JOIN product_category pc ON pc.id = pt.categ_id
        LEFT JOIN res_users rurd ON rurd.id = spd.create_uid
        LEFT JOIN res_partner rprd ON rprd.id = rurd.partner_id
        WHERE """ + where_sql + """
        GROUP BY sp.id, pp.id, sp.name, sp.scheduled_date, spd.id, spd.scheduled_date, spd.name
        """ + having_sql + """
        ORDER BY sp.scheduled_date DESC NULLS LAST, sp.name, pp.id
        """
        self._cr.execute(query, tuple(query_params))
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the selected filters.")
        report_name = 'NSPR MIS Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        if diff_item:
            worksheet.merge_range('E1:K1', 'NSPR MIS Report(Different Item Only)', wbf['header'])
        else:
            worksheet.merge_range('E1:K1', 'NSPR MIS Report', wbf['header'])
        col = 0
        row = 5
        worksheet.set_column(col, col, 5)
        worksheet.set_column(col + 1, col + 1, 20)
        worksheet.set_column(col + 2, col + 2, 15)
        worksheet.set_column(col + 3, col + 3, 20)
        worksheet.set_column(col + 4, col + 4, 15)
        worksheet.set_column(col + 5, col + 5, 20)
        worksheet.set_column(col + 6, col + 6, 20)
        worksheet.set_column(col + 7, col + 7, 15)
        worksheet.set_column(col + 8, col + 8, 15)
        worksheet.set_column(col + 9, col + 9, 20)
        worksheet.set_column(col + 10, col + 10, 25)
        worksheet.set_column(col + 11, col + 11, 25)
        worksheet.set_column(col + 12, col + 12, 20)
        worksheet.set_column(col + 13, col + 13, 25)
        worksheet.set_column(col + 14, col + 14, 15)
        worksheet.set_column(col + 15, col + 15, 20)
        worksheet.set_column(col + 16, col + 16, 20)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "NSPR Receive No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 4, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 5, "Item Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Alternate item name", wbf['header_orange'])
        worksheet.write(row, col + 7, "Brand", wbf['header_orange'])
        worksheet.write(row, col + 8, "Category", wbf['header_orange'])
        worksheet.write(row, col + 9, "Received Quantity", wbf['header_orange'])
        worksheet.write(row, col + 10, "Delivery quantity", wbf['header_orange'])
        worksheet.write(row, col + 11, "Delivery date ", wbf['header_orange'])
        worksheet.write(row, col + 12, "Receive by", wbf['header_orange'])
        worksheet.write(row, col + 13, "Delivery By", wbf['header_orange'])
        worksheet.write(row, col + 14, "Delivery No", wbf['header_orange'])
        worksheet.write(row, col + 15, "TAT", wbf['header_orange'])
        worksheet.write(row, col + 16, "Remarks", wbf['header_orange'])
        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col+1, value[0])
            worksheet.write(row, col+2, value[1])
            worksheet.write(
                row, col + 3,
                value[2].strftime('%Y-%m-%d %H:%M:%S') if value[2] else '',
            )
            worksheet.write(row, col+4, value[3])
            text = value[4].get('en_US') if isinstance(value[4], dict) else value[4]
            worksheet.write(row, col + 5, text or '')
            alt_text = value[14].get('en_US') if isinstance(value[14], dict) else value[14]
            worksheet.write(row, col + 6, alt_text or '')
            worksheet.write(row, col+7, value[5])
            worksheet.write(row, col+8, value[6])
            worksheet.write(row, col+9, value[7])
            worksheet.write(row, col+10, value[8] if value[8] else 0)
            worksheet.write(row, col+11, value[9].strftime('%Y-%m-%d %H:%M:%S') if value[9] else 0)
            worksheet.write(row, col+12, value[10] if value[10] else 0)
            worksheet.write(row, col+13, value[11] if value[11] else 0)
            worksheet.write(row, col+14, value[12] if value[12] else 0)
            # worksheet.write(row, col+14, value[12])
            if value[13]:
                tat_total_seconds = value[13].total_seconds()  # Total seconds of TAT
                days = tat_total_seconds // 86400  # Calculate full days


                # Format the TAT as "XX days HH:MM:SS"
                tat_str = f"{int(days)} days"
            else:
                tat_str = "0 days "  # Default if no TAT value

            worksheet.write(row, col + 15, tat_str)
            worksheet.write(row, col+16, value[16])
            a=a+1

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