# -*- coding: utf-8 -*-
from odoo import models, fields
from io import BytesIO
import xlsxwriter
import base64
from odoo.exceptions import UserError


class NsprTransactionMisReport(models.TransientModel):
    _name = "nspr.transaction.mis.report"
    _description = "Nspr Transaction MIS Report"

    start_date = fields.Date(string='Start Date')
    end_date = fields.Date(string='End Date')
    branch_id = fields.Many2one('res.branch', domain=lambda x: [('id', 'in', x.env.user.branch_ids.ids)])
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', string="Department")
    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        start_date = self.start_date
        end_date = self.end_date
        branch_id = self.branch_id
        company_id = self.company_id
        department_id = self.department_id

        # Literal % must be %% for psycopg2 when using execute(params).
        common_where_parts = []
        query_params = []
        if start_date:
            common_where_parts.append("sp.scheduled_date::DATE >= %s")
            query_params.append(start_date)
        if end_date:
            common_where_parts.append("sp.scheduled_date::DATE <= %s")
            query_params.append(end_date)
        if branch_id:
            common_where_parts.append("sp.branch_id = %s")
            query_params.append(branch_id.id)
        if company_id:
            common_where_parts.append("sp.company_id = %s")
            query_params.append(company_id.id)
        if department_id:
            common_where_parts.append("sp.operating_unit_id = %s")
            query_params.append(department_id.id)

        # main_where_sql = " AND ".join(["sp.name ILIKE 'NSPR%%'"] + common_where_parts)
        main_where_sql = " AND ".join(
            [
                "sp.name ILIKE 'NSPR%%'",
                "sp.state NOT IN ('draft','assigned', 'cancel')",
            ]
            + common_where_parts
        )

        alt_where_sql = " AND ".join(["sp.name ILIKE 'NSPD%%'"] + common_where_parts)
        all_query_params = tuple(query_params + query_params)

        # One row per receive picking + product (+ latest *done* delivery for metadata).
        # Delivery qty sums ALL done non_serial_delivery pickings for this NSPR + product
        # (so a newer draft after a validated delivery does not zero out delivered qty).
        # Exclude product return-to-customer pickings (stock.return): nspr_return_from_parent.
        # Delivery qty: done moves for receive product on all NSPD pickings; if zero (replacement-only),
        # sum done moves for other products on those same pickings (same origin / filters as main sum).
        # Sales return qty: approved only (done/demand). Sales return ref.: approved + submit_for_approval
        # (document no. visible while pending; qty stays 0 until approved — see nsp.sales.return.lines done).
        # Return to customer: origin + qty + date (done picking); sales return ref. + date (write_date).
        # Excel order: … → return-to-customer No → product return date → sales return ref. → sales return date → TAT → remarks.
        # Translated template names are JSON in DB — use ->>'en_US' (fallback ::text).
        query = (

            """
            --- for optimize 
            
            
             WITH filtered_nspr AS (
            SELECT sp.*
            FROM stock_picking sp
            WHERE {main_where_sql}
        ),
        filtered_nspd AS (
            SELECT sp.*
            FROM stock_picking sp
            WHERE {alt_where_sql}
              AND sp.origin IS NOT NULL
              AND sp.state = 'done'
        ),
        delivery_line_agg AS (
            SELECT
                sp_del.origin AS nspr_name,
                smv.product_id,
                SUM(smv.quantity)::numeric AS qty
            FROM stock_move_line smv
            INNER JOIN stock_picking sp_del ON sp_del.id = smv.picking_id
            WHERE sp_del.origin IN (SELECT fn.name FROM filtered_nspr fn)
              AND COALESCE(sp_del.non_serial_delivery, false)
              AND NOT COALESCE(sp_del.nspr_return_from_parent, false)
              AND sp_del.state = 'done'
              AND smv.state = 'done'
            GROUP BY sp_del.origin, smv.product_id
        ),
        delivery_totals_by_origin AS (
            SELECT d.nspr_name, SUM(d.qty)::numeric AS total_qty
            FROM delivery_line_agg d
            GROUP BY d.nspr_name
        ),
        serial_agg AS (
            SELECT
                smv.picking_id,
                smv.product_id,
                string_agg(DISTINCT sl.name::text, ', ' ORDER BY sl.name::text) AS serial_number
            FROM stock_move_line sml
            INNER JOIN stock_move smv ON smv.id = sml.move_id
            INNER JOIN stock_lot sl ON sl.id = sml.lot_id
            WHERE sml.lot_id IS NOT NULL
              AND sml.state = 'done'
              AND smv.picking_id IN (
                  SELECT id FROM filtered_nspr
                  UNION
                  SELECT id FROM filtered_nspd
              )
            GROUP BY smv.picking_id, smv.product_id
        ),
        sales_ret_qty AS (
            SELECT
                nsr.nsp_id,
                nsrl.product AS product_id,
                SUM(COALESCE(nsrl.done, nsrl.demand, 0))::numeric AS sales_return_qty
            FROM nsp_sales_return_lines nsrl
            INNER JOIN nsp_sales_return nsr ON nsr.id = nsrl.nsp_sales_return_id
            WHERE nsr.nsp_id IN (SELECT id FROM filtered_nspr)
              AND nsr.state IN ('approved', 'submit_for_approval')
            GROUP BY nsr.nsp_id, nsrl.product
        ),
        sales_ret_ref AS (
            SELECT
                sr.nsp_id,
                sr.product_id,
                string_agg(sr.name, ', ' ORDER BY sr.min_id) AS sales_return_ref
            FROM (
                SELECT
                    nsr2.nsp_id,
                    nsrl2.product AS product_id,
                    nsr2.name,
                    MIN(nsr2.id) AS min_id
                FROM nsp_sales_return nsr2
                INNER JOIN nsp_sales_return_lines nsrl2
                    ON nsrl2.nsp_sales_return_id = nsr2.id
                WHERE nsr2.nsp_id IN (SELECT id FROM filtered_nspr)
                  AND nsr2.state IN ('approved', 'submit_for_approval')
                GROUP BY nsr2.nsp_id, nsrl2.product, nsr2.name
            ) sr
            GROUP BY sr.nsp_id, sr.product_id
        ),
        sales_ret_date AS (
            SELECT
                sr.nsp_id,
                sr.product_id,
                MAX(sr.sales_return_date) AS sales_return_date
            FROM (
                SELECT
                    nsr2.nsp_id,
                    nsrl2.product AS product_id,
                    COALESCE(nsr2.write_date, nsr2.create_date)::date AS sales_return_date
                FROM nsp_sales_return nsr2
                INNER JOIN nsp_sales_return_lines nsrl2
                    ON nsrl2.nsp_sales_return_id = nsr2.id
                WHERE nsr2.nsp_id IN (SELECT id FROM filtered_nspr)
                  AND nsr2.state IN ('approved', 'submit_for_approval')
            ) sr
            GROUP BY sr.nsp_id, sr.product_id
        ),
        rtc_line_agg AS (
            SELECT
                spo.origin AS rtc_origin,
                smo.product_id,
                SUM(smo.quantity)::numeric AS qty,
                MAX(COALESCE(spo.date_done, spo.scheduled_date)) AS rtc_date
            FROM stock_move_line smo
            INNER JOIN stock_picking spo ON spo.id = smo.picking_id
            WHERE COALESCE(spo.nspr_return_from_parent, false)
              AND spo.state = 'done'
              AND smo.state = 'done'
              AND EXISTS (
                  SELECT 1
                  FROM filtered_nspr fn
                  WHERE spo.origin ILIKE 'Return of ' || fn.name
              )
            GROUP BY spo.origin, smo.product_id
        ),
        rtc_by_nspr_product AS (
            SELECT
                fn.id AS nsp_id,
                r.product_id,
                SUM(r.qty)::numeric AS return_to_customer_qty,
                string_agg(DISTINCT r.rtc_origin::text, ', ' ORDER BY r.rtc_origin::text)
                    AS return_to_customer_origin,
                MAX(r.rtc_date) AS product_return_date
            FROM rtc_line_agg r
            INNER JOIN filtered_nspr fn ON (r.rtc_origin ILIKE 'Return of ' || fn.name)
            GROUP BY fn.id, r.product_id
        ),
        latest_delivery AS (
            SELECT DISTINCT ON (d.origin)
                d.origin AS ld_origin,
                d.id AS ld_id,
                d.scheduled_date AS ld_scheduled_date,
                d.name AS ld_name,
                d.create_uid AS ld_create_uid
            FROM stock_picking d
            WHERE d.origin IN (
                SELECT name FROM filtered_nspr
                UNION
                SELECT name FROM filtered_nspd
            )
              AND COALESCE(d.non_serial_delivery, false)
              AND NOT COALESCE(d.nspr_return_from_parent, false)
              AND d.state = 'done'
            ORDER BY d.origin, d.id DESC
        ),
        nspd_alt_delivery AS (
            SELECT
                smv.picking_id,
                smv.product_id,
                SUM(smv.quantity)::numeric AS alt_delivery_qty_raw
            FROM stock_move_line smv
            WHERE smv.state = 'done'
              AND smv.picking_id IN (SELECT id FROM filtered_nspd)
            GROUP BY smv.picking_id, smv.product_id
        ),
        nspr_recv_product_info AS (
            SELECT
                sp.id AS nspr_id,
                pp.id AS product_id,
                (array_agg(COALESCE(pt.name->>'en_US', pt.name::text) ORDER BY sm.id))[1] AS item_name,
                (array_agg(pb.name ORDER BY sm.id))[1] AS brand,
                (array_agg(pc.name ORDER BY sm.id))[1] AS category
            FROM stock_picking sp
            INNER JOIN stock_move_line sm ON sm.picking_id = sp.id
            INNER JOIN product_product pp ON pp.id = sm.product_id
            INNER JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN product_brand pb ON pb.id = pt.brand_id
            LEFT JOIN product_category pc ON pc.id = pt.categ_id
            WHERE sp.id IN (
                SELECT id FROM filtered_nspr
                UNION
                SELECT sp_nspr.id
                FROM filtered_nspd sp_nspd
                INNER JOIN stock_picking sp_nspr ON sp_nspr.name = sp_nspd.origin
            )
            GROUP BY sp.id, pp.id
        ),
        alt_recv_item_map AS (
            SELECT DISTINCT ON (sp_nspd.id, sml_alt.product_id)
                sp_nspd.id AS nspd_picking_id,
                sml_alt.product_id AS alt_product_id,
                COALESCE(
                    npi_sri.item_name,
                    npi_lat.item_name,
                    npi_only.item_name,
                    NULLIF(TRIM(COALESCE(sm_alt.description_picking, sm_alt.name, '')), '')
                ) AS receive_item_name,
                COALESCE(npi_sri.brand, npi_lat.brand, npi_only.brand) AS receive_brand,
                COALESCE(npi_sri.category, npi_lat.category, npi_only.category) AS receive_category
            FROM filtered_nspd sp_nspd
            INNER JOIN stock_picking sp_nspr ON sp_nspr.name = sp_nspd.origin
            INNER JOIN stock_move_line sml_alt
                ON sml_alt.picking_id = sp_nspd.id AND sml_alt.state = 'done'
            INNER JOIN stock_move sm_alt ON sm_alt.id = sml_alt.move_id
            LEFT JOIN stock_request_item sri
                ON sri.request_picking_id = sp_nspr.id
                AND sri.product_id = sml_alt.product_id
                AND sri.main_product_id IS NOT NULL
            LEFT JOIN nspr_recv_product_info npi_sri
                ON npi_sri.nspr_id = sp_nspr.id AND npi_sri.product_id = sri.main_product_id
            LEFT JOIN LATERAL (
                SELECT sml_r.product_id AS main_product_id
                FROM stock_move_line sml_r
                INNER JOIN product_product pp_r ON pp_r.id = sml_r.product_id
                INNER JOIN product_template pt_r ON pt_r.id = pp_r.product_tmpl_id
                WHERE sml_r.picking_id = sp_nspr.id
                  AND sml_r.product_id IS DISTINCT FROM sml_alt.product_id
                  AND (
                      TRIM(COALESCE(sm_alt.description_picking, '')) = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                      OR TRIM(COALESCE(sm_alt.name, '')) = TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, ''))
                      OR (
                          NULLIF(TRIM(COALESCE(sm_alt.description_picking, sm_alt.name, '')), '') IS NOT NULL
                          AND (
                              TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, '')) ILIKE
                                  '%%' || TRIM(COALESCE(sm_alt.description_picking, sm_alt.name, '')) || '%%'
                              OR TRIM(COALESCE(sm_alt.description_picking, sm_alt.name, '')) ILIKE
                                  '%%' || TRIM(COALESCE(pt_r.name->>'en_US', pt_r.name::text, '')) || '%%'
                          )
                      )
                  )
                ORDER BY sml_r.id
                LIMIT 1
            ) lat_main ON TRUE
            LEFT JOIN nspr_recv_product_info npi_lat
                ON npi_lat.nspr_id = sp_nspr.id AND npi_lat.product_id = lat_main.main_product_id
            LEFT JOIN LATERAL (
                SELECT npi2.item_name, npi2.brand, npi2.category
                FROM nspr_recv_product_info npi2
                WHERE npi2.nspr_id = sp_nspr.id
                  AND npi2.product_id IS DISTINCT FROM sml_alt.product_id
                  AND (
                      SELECT COUNT(DISTINCT sml_cnt.product_id)
                      FROM stock_move_line sml_cnt
                      WHERE sml_cnt.picking_id = sp_nspr.id
                  ) = 1
                LIMIT 1
            ) npi_only ON TRUE
            ORDER BY sp_nspd.id, sml_alt.product_id, sml_alt.id
        ),
        base_data AS (

    -- =========================
    -- MAIN NSPR ROWS
    -- =========================
    SELECT
        (array_agg(rb.name ORDER BY sm.id))[1] AS csc,
        sp.name AS nspr_job_no,
        sp.scheduled_date AS receive_date,
        (array_agg(rpc.name ORDER BY sm.id))[1] AS customer_name,
        (array_agg(COALESCE(pt.name->>'en_US', pt.name::text) ORDER BY sm.id))[1] AS receive_item_name,
        (array_agg(pb.name ORDER BY sm.id))[1] AS brand,
        (array_agg(
            COALESCE(
                NULLIF(pp.standard_price ->> sp.company_id::text, '')::numeric,
                CASE
                    WHEN jsonb_typeof(pp.standard_price) = 'number'
                    THEN (pp.standard_price::text)::numeric
                    ELSE NULL
                END,
                0
            )
            ORDER BY sm.id
        ))[1] AS main_item_cost_price,
        (array_agg(pc.name ORDER BY sm.id))[1] AS category,
        ''::text AS alternate_replacement_item_name,
        0::numeric AS alternate_replacement_item_cost_price,
        COALESCE(SUM(
            CASE
                WHEN sm.state = 'done' THEN sm.quantity
                ELSE 0
            END
        ), 0) AS receive_qty,

        ser.serial_number,

        CASE
            WHEN COALESCE(dla.qty, 0) <> 0 THEN dla.qty
            ELSE COALESCE(dtot.total_qty, 0) - COALESCE(dla.qty, 0)
        END AS delivery_qty_raw,

        0::numeric AS alt_delivery_qty_raw,

        COALESCE(srq.sales_return_qty, 0) AS sales_return_qty,

        COALESCE(rtc.return_to_customer_qty, 0) AS return_to_customer_qty,

        spd.ld_scheduled_date AS delivery_date,
        (array_agg(rpr.name ORDER BY sm.id))[1] AS received_by,
        MAX(rprd.name) AS delivery_by,
        MAX(spd.ld_name) AS delivery_no,

        COALESCE(rtc.return_to_customer_origin, '') AS return_to_customer_origin,

        rtc.product_return_date,

        COALESCE(srr.sales_return_ref, '') AS sales_return_ref,

        srd.sales_return_date,

        (CURRENT_DATE - sp.scheduled_date::date) AS tat,
        MAX(sp.remark) AS remarks

    FROM filtered_nspr sp
    LEFT JOIN stock_move_line sm ON sm.picking_id = sp.id
    LEFT JOIN product_product pp ON pp.id = sm.product_id
    LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
    LEFT JOIN latest_delivery spd ON spd.ld_origin = sp.name
    LEFT JOIN delivery_line_agg dla
        ON dla.nspr_name = sp.name AND dla.product_id = pp.id
    LEFT JOIN delivery_totals_by_origin dtot ON dtot.nspr_name = sp.name
    LEFT JOIN serial_agg ser ON ser.picking_id = sp.id AND ser.product_id = pp.id
    LEFT JOIN sales_ret_qty srq ON srq.nsp_id = sp.id AND srq.product_id = pp.id
    LEFT JOIN sales_ret_ref srr ON srr.nsp_id = sp.id AND srr.product_id = pp.id
    LEFT JOIN sales_ret_date srd ON srd.nsp_id = sp.id AND srd.product_id = pp.id
    LEFT JOIN rtc_by_nspr_product rtc ON rtc.nsp_id = sp.id AND rtc.product_id = pp.id
    LEFT JOIN res_branch rb ON rb.id = sp.branch_id
    LEFT JOIN res_users rur ON rur.id = sp.create_uid
    LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
    LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
    LEFT JOIN product_brand pb ON pb.id = pt.brand_id
    LEFT JOIN product_category pc ON pc.id = pt.categ_id
    LEFT JOIN res_users rurd ON rurd.id = spd.ld_create_uid
    LEFT JOIN res_partner rprd ON rprd.id = rurd.partner_id

    GROUP BY sp.id, pp.id, sp.name, sp.scheduled_date,
             spd.ld_id, spd.ld_scheduled_date, spd.ld_name, spd.ld_create_uid,
             ser.serial_number, dla.qty, dtot.total_qty,
             srq.sales_return_qty, srr.sales_return_ref,
             srd.sales_return_date,
             rtc.return_to_customer_qty, rtc.return_to_customer_origin,
             rtc.product_return_date


    UNION ALL


    -- =========================
    -- ALTERNATE NSPD ROWS
    -- =========================
    SELECT
        (array_agg(rb.name ORDER BY sm.id))[1] AS csc,
        sp.origin AS nspr_job_no,
        sp_nspr.scheduled_date AS receive_date,
        (array_agg(rpc.name ORDER BY sm.id))[1] AS customer_name,
        COALESCE(MAX(arm.receive_item_name), '') AS receive_item_name,
        COALESCE(
            MAX(arm.receive_brand),
            (array_agg(pb.name ORDER BY sm.id))[1]
        ) AS brand,
        0::numeric AS main_item_cost_price,
        COALESCE(
            MAX(arm.receive_category),
            (array_agg(pc.name ORDER BY sm.id))[1]
        ) AS category,
        (array_agg(COALESCE(pt.name->>'en_US', pt.name::text) ORDER BY sm.id))[1] AS alternate_replacement_item_name,
        (array_agg(
            COALESCE(
                NULLIF(pp.standard_price ->> sp.company_id::text, '')::numeric,
                CASE
                    WHEN jsonb_typeof(pp.standard_price) = 'number'
                    THEN (pp.standard_price::text)::numeric
                    ELSE NULL
                END,
                0
            )
            ORDER BY sm.id
        ))[1] AS alternate_replacement_item_cost_price,

        0::numeric AS receive_qty,

        ser.serial_number,

        0::numeric AS delivery_qty_raw,

        COALESCE(nad.alt_delivery_qty_raw, 0) AS alt_delivery_qty_raw,

        0::numeric AS sales_return_qty,
        0::numeric AS return_to_customer_qty,

        sp.scheduled_date AS delivery_date,
        ''::text AS received_by,
        MAX(rpr.name) AS delivery_by,
        MAX(sp.name) AS delivery_no,
        ''::text AS return_to_customer_origin,
        NULL::timestamp AS product_return_date,
        ''::text AS sales_return_ref,
        NULL::date AS sales_return_date,
        (CURRENT_DATE - sp.scheduled_date::date) AS tat,
        MAX(sp.remark) AS remarks

    FROM filtered_nspd sp
    LEFT JOIN stock_picking sp_nspr ON sp_nspr.name = sp.origin
    LEFT JOIN stock_move_line sm ON sm.picking_id = sp.id
    LEFT JOIN product_product pp ON pp.id = sm.product_id
    LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
    LEFT JOIN serial_agg ser ON ser.picking_id = sp.id AND ser.product_id = pp.id
    LEFT JOIN nspd_alt_delivery nad ON nad.picking_id = sp.id AND nad.product_id = pp.id
    LEFT JOIN alt_recv_item_map arm ON arm.nspd_picking_id = sp.id AND arm.alt_product_id = pp.id
    LEFT JOIN res_branch rb ON rb.id = sp.branch_id
    LEFT JOIN res_users rur ON rur.id = sp.create_uid
    LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
    LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
    LEFT JOIN product_brand pb ON pb.id = pt.brand_id
    LEFT JOIN product_category pc ON pc.id = pt.categ_id

    GROUP BY sp.id, pp.id, sp.name, sp.origin, sp.scheduled_date, sp_nspr.id, sp_nspr.scheduled_date,
             ser.serial_number, nad.alt_delivery_qty_raw
),

tagged AS (
    SELECT
        bd.*,
        MAX(CASE WHEN COALESCE(bd.alt_delivery_qty_raw, 0) > 0 THEN 1 ELSE 0 END)
            OVER (PARTITION BY bd.nspr_job_no) AS has_alt_in_job
    FROM base_data bd
)

SELECT
    csc,
    nspr_job_no,
    receive_date,
    customer_name,
    receive_item_name,
    brand,
    main_item_cost_price,
    category,
    alternate_replacement_item_name,
    alternate_replacement_item_cost_price,
    receive_qty,
    serial_number,

    CASE
        WHEN has_alt_in_job = 1 THEN 0
        ELSE COALESCE(delivery_qty_raw, 0)
    END AS delivery_qty,

    CASE
        WHEN has_alt_in_job = 1 THEN COALESCE(alt_delivery_qty_raw, 0)
        ELSE 0
    END AS alt_delivery_qty,

    sales_return_qty,
    return_to_customer_qty,
    CASE
        WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_date
        WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_date
        ELSE NULL
    END AS delivery_date,
    received_by,
    CASE
        WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_by
        WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_by
        ELSE ''
    END AS delivery_by,
    CASE
        WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_no
        WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_no
        ELSE ''
    END AS delivery_no,
    return_to_customer_origin,
    product_return_date,
    sales_return_ref,
    sales_return_date,
    tat,
    remarks

FROM tagged

ORDER BY receive_date DESC NULLS LAST, nspr_job_no, customer_name;
            
            
            """
        .format(
            main_where_sql=main_where_sql,
            alt_where_sql=alt_where_sql,
        ))
        self._cr.execute(query, all_query_params)
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the selected filters.")
        report_name = 'NSPR Transaction MIS Report'
        filename = '%s' % (report_name)
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        wbf, workbook = self.add_workbook_format(workbook=workbook)
        worksheet = workbook.add_worksheet(report_name)

        worksheet.merge_range('E1:K1', 'NSPR Transaction MIS Report', wbf['header'])
        col = 0
        row = 5
        worksheet.set_column(col, col, 5)
        worksheet.set_column(col + 1, col + 1, 20)
        worksheet.set_column(col + 2, col + 2, 15)
        worksheet.set_column(col + 3, col + 3, 20)
        worksheet.set_column(col + 4, col + 4, 15)
        worksheet.set_column(col + 5, col + 5, 20)
        worksheet.set_column(col + 6, col + 6, 20)
        worksheet.set_column(col + 7, col + 7, 18)
        worksheet.set_column(col + 8, col + 8, 15)
        worksheet.set_column(col + 9, col + 9, 28)
        worksheet.set_column(col + 10, col + 10, 20)
        worksheet.set_column(col + 11, col + 11, 15)
        worksheet.set_column(col + 12, col + 12, 28)
        worksheet.set_column(col + 13, col + 13, 20)
        worksheet.set_column(col + 14, col + 14, 25)
        worksheet.set_column(col + 15, col + 15, 25)
        worksheet.set_column(col + 16, col + 16, 20)
        worksheet.set_column(col + 17, col + 17, 25)
        worksheet.set_column(col + 18, col + 18, 15)
        worksheet.set_column(col + 19, col + 19, 20)
        worksheet.set_column(col + 20, col + 20, 16)
        worksheet.set_column(col + 21, col + 21, 28)
        worksheet.set_column(col + 22, col + 22, 30)
        worksheet.set_column(col + 23, col + 23, 20)
        worksheet.set_column(col + 24, col + 24, 28)
        worksheet.set_column(col + 25, col + 25, 20)
        worksheet.set_column(col + 26, col + 26, 18)
        worksheet.set_column(col + 27, col + 27, 25)
        worksheet.write(row, col, "SL", wbf['header_orange'])
        worksheet.write(row, col + 1, "CSC Name", wbf['header_orange'])
        worksheet.write(row, col + 2, "NSPR Receive No", wbf['header_orange'])
        worksheet.write(row, col + 3, "Receive Date", wbf['header_orange'])
        worksheet.write(row, col + 4, "Customer Name", wbf['header_orange'])
        worksheet.write(row, col + 5, "Item Name", wbf['header_orange'])
        worksheet.write(row, col + 6, "Brand", wbf['header_orange'])
        worksheet.write(row, col + 7, "Main Item Cost Price", wbf['header_orange'])
        worksheet.write(row, col + 8, "Category", wbf['header_orange'])
        worksheet.write(row, col + 9, "Alternate Model Replacement Item Name", wbf['header_orange'])
        worksheet.write(row, col + 10, "Alternate Item Cost Price", wbf['header_orange'])
        worksheet.write(row, col + 11, "Received Quantity", wbf['header_orange'])
        worksheet.write(row, col + 12, "Serial Number", wbf['header_orange'])
        worksheet.write(row, col + 13, "Delivery quantity", wbf['header_orange'])
        worksheet.write(row, col + 14, "Alternate delivery qty", wbf['header_orange'])
        worksheet.write(row, col + 15, "Sales return qty", wbf['header_orange'])
        worksheet.write(row, col + 16, "Return to customer quantity", wbf['header_orange'])
        worksheet.write(row, col + 17, "Delivery date ", wbf['header_orange'])
        worksheet.write(row, col + 18, "Receive by", wbf['header_orange'])
        worksheet.write(row, col + 19, "Delivery By", wbf['header_orange'])
        worksheet.write(row, col + 20, "Delivery No", wbf['header_orange'])
        worksheet.write(row, col + 21, "Return to customer No", wbf['header_orange'])
        worksheet.write(row, col + 22, "Return to Customer date", wbf['header_orange'])
        worksheet.write(row, col + 23, "Sales return ref. No", wbf['header_orange'])
        worksheet.write(row, col + 24, "Sales return date", wbf['header_orange'])
        worksheet.write(row, col + 25, "TAT", wbf['header_orange'])
        worksheet.write(row, col + 26, "Remarks", wbf['header_orange'])

        # Helper function to safely write values
        def safe_write(val):
            if val is None:
                return ''
            elif isinstance(val, dict):
                if not val:
                    return ''
                return val.get('en_US') or val.get('name') or next(iter(val.values()), '') or ''
            elif isinstance(val, (list, tuple)):
                return ', '.join(str(x) for x in val) if val else ''
            else:
                return val

        a = 1
        datetime_format = workbook.add_format({'num_format': 'yyyy-mm-dd'})

        for value in result:
            row += 1
            worksheet.write(row, col, a)

            worksheet.write(row, col + 1, safe_write(value[0]))  # CSC Name
            worksheet.write(row, col + 2, safe_write(value[1]))  # NSPR Receive No
            worksheet.write(row, col + 3, safe_write(value[2]), datetime_format)  # Receive Date
            worksheet.write(row, col + 4, safe_write(value[3]))  # Customer Name
            worksheet.write(row, col + 5, safe_write(value[4]))  # Item Name
            worksheet.write(row, col + 6, safe_write(value[5]))  # Brand
            worksheet.write(row, col + 7, safe_write(value[6]))  # Main Item Cost Price
            worksheet.write(row, col + 8, safe_write(value[7]))  # Category
            worksheet.write(row, col + 9, safe_write(value[8]))  # Alternate Model Replacement Item Name
            worksheet.write(row, col + 10, safe_write(value[9]))  # Alternate Item Cost Price
            worksheet.write(row, col + 11, safe_write(value[10]))  # Received Quantity
            worksheet.write(row, col + 12, safe_write(value[11]))  # Serial Number
            worksheet.write(row, col + 13, safe_write(value[12]))  # Delivery quantity
            worksheet.write(row, col + 14, safe_write(value[13]))  # Alternate delivery qty
            worksheet.write(row, col + 15, safe_write(value[14]))  # Sales return qty
            worksheet.write(row, col + 16, safe_write(value[15]))  # Return to customer quantity
            worksheet.write(row, col + 17, safe_write(value[16]), datetime_format)  # Delivery date
            worksheet.write(row, col + 18, safe_write(value[17]))  # Receive by
            worksheet.write(row, col + 19, safe_write(value[18]))  # Delivery By
            worksheet.write(row, col + 20, safe_write(value[19]))  # Delivery No
            worksheet.write(row, col + 21, safe_write(value[20]))  # Return to customer No
            worksheet.write(row, col + 22, safe_write(value[21]), datetime_format)  # Product return date
            worksheet.write(row, col + 23, safe_write(value[22]))  # Sales return ref.
            worksheet.write(row, col + 24, safe_write(value[23]), datetime_format)  # Sales return date
            worksheet.write(row, col + 25, safe_write(value[24]))  # TAT
            worksheet.write(row, col + 26, safe_write(value[25]))  # Remarks

            a += 1
        # a = 1
        # for value in result:
        #     row += 1
        #     worksheet.write(row, col, a)
        #     for i, v in enumerate(value[1:], 1):
        #         # If v is a dict, write its 'name' key if present, else str(v)
        #         if isinstance(v, dict):
        #             v = v.get('name', str(v))
        #         worksheet.write(row, col + i, v)
        #     a += 1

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



