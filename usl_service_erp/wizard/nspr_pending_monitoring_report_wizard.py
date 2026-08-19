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


class NsprPendingMonitoring(models.TransientModel):
    _name = "nspr.pending.monitoring"
    _description = "Nspr Pending Monitoring Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        data = {
            'model': self._name,
            'ids': self.ids,
            'form': {
                'start_date': self.start_date,
                'end_date': self.end_date,
                'branch_id':self.branch_id,
                'company_id':self.company_id,
                'department_id':self.department_id,
            },
        }
        start_date = data['form']['start_date']
        end_date = data['form']['end_date']
        branch_id = data['form']['branch_id']
        company_id = data['form']['company_id']
        department_id = data['form']['department_id']
        where_branch_id = "1=1"
        where_company_id = "1=1"
        where_department_id = "1=1"
        # if branch_id:
        #     where_branch_id = " quant.product_id = %s" % str(tuple(branch_id.ids)).replace(',)', ')')
        # if company_id:
        #     where_company_id =  " quant.product_id = %s" % str(tuple(company_id.ids)).replace(',)', ')')
        # if department_id:
        #     where_department_id = " quant.product_id = %s" % str(tuple(department_id.ids)).replace(',)', ')')

        if branch_id:
            where_branch_id = "sp.branch_id = %s" % branch_id.id

        if company_id:
            where_company_id = "sp.company_id = %s" % company_id.id

        if department_id:
            where_department_id = "sp.operating_unit_id = %s" % department_id.id

        where_date = "1=1"
        if start_date and end_date:
            where_date = "sp.scheduled_date::DATE between '{}' and '{}'".format(
                start_date.strftime(DATETIME_FORMAT),
                end_date.strftime(DATETIME_FORMAT),
            )
        elif start_date:
            where_date = "sp.scheduled_date::DATE >= '{}'".format(start_date.strftime(DATETIME_FORMAT))
        elif end_date:
            where_date = "sp.scheduled_date::DATE <= '{}'".format(end_date.strftime(DATETIME_FORMAT))

        query = """




-- NSPR pending: receive from NSPR moves; outflows = delivery (direct + alt map),
-- approved sales return (done qty only), return-to-customer — aligned with
-- non_serial_product_receive_from_customer remaining-qty logic.

WITH delivery_qty AS (
    SELECT
        sp.origin AS nspr_origin,
        sml.product_id AS product_id,
        SUM(sml.quantity) AS qty
    FROM stock_move_line sml
    JOIN stock_picking sp ON sp.id = sml.picking_id
    WHERE COALESCE(sp.non_serial_delivery, false) = true
      AND COALESCE(sp.nspr_return_from_parent, false) = false
      AND sp.origin IS NOT NULL
      AND sp.state = 'done'
      AND sml.state = 'done'
    GROUP BY sp.origin, sml.product_id
),

-- Alternate delivery: only when delivered SKU is NOT on the NSPR receive lines
-- (prevents double-counting direct deliveries already in delivery_qty).
alt_delivery_qty AS (
    SELECT
        sp.origin AS nspr_origin,
        mapped.receive_product_id AS product_id,
        SUM(sml.quantity) AS qty
    FROM stock_move_line sml
    JOIN stock_move sm ON sm.id = sml.move_id
    JOIN stock_picking sp ON sp.id = sml.picking_id
    JOIN stock_picking sp_nspr ON sp_nspr.name = sp.origin
    JOIN LATERAL (
        SELECT COALESCE(
            CASE
                WHEN sm.received_product_id IS NOT NULL
                 AND sm.received_product_id IS DISTINCT FROM sml.product_id
                 AND EXISTS (
                     SELECT 1
                     FROM stock_move_line sml_chk
                     WHERE sml_chk.picking_id = sp_nspr.id
                       AND sml_chk.product_id = sm.received_product_id
                 )
                THEN sm.received_product_id
            END,
            (
                SELECT sri.main_product_id
                FROM stock_request_item sri
                WHERE sri.request_picking_id = sp_nspr.id
                  AND sri.product_id = sml.product_id
                  AND sri.main_product_id IS NOT NULL
                  AND sri.main_product_id IS DISTINCT FROM sml.product_id
                ORDER BY sri.id DESC
                LIMIT 1
            ),
            (
                SELECT sml_r.product_id
                FROM stock_move_line sml_r
                JOIN product_product pp_r ON pp_r.id = sml_r.product_id
                JOIN product_template pt_r ON pt_r.id = pp_r.product_tmpl_id
                WHERE sml_r.picking_id = sp_nspr.id
                  AND sml_r.product_id IS DISTINCT FROM sml.product_id
                  AND (
                      TRIM(COALESCE(sm.description_picking, ''))
                          = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                      OR TRIM(COALESCE(sm.name, ''))
                          = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                  )
                ORDER BY sml_r.id
                LIMIT 1
            ),
            (
                SELECT sm_r.product_id
                FROM stock_move sm_r
                JOIN product_product pp_r ON pp_r.id = sm_r.product_id
                JOIN product_template pt_r ON pt_r.id = pp_r.product_tmpl_id
                WHERE sm_r.picking_id = sp_nspr.id
                  AND sm_r.state = 'done'
                  AND sm_r.product_id IS DISTINCT FROM sml.product_id
                  AND (
                      TRIM(COALESCE(sm.description_picking, ''))
                          = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                      OR TRIM(COALESCE(sm.name, ''))
                          = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                  )
                ORDER BY sm_r.id
                LIMIT 1
            ),
            (
                SELECT sml_only.product_id
                FROM stock_move_line sml_only
                WHERE sml_only.picking_id = sp_nspr.id
                  AND sml_only.product_id IS DISTINCT FROM sml.product_id
                  AND (
                      SELECT COUNT(DISTINCT sml_cnt.product_id)
                      FROM stock_move_line sml_cnt
                      WHERE sml_cnt.picking_id = sp_nspr.id
                  ) = 1
                LIMIT 1
            ),
            (
                SELECT sml_unmatched.product_id
                FROM stock_move_line sml_unmatched
                WHERE sml_unmatched.picking_id = sp_nspr.id
                  AND sml_unmatched.state = 'done'
                  AND sml_unmatched.product_id IS DISTINCT FROM sml.product_id
                  AND NOT EXISTS (
                      SELECT 1
                      FROM stock_move_line sml_d
                      JOIN stock_picking sp_d ON sp_d.id = sml_d.picking_id
                      WHERE sp_d.origin = sp.origin
                        AND COALESCE(sp_d.non_serial_delivery, false) = true
                        AND COALESCE(sp_d.nspr_return_from_parent, false) = false
                        AND sp_d.state = 'done'
                        AND sml_d.state = 'done'
                        AND sml_d.product_id = sml_unmatched.product_id
                  )
                  AND (
                      SELECT COUNT(*)
                      FROM stock_move_line sml_cnt
                      WHERE sml_cnt.picking_id = sp_nspr.id
                        AND sml_cnt.state = 'done'
                        AND sml_cnt.product_id IS DISTINCT FROM sml.product_id
                        AND NOT EXISTS (
                            SELECT 1
                            FROM stock_move_line sml_d2
                            JOIN stock_picking sp_d2 ON sp_d2.id = sml_d2.picking_id
                            WHERE sp_d2.origin = sp.origin
                              AND COALESCE(sp_d2.non_serial_delivery, false) = true
                              AND COALESCE(sp_d2.nspr_return_from_parent, false) = false
                              AND sp_d2.state = 'done'
                              AND sml_d2.state = 'done'
                              AND sml_d2.product_id = sml_cnt.product_id
                        )
                  ) = 1
                ORDER BY sml_unmatched.id
                LIMIT 1
            )
        ) AS receive_product_id
    ) mapped ON TRUE
    WHERE COALESCE(sp.non_serial_delivery, false) = true
      AND COALESCE(sp.nspr_return_from_parent, false) = false
      AND sp.origin IS NOT NULL
      AND sp.state = 'done'
      AND sml.state = 'done'
      AND mapped.receive_product_id IS NOT NULL
      AND sml.product_id IS DISTINCT FROM mapped.receive_product_id
      AND NOT EXISTS (
          SELECT 1
          FROM stock_move_line sml_recv
          WHERE sml_recv.picking_id = sp_nspr.id
            AND sml_recv.state = 'done'
            AND sml_recv.product_id = sml.product_id
      )
    GROUP BY sp.origin, mapped.receive_product_id
),

-- Approved sales return only (done qty) — matches UI remaining-qty logic.
sales_returns AS (
    SELECT
        nsr.nsp_id,
        nsrl.product AS product_id,
        SUM(COALESCE(nsrl.done, 0)) AS qty
    FROM nsp_sales_return nsr
    JOIN nsp_sales_return_lines nsrl
        ON nsrl.nsp_sales_return_id = nsr.id
    WHERE nsr.state = 'approved'
    GROUP BY nsr.nsp_id, nsrl.product
),

return_customer_lines AS (
    SELECT
        spo.origin AS rtc_origin,
        sml.product_id,
        SUM(sml.quantity) AS qty
    FROM stock_move_line sml
    JOIN stock_picking spo ON spo.id = sml.picking_id
    WHERE COALESCE(spo.nspr_return_from_parent, false) = true
      AND spo.state = 'done'
      AND sml.state = 'done'
    GROUP BY spo.origin, sml.product_id
),

return_customer AS (
    SELECT
        sp_nspr.id AS nsp_id,
        r.product_id,
        SUM(r.qty) AS qty
    FROM return_customer_lines r
    JOIN stock_picking sp_nspr
        ON sp_nspr.name LIKE 'NSPR%%'
       AND r.rtc_origin ILIKE 'Return of ' || sp_nspr.name
    GROUP BY sp_nspr.id, r.product_id
),

branch_stock AS (
    SELECT sq.product_id,
        sw.branch_id,
        SUM(sq.quantity) AS branch_current_stock
    FROM stock_quant sq
    JOIN stock_location sl ON sl.id = sq.location_id
    JOIN stock_warehouse sw ON sw.lot_stock_id = sl.id
    WHERE sl.usage = 'internal'
      AND COALESCE(sw.is_warranty_warehouse, false) = true
      AND COALESCE(sw.is_engineering_warehouse, false) = false
    GROUP BY sq.product_id, sw.branch_id
),

company_stock AS (
    SELECT sq.product_id,
        SUM(sq.quantity) AS all_branch_stock
    FROM stock_quant sq
    JOIN stock_location sl ON sl.id = sq.location_id
    JOIN stock_warehouse sw ON sw.lot_stock_id = sl.id
    WHERE sl.usage = 'internal'
      AND COALESCE(sw.is_warranty_warehouse, false) = true
      AND COALESCE(sw.is_engineering_warehouse, false) = false
    GROUP BY sq.product_id
),

base_data AS (
    SELECT
        rb.name AS csc,
        sp.name AS nspr_job_no,
        sp.scheduled_date::date AS receive_date,
        rpr.name AS received_by,
        rpc.name AS customer_name,
        COALESCE(pt.name->>'en_US', pt.name::text) AS receive_item_name,
        pb.name AS brand,
        pc.name AS category,
        pp.id AS product_id,

        SUM(CASE WHEN sm.state = 'done' THEN sm.quantity ELSE 0 END) AS receive_qty,
        COALESCE(MAX(bs.branch_current_stock), 0) AS branch_current_stock,
        COALESCE(MAX(cs.all_branch_stock), 0) AS all_branch_stock,
        COALESCE(MAX(dq.qty), 0) AS delivery_qty_raw,
        COALESCE(MAX(adq.qty), 0) AS alt_delivery_qty_raw,
        COALESCE(MAX(srt.qty), 0) AS sales_return_qty,
        COALESCE(MAX(rc.qty), 0) AS return_to_customer_qty,
        CURRENT_DATE - sp.scheduled_date::date AS tat,
        MAX(sp.remark) AS receive_remarks

    FROM stock_picking sp
    JOIN stock_move sm ON sm.picking_id = sp.id
    JOIN product_product pp ON pp.id = sm.product_id
    JOIN product_template pt ON pt.id = pp.product_tmpl_id
    LEFT JOIN delivery_qty dq
        ON dq.nspr_origin = sp.name AND dq.product_id = pp.id
    LEFT JOIN alt_delivery_qty adq
        ON adq.nspr_origin = sp.name AND adq.product_id = pp.id
    LEFT JOIN sales_returns srt
        ON srt.nsp_id = sp.id AND srt.product_id = pp.id
    LEFT JOIN return_customer rc
        ON rc.nsp_id = sp.id AND rc.product_id = pp.id
    LEFT JOIN branch_stock bs ON bs.product_id = pp.id AND bs.branch_id = sp.branch_id
    LEFT JOIN company_stock cs ON cs.product_id = pp.id

    LEFT JOIN res_branch rb ON rb.id = sp.branch_id
    LEFT JOIN res_users rur ON rur.id = sp.create_uid
    LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
    LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
    LEFT JOIN product_brand pb ON pb.id = pt.brand_id
    LEFT JOIN product_category pc ON pc.id = pt.categ_id

    WHERE sp.name LIKE 'NSPR%%'
      AND sp.state NOT IN ('draft', 'assigned', 'cancel')
      AND {0}
      AND {1}
      AND {2}
      AND {3}

    GROUP BY
        sp.id,
        pp.id,
        rb.name,
        sp.name,
        sp.scheduled_date,
        rpr.name,
        rpc.name,
        pt.name,
        pb.name,
        pc.name
),

final_data AS (
    SELECT
        csc,
        nspr_job_no,
        receive_date,
        received_by,
        customer_name,
        receive_item_name,
        brand,
        category,
        product_id,
        receive_qty,
        branch_current_stock,
        all_branch_stock,
        delivery_qty_raw AS delivery_qty,
        alt_delivery_qty_raw AS alt_delivery_qty,
        sales_return_qty,
        return_to_customer_qty,
        tat,
        receive_remarks
    FROM base_data),

-- Per product outflows (NSPR delivery + NSPD alt + returns); do not mix into receive_qty
product_outflow AS (
    SELECT
        nspr_job_no,
        product_id,
        SUM(delivery_qty) AS delivery_qty,
        SUM(alt_delivery_qty) AS alt_delivery_qty,
        SUM(sales_return_qty) AS sales_return_qty,
        SUM(return_to_customer_qty) AS return_to_customer_qty
    FROM final_data
    GROUP BY nspr_job_no, product_id
),

-- Jobs that still have pending at job level (same rule as one-row-per-NSPR report)
pending_jobs AS (
    SELECT nspr_job_no
    FROM final_data
    GROUP BY nspr_job_no
    HAVING
        SUM(receive_qty) >
        (
            SUM(delivery_qty)
            + SUM(alt_delivery_qty)
            + SUM(sales_return_qty)
            + SUM(return_to_customer_qty)
        )
)

-- One row per NSPR + product: receive from NSPR line only, outflows from product_outflow
SELECT
    fd.csc,
    fd.nspr_job_no,
    fd.receive_date,
    fd.received_by,
    fd.customer_name,
    fd.receive_item_name,
    fd.brand,
    fd.category,

    fd.receive_qty,
    fd.branch_current_stock,
    fd.all_branch_stock,

    po.delivery_qty AS total_delivery_qty,
    po.alt_delivery_qty AS total_alt_delivery_qty,
    po.sales_return_qty AS total_sales_return_qty,
    po.return_to_customer_qty AS total_return_to_customer_qty,

    fd.receive_qty
    - ( po.delivery_qty
        + po.alt_delivery_qty
        + po.sales_return_qty
        + po.return_to_customer_qty
    ) AS pending_qty,

    fd.tat,
    fd.receive_remarks
FROM final_data fd
JOIN product_outflow po
    ON po.nspr_job_no = fd.nspr_job_no
   AND po.product_id = fd.product_id
JOIN pending_jobs pj
    ON pj.nspr_job_no = fd.nspr_job_no
WHERE fd.receive_qty > 0
  AND (
        fd.receive_qty
        - ( po.delivery_qty
            + po.alt_delivery_qty
            + po.sales_return_qty
            + po.return_to_customer_qty
        )
    ) > 0
ORDER BY fd.receive_date DESC, fd.nspr_job_no, fd.receive_item_name;
        """.format(where_date, where_branch_id, where_company_id, where_department_id)
        self._cr.execute(query=query)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the selected filters.")
        report_name = 'NSPR Pending Monitoring Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)
        worksheet.merge_range('A1:O1', 'NSPR Pending Monitoring Report', wbf['header'])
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
        worksheet.set_column(col + 9, col + 9, 18)
        worksheet.set_column(col + 10, col + 10, 18)
        worksheet.set_column(col + 11, col + 11, 25)
        worksheet.set_column(col + 12, col + 12, 25)
        worksheet.set_column(col + 13, col + 13, 12)
        worksheet.set_column(col + 14, col + 14, 25)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "NSPR Job No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 4, "Received by", wbf['header_orange'])
        worksheet.write(row, col + 5, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Item Name", wbf['header_orange'])
        worksheet.write(row, col + 7, "Brand", wbf['header_orange'])
        worksheet.write(row, col + 8, "Category", wbf['header_orange'])
        worksheet.write(row, col + 9, "Received Quantity", wbf['header_orange'])
        worksheet.write(row, col + 10, "Pending Quantity", wbf['header_orange'])
        worksheet.write(row, col + 11, "Branch Current Stock", wbf['header_orange'])
        worksheet.write(row, col + 12, "All Branch CSC Stock", wbf['header_orange'])
        worksheet.write(row, col + 13, "TAT", wbf['header_orange'])
        worksheet.write(row, col + 14, "Remarks", wbf['header_orange'])
        # Query returns 18 columns; Excel shows 14 data cols (indices 11-14 omitted):
        # 0 csc, 1 nspr_job_no, 2 receive_date, 3 received_by, 4 customer_name,
        # 5 receive_item_name, 6 brand, 7 category, 8 receive_qty,
        # 9 branch_current_stock, 10 all_branch_stock,
        # 11-14 delivery/return qty (not exported), 15 pending_qty, 16 tat, 17 receive_remarks

        def _translated_cell(val):
            if isinstance(val, dict):
                return val.get('en_US') or val.get(self.env.lang) or (next(iter(val.values()), None) if val else None) or ''
            return val if val is not None else ''

        def _format_tat(tat):
            if tat is None:
                return '0 '
            if hasattr(tat, 'total_seconds'):
                days = int(tat.total_seconds() // 86400)
                return '%s ' % days
            try:
                return '%s ' % int(tat)
            except (TypeError, ValueError):
                return str(tat)

        def _format_receive_dt(dt):
            if not dt:
                return ''
            if hasattr(dt, 'strftime'):
                return dt.strftime('%Y-%m-%d %H:%M:%S')
            return str(dt)

        a = 1
        for value in result:
            row += 1
            worksheet.write(row, col, a)
            worksheet.write(row, col + 1, value[0] or '')
            worksheet.write(row, col + 2, value[1] or '')
            worksheet.write(row, col + 3, _format_receive_dt(value[2]))
            worksheet.write(row, col + 4, value[3] or '')
            worksheet.write(row, col + 5, value[4] or '')
            worksheet.write(row, col + 6, _translated_cell(value[5]))
            worksheet.write(row, col + 7, value[6] or '')
            worksheet.write(row, col + 8, value[7] or '')
            worksheet.write(row, col + 9, float(value[8] or 0), wbf['content_number'])
            worksheet.write(row, col + 10, float(value[15] or 0), wbf['content_number'])
            worksheet.write(row, col + 11, float(value[9] or 0), wbf['content_number'])
            worksheet.write(row, col + 12, float(value[10] or 0), wbf['content_number'])
            worksheet.write(row, col + 13, _format_tat(value[16]))
            worksheet.write(row, col + 14, value[17] or '')
            a = a + 1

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