# """
#  WITH filtered_nspr AS (
#             SELECT sp.*
#             FROM stock_picking sp
#             WHERE {main_where_sql}
#         ),
#         filtered_nspd AS (
#             SELECT sp.*
#             FROM stock_picking sp
#             WHERE {alt_where_sql}
#               AND sp.origin IS NOT NULL
#               AND sp.state = 'done'
#         ),
#         delivery_line_agg AS (
#             SELECT
#                 sp_del.origin AS nspr_name,
#                 smv.product_id,
#                 SUM(smv.quantity)::numeric AS qty
#             FROM stock_move_line smv
#             INNER JOIN stock_picking sp_del ON sp_del.id = smv.picking_id
#             WHERE sp_del.origin IN (SELECT fn.name FROM filtered_nspr fn)
#               AND COALESCE(sp_del.non_serial_delivery, false)
#               AND NOT COALESCE(sp_del.nspr_return_from_parent, false)
#               AND sp_del.state = 'done'
#               AND smv.state = 'done'
#             GROUP BY sp_del.origin, smv.product_id
#         ),
#         delivery_totals_by_origin AS (
#             SELECT d.nspr_name, SUM(d.qty)::numeric AS total_qty
#             FROM delivery_line_agg d
#             GROUP BY d.nspr_name
#         ),
#         serial_agg AS (
#             SELECT
#                 smv.picking_id,
#                 smv.product_id,
#                 string_agg(DISTINCT sl.name::text, ', ' ORDER BY sl.name::text) AS serial_number
#             FROM stock_move_line sml
#             INNER JOIN stock_move smv ON smv.id = sml.move_id
#             INNER JOIN stock_lot sl ON sl.id = sml.lot_id
#             WHERE sml.lot_id IS NOT NULL
#               AND sml.state = 'done'
#               AND smv.picking_id IN (
#                   SELECT id FROM filtered_nspr
#                   UNION
#                   SELECT id FROM filtered_nspd
#               )
#             GROUP BY smv.picking_id, smv.product_id
#         ),
#         sales_ret_qty AS (
#             SELECT
#                 nsr.nsp_id,
#                 nsrl.product AS product_id,
#                 SUM(COALESCE(nsrl.done, nsrl.demand, 0))::numeric AS sales_return_qty
#             FROM nsp_sales_return_lines nsrl
#             INNER JOIN nsp_sales_return nsr ON nsr.id = nsrl.nsp_sales_return_id
#             WHERE nsr.nsp_id IN (SELECT id FROM filtered_nspr)
#               AND nsr.state IN ('approved', 'submit_for_approval')
#             GROUP BY nsr.nsp_id, nsrl.product
#         ),
#         sales_ret_ref AS (
#             SELECT
#                 sr.nsp_id,
#                 sr.product_id,
#                 string_agg(sr.name, ', ' ORDER BY sr.min_id) AS sales_return_ref
#             FROM (
#                 SELECT
#                     nsr2.nsp_id,
#                     nsrl2.product AS product_id,
#                     nsr2.name,
#                     MIN(nsr2.id) AS min_id
#                 FROM nsp_sales_return nsr2
#                 INNER JOIN nsp_sales_return_lines nsrl2
#                     ON nsrl2.nsp_sales_return_id = nsr2.id
#                 WHERE nsr2.nsp_id IN (SELECT id FROM filtered_nspr)
#                   AND nsr2.state IN ('approved', 'submit_for_approval')
#                 GROUP BY nsr2.nsp_id, nsrl2.product, nsr2.name
#             ) sr
#             GROUP BY sr.nsp_id, sr.product_id
#         ),
#         rtc_line_agg AS (
#             SELECT
#                 spo.origin AS rtc_origin,
#                 smo.product_id,
#                 SUM(smo.quantity)::numeric AS qty
#             FROM stock_move_line smo
#             INNER JOIN stock_picking spo ON spo.id = smo.picking_id
#             WHERE COALESCE(spo.nspr_return_from_parent, false)
#               AND spo.state = 'done'
#               AND smo.state = 'done'
#               AND EXISTS (
#                   SELECT 1
#                   FROM filtered_nspr fn
#                   WHERE spo.origin ILIKE 'Return of ' || fn.name
#               )
#             GROUP BY spo.origin, smo.product_id
#         ),
#         rtc_by_nspr_product AS (
#             SELECT
#                 fn.id AS nsp_id,
#                 r.product_id,
#                 SUM(r.qty)::numeric AS return_to_customer_qty,
#                 string_agg(DISTINCT r.rtc_origin::text, ', ' ORDER BY r.rtc_origin::text)
#                     AS return_to_customer_origin
#             FROM rtc_line_agg r
#             INNER JOIN filtered_nspr fn ON (r.rtc_origin ILIKE 'Return of ' || fn.name)
#             GROUP BY fn.id, r.product_id
#         ),
#         latest_delivery AS (
#             SELECT DISTINCT ON (d.origin)
#                 d.origin AS ld_origin,
#                 d.id AS ld_id,
#                 d.scheduled_date AS ld_scheduled_date,
#                 d.name AS ld_name,
#                 d.create_uid AS ld_create_uid
#             FROM stock_picking d
#             WHERE d.origin IN (
#                 SELECT name FROM filtered_nspr
#                 UNION
#                 SELECT name FROM filtered_nspd
#             )
#               AND COALESCE(d.non_serial_delivery, false)
#               AND NOT COALESCE(d.nspr_return_from_parent, false)
#               AND d.state = 'done'
#             ORDER BY d.origin, d.id DESC
#         ),
#         nspd_alt_delivery AS (
#             SELECT
#                 smv.picking_id,
#                 smv.product_id,
#                 SUM(smv.quantity)::numeric AS alt_delivery_qty_raw
#             FROM stock_move_line smv
#             WHERE smv.state = 'done'
#               AND smv.picking_id IN (SELECT id FROM filtered_nspd)
#             GROUP BY smv.picking_id, smv.product_id
#         ),
#         base_data AS (
#
#     -- =========================
#     -- MAIN NSPR ROWS
#     -- =========================
#     SELECT
#         (array_agg(rb.name ORDER BY sm.id))[1] AS csc,
#         sp.name AS nspr_job_no,
#         sp.scheduled_date AS receive_date,
#         (array_agg(rpc.name ORDER BY sm.id))[1] AS customer_name,
#         (array_agg(COALESCE(pt.name->>'en_US', pt.name::text) ORDER BY sm.id))[1] AS receive_item_name,
#         (array_agg(pb.name ORDER BY sm.id))[1] AS brand,
#         (array_agg(
#             COALESCE(
#                 NULLIF(pp.standard_price ->> sp.company_id::text, '')::numeric,
#                 CASE
#                     WHEN jsonb_typeof(pp.standard_price) = 'number'
#                     THEN (pp.standard_price::text)::numeric
#                     ELSE NULL
#                 END,
#                 0
#             )
#             ORDER BY sm.id
#         ))[1] AS main_item_cost_price,
#         (array_agg(pc.name ORDER BY sm.id))[1] AS category,
#         ''::text AS alternate_replacement_item_name,
#         0::numeric AS alternate_replacement_item_cost_price,
#         COALESCE(SUM(
#             CASE
#                 WHEN sm.state = 'done' THEN sm.quantity
#                 ELSE 0
#             END
#         ), 0) AS receive_qty,
#
#         ser.serial_number,
#
#         CASE
#             WHEN COALESCE(dla.qty, 0) <> 0 THEN dla.qty
#             ELSE COALESCE(dtot.total_qty, 0) - COALESCE(dla.qty, 0)
#         END AS delivery_qty_raw,
#
#         0::numeric AS alt_delivery_qty_raw,
#
#         COALESCE(srq.sales_return_qty, 0) AS sales_return_qty,
#
#         COALESCE(rtc.return_to_customer_qty, 0) AS return_to_customer_qty,
#
#         spd.ld_scheduled_date AS delivery_date,
#         (array_agg(rpr.name ORDER BY sm.id))[1] AS received_by,
#         MAX(rprd.name) AS delivery_by,
#         MAX(spd.ld_name) AS delivery_no,
#
#         COALESCE(rtc.return_to_customer_origin, '') AS return_to_customer_origin,
#
#         COALESCE(srr.sales_return_ref, '') AS sales_return_ref,
#
#         (CURRENT_DATE - sp.scheduled_date::date) AS tat,
#         MAX(sp.remark) AS remarks
#
#     FROM filtered_nspr sp
#     LEFT JOIN stock_move_line sm ON sm.picking_id = sp.id
#     LEFT JOIN product_product pp ON pp.id = sm.product_id
#     LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
#     LEFT JOIN latest_delivery spd ON spd.ld_origin = sp.name
#     LEFT JOIN delivery_line_agg dla
#         ON dla.nspr_name = sp.name AND dla.product_id = pp.id
#     LEFT JOIN delivery_totals_by_origin dtot ON dtot.nspr_name = sp.name
#     LEFT JOIN serial_agg ser ON ser.picking_id = sp.id AND ser.product_id = pp.id
#     LEFT JOIN sales_ret_qty srq ON srq.nsp_id = sp.id AND srq.product_id = pp.id
#     LEFT JOIN sales_ret_ref srr ON srr.nsp_id = sp.id AND srr.product_id = pp.id
#     LEFT JOIN rtc_by_nspr_product rtc ON rtc.nsp_id = sp.id AND rtc.product_id = pp.id
#     LEFT JOIN res_branch rb ON rb.id = sp.branch_id
#     LEFT JOIN res_users rur ON rur.id = sp.create_uid
#     LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
#     LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
#     LEFT JOIN product_brand pb ON pb.id = pt.brand_id
#     LEFT JOIN product_category pc ON pc.id = pt.categ_id
#     LEFT JOIN res_users rurd ON rurd.id = spd.ld_create_uid
#     LEFT JOIN res_partner rprd ON rprd.id = rurd.partner_id
#
#     GROUP BY sp.id, pp.id, sp.name, sp.scheduled_date,
#              spd.ld_id, spd.ld_scheduled_date, spd.ld_name, spd.ld_create_uid,
#              ser.serial_number, dla.qty, dtot.total_qty,
#              srq.sales_return_qty, srr.sales_return_ref,
#              rtc.return_to_customer_qty, rtc.return_to_customer_origin
#
#
#     UNION ALL
#
#
#     -- =========================
#     -- ALTERNATE NSPD ROWS
#     -- =========================
#     SELECT
#         (array_agg(rb.name ORDER BY sm.id))[1] AS csc,
#         sp.origin AS nspr_job_no,
#         sp_nspr.scheduled_date AS receive_date,
#         (array_agg(rpc.name ORDER BY sm.id))[1] AS customer_name,
#         ''::text AS receive_item_name,
#         (array_agg(pb.name ORDER BY sm.id))[1] AS brand,
#         0::numeric AS main_item_cost_price,
#         (array_agg(pc.name ORDER BY sm.id))[1] AS category,
#         (array_agg(COALESCE(pt.name->>'en_US', pt.name::text) ORDER BY sm.id))[1] AS alternate_replacement_item_name,
#         (array_agg(
#             COALESCE(
#                 NULLIF(pp.standard_price ->> sp.company_id::text, '')::numeric,
#                 CASE
#                     WHEN jsonb_typeof(pp.standard_price) = 'number'
#                     THEN (pp.standard_price::text)::numeric
#                     ELSE NULL
#                 END,
#                 0
#             )
#             ORDER BY sm.id
#         ))[1] AS alternate_replacement_item_cost_price,
#
#         0::numeric AS receive_qty,
#
#         ser.serial_number,
#
#         0::numeric AS delivery_qty_raw,
#
#         COALESCE(nad.alt_delivery_qty_raw, 0) AS alt_delivery_qty_raw,
#
#         0::numeric AS sales_return_qty,
#         0::numeric AS return_to_customer_qty,
#
#         sp.scheduled_date AS delivery_date,
#         ''::text AS received_by,
#         MAX(rpr.name) AS delivery_by,
#         MAX(sp.name) AS delivery_no,
#         ''::text AS return_to_customer_origin,
#         ''::text AS sales_return_ref,
#         (CURRENT_DATE - sp.scheduled_date::date) AS tat,
#         MAX(sp.remark) AS remarks
#
#     FROM filtered_nspd sp
#     LEFT JOIN stock_picking sp_nspr ON sp_nspr.name = sp.origin
#     LEFT JOIN stock_move_line sm ON sm.picking_id = sp.id
#     LEFT JOIN product_product pp ON pp.id = sm.product_id
#     LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
#     LEFT JOIN serial_agg ser ON ser.picking_id = sp.id AND ser.product_id = pp.id
#     LEFT JOIN nspd_alt_delivery nad ON nad.picking_id = sp.id AND nad.product_id = pp.id
#     LEFT JOIN res_branch rb ON rb.id = sp.branch_id
#     LEFT JOIN res_users rur ON rur.id = sp.create_uid
#     LEFT JOIN res_partner rpr ON rpr.id = rur.partner_id
#     LEFT JOIN res_partner rpc ON rpc.id = sp.partner_id
#     LEFT JOIN product_brand pb ON pb.id = pt.brand_id
#     LEFT JOIN product_category pc ON pc.id = pt.categ_id
#
#     GROUP BY sp.id, pp.id, sp.name, sp.origin, sp.scheduled_date, sp_nspr.scheduled_date,
#              ser.serial_number, nad.alt_delivery_qty_raw
# ),
#
# tagged AS (
#     SELECT
#         bd.*,
#         MAX(CASE WHEN COALESCE(bd.alt_delivery_qty_raw, 0) > 0 THEN 1 ELSE 0 END)
#             OVER (PARTITION BY bd.nspr_job_no) AS has_alt_in_job
#     FROM base_data bd
# )
#
# SELECT
#     csc,
#     nspr_job_no,
#     receive_date,
#     customer_name,
#     receive_item_name,
#     brand,
#     main_item_cost_price,
#     category,
#     alternate_replacement_item_name,
#     alternate_replacement_item_cost_price,
#     receive_qty,
#     serial_number,
#
#     CASE
#         WHEN has_alt_in_job = 1 THEN 0
#         ELSE COALESCE(delivery_qty_raw, 0)
#     END AS delivery_qty,
#
#     CASE
#         WHEN has_alt_in_job = 1 THEN COALESCE(alt_delivery_qty_raw, 0)
#         ELSE 0
#     END AS alt_delivery_qty,
#
#     sales_return_qty,
#     return_to_customer_qty,
#     CASE
#         WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_date
#         WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_date
#         ELSE NULL
#     END AS delivery_date,
#     received_by,
#     CASE
#         WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_by
#         WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_by
#         ELSE ''
#     END AS delivery_by,
#     CASE
#         WHEN has_alt_in_job = 1 AND COALESCE(alt_delivery_qty_raw, 0) > 0 THEN delivery_no
#         WHEN has_alt_in_job <> 1 AND COALESCE(delivery_qty_raw, 0) > 0 THEN delivery_no
#         ELSE ''
#     END AS delivery_no,
#     return_to_customer_origin,
#     sales_return_ref,
#     tat,
#     remarks
#
# FROM tagged
#
# ORDER BY receive_date DESC NULLS LAST, nspr_job_no, customer_name;
# """