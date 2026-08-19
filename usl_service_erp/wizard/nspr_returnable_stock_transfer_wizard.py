# -*- coding: utf-8 -*-
from odoo import models, fields
from io import BytesIO
import xlsxwriter
import base64
import datetime
import re
from odoo.exceptions import UserError


class NsprReturnableStockTransferWizard(models.TransientModel):
    _name = "nspr.returnable.stock.transfer.wizard"
    _description = "NSPR Returnable Stock Transfer Wizard"

    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    branch_id = fields.Many2one(
        'res.branch',
        domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)]
    )
    company_id = fields.Many2one(
        'res.company',
        default=lambda self: self.env.company.id
    )
    department_id = fields.Many2one('operating.unit', string="Department")
    nspr_no = fields.Many2many(
        'nspr.parts.transfer',
        string="NSPR No.",
        domain="["
               "('picking_id.non_serial_custom', '=', True),"
               "('picking_id.name', 'ilike', '%NSPR%')]"
    )

    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def _check_report_dates(self):
        if self.start_date > self.end_date:
            raise UserError("Start date must be less than end date.")

    def _picking_date_expr(self, alias='sp'):
        return (
            f"COALESCE("
            f"CASE WHEN {alias}.state = 'done' THEN {alias}.date_done "
            f"ELSE {alias}.scheduled_date END, "
            f"{alias}.scheduled_date, {alias}.date_done)::DATE"
        )

    def _append_date_filter(self, where_clause, params, alias='sp'):
        date_expr = self._picking_date_expr(alias)
        if self.start_date and self.end_date:
            where_clause += f" AND {date_expr} BETWEEN %s AND %s"
            params.extend([self.start_date, self.end_date])
        elif self.start_date:
            where_clause += f" AND {date_expr} >= %s"
            params.append(self.start_date)
        elif self.end_date:
            where_clause += f" AND {date_expr} <= %s"
            params.append(self.end_date)
        return where_clause, params

    def _get_receive_by_map(self, picking_ids):
        receive_by_map = {}
        if not picking_ids:
            return receive_by_map
        report_pickings = self.env['stock.picking'].sudo().browse(list(picking_ids))
        messages = self.env['mail.message'].sudo().search([
            ('model', '=', 'stock.picking'),
            ('res_id', 'in', list(picking_ids)),
            ('tracking_value_ids', '!=', False),
        ], order='create_date desc, id desc')
        for msg in messages:
            pid = msg.res_id
            if pid in receive_by_map:
                continue
            is_done_tracking = False
            for track in msg.tracking_value_ids:
                field_name = (getattr(track, 'field', '') or '').lower()
                field_desc = (getattr(track, 'field_desc', '') or '').lower()
                new_value = (
                    getattr(track, 'new_value_char', False)
                    or getattr(track, 'new_value_text', False)
                    or ''
                ).strip().lower()
                if (
                    (
                        field_name == 'state'
                        or field_desc == 'status'
                        or field_desc == 'state'
                    )
                    and new_value in ('done', 'validated', 'validation')
                ):
                    is_done_tracking = True
                    break
            if is_done_tracking:
                receive_by_map[pid] = (
                    msg.create_uid.name
                    or msg.author_id.name
                    or msg.write_uid.name
                    or ''
                )

        fallback_messages = self.env['mail.message'].sudo().search([
            ('model', '=', 'stock.picking'),
            ('res_id', 'in', list(picking_ids)),
        ], order='create_date desc, id desc')
        for msg in fallback_messages:
            pid = msg.res_id
            if pid in receive_by_map:
                continue
            receive_by_map[pid] = (
                msg.create_uid.name
                or msg.author_id.name
                or msg.write_uid.name
                or ''
            )

        for picking in report_pickings:
            if picking.id not in receive_by_map:
                receive_by_map[picking.id] = picking.write_uid.name or ''
        return receive_by_map

    def _return_excel_download_action(self, file_bytes, filename):
        self.write({
            'datas': base64.encodebytes(file_bytes),
            'datas_fname': filename,
        })
        return {
            'type': 'ir.actions.act_url',
            'url': (
                f'/web/content/?model={self._name}&id={self.id}'
                f'&field=datas&download=true&filename={filename}'
            ),
            'target': 'self',
        }

    def _html_to_text(self, value):
        if not value:
            return ''
        text = re.sub(r'<[^>]+>', '', value)
        return text.replace('&nbsp;', ' ').replace('&amp;', '&').strip()

    def print_excel_report(self):
        self._check_report_dates()

        # ------------------------
        # SQL CONDITIONS
        # ------------------------
        # Returnable transfers usually use internal sequence names (e.g. WH/INT/...), not NSPR/...
        # so we must not require "NSPR" in sp.name here (that matched only source NSPR pickings).
        date_expr = (
            "COALESCE("
            "CASE WHEN sp.state = 'done' THEN sp.date_done ELSE sp.scheduled_date END,"
            "sp.scheduled_date, sp.date_done)::DATE"
        )
        where_clause = "WHERE 1=1"
        params = []

        if self.start_date and self.end_date:
            where_clause += f" AND {date_expr} BETWEEN %s AND %s"
            params.extend([self.start_date, self.end_date])
        elif self.start_date:
            where_clause += f" AND {date_expr} >= %s"
            params.append(self.start_date)
        elif self.end_date:
            where_clause += f" AND {date_expr} <= %s"
            params.append(self.end_date)

        if self.branch_id:
            where_clause += " AND sp.branch_id = %s"
            params.append(self.branch_id.id)

        if self.company_id:
            where_clause += " AND sp.company_id = %s"
            params.append(self.company_id.id)

        if self.department_id:
            where_clause += " AND sp.operating_unit_id = %s"
            params.append(self.department_id.id)

        # Include returnable spare-parts transfers (done and non-done); omit cancelled.
        where_clause += (
            " AND sp.nspr_spare_parts_transfer IS TRUE"
            " AND sp.state != 'cancel'"
            " AND sm.id IS NOT NULL"
            " AND sm.nspr_no_id IS NOT NULL"
            " AND sm.state IS DISTINCT FROM 'cancel'"
        )

        nspr_no_f = self.env['stock.picking']._fields['nspr_no']
        npt_rel = nspr_no_f.relation
        npt_col_sp = nspr_no_f.column1
        npt_col_npt = nspr_no_f.column2

        if self.nspr_no:
            where_clause += " AND sm.nspr_no_id IN %s"
            params.append(tuple(self.nspr_no.ids))

        fallback_where_clause = "WHERE 1=1"
        fallback_params = []
        if self.start_date and self.end_date:
            fallback_where_clause += f" AND {date_expr} BETWEEN %s AND %s"
            fallback_params.extend([self.start_date, self.end_date])
        elif self.start_date:
            fallback_where_clause += f" AND {date_expr} >= %s"
            fallback_params.append(self.start_date)
        elif self.end_date:
            fallback_where_clause += f" AND {date_expr} <= %s"
            fallback_params.append(self.end_date)
        if self.branch_id:
            fallback_where_clause += " AND sp.branch_id = %s"
            fallback_params.append(self.branch_id.id)
        if self.company_id:
            fallback_where_clause += " AND sp.company_id = %s"
            fallback_params.append(self.company_id.id)
        if self.department_id:
            fallback_where_clause += " AND sp.operating_unit_id = %s"
            fallback_params.append(self.department_id.id)
        fallback_where_clause += (
            " AND sp.nspr_spare_parts_transfer IS TRUE"
            " AND sp.state != 'cancel'"
        )
        if self.nspr_no:
            fallback_where_clause += f" AND rel_npt.{npt_col_npt} IN %s"
            fallback_params.append(tuple(self.nspr_no.ids))

        # Same scope for orphan NSPR pickings (missing_nspr CTE), second batch of %s.
        missing_nspr_extra_where = ""
        missing_nspr_params = []
        if self.start_date and self.end_date:
            missing_nspr_extra_where += f" AND {date_expr} BETWEEN %s AND %s"
            missing_nspr_params.extend([self.start_date, self.end_date])
        elif self.start_date:
            missing_nspr_extra_where += f" AND {date_expr} >= %s"
            missing_nspr_params.append(self.start_date)
        elif self.end_date:
            missing_nspr_extra_where += f" AND {date_expr} <= %s"
            missing_nspr_params.append(self.end_date)
        if self.branch_id:
            missing_nspr_extra_where += " AND sp.branch_id = %s"
            missing_nspr_params.append(self.branch_id.id)
        if self.company_id:
            missing_nspr_extra_where += " AND sp.company_id = %s"
            missing_nspr_params.append(self.company_id.id)
        if self.department_id:
            missing_nspr_extra_where += " AND sp.operating_unit_id = %s"
            missing_nspr_params.append(self.department_id.id)
        if self.nspr_no:
            missing_nspr_extra_where += (
                " AND ("
                "EXISTS ("
                "SELECT 1 FROM stock_move sm_nspr_f "
                "WHERE sm_nspr_f.picking_id = sp.id "
                "AND sm_nspr_f.nspr_no_id IN %s)"
                " OR EXISTS ("
                "SELECT 1 FROM nspr_parts_transfer npt_nspr_f "
                "WHERE npt_nspr_f.picking_id = sp.id "
                "AND npt_nspr_f.id IN %s)"
                ")"
            )
            missing_nspr_params.append(tuple(self.nspr_no.ids))
            missing_nspr_params.append(tuple(self.nspr_no.ids))

        # Per-move NSPR is preferred; a separate fallback CTE covers older/manual transfers.
        from_clause = f"""
            FROM stock_picking sp
            LEFT JOIN stock_move sm ON sm.picking_id = sp.id
            LEFT JOIN nspr_parts_transfer npt_move ON npt_move.id = sm.nspr_no_id
            LEFT JOIN product_product pp ON pp.id = sm.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN stock_move_line sml ON sml.move_id = sm.id
            LEFT JOIN stock_lot lot ON lot.id = sml.lot_id
            LEFT JOIN res_branch rb ON rb.id = sp.branch_id
            LEFT JOIN operating_unit ou ON ou.id = sp.operating_unit_id
            LEFT JOIN stock_location sls ON sls.id = sp.location_id
            LEFT JOIN stock_location sld ON sld.id = sp.location_dest_id
            LEFT JOIN product_brand pb ON pb.id = pt.brand_id
            LEFT JOIN product_model pm ON pm.id = pt.product_model_id
            LEFT JOIN product_part_number ppn ON ppn.id = pt.part_number_id
        """

        # ------------------------
        # FINAL QUERY
        # ------------------------
        def reference_name_subquery(nspr_id_expr):
            return (
                f"(SELECT sp_ref.name FROM stock_picking sp_ref "
                f"INNER JOIN {npt_rel} ref_m2m ON ref_m2m.{npt_col_sp} = sp_ref.id "
                f"WHERE sp_ref.nspr_spare_parts_transfer IS TRUE "
                f"AND sp_ref.state != 'cancel' "
                f"AND ref_m2m.{npt_col_npt} = {nspr_id_expr} "
                f"ORDER BY sp_ref.id DESC LIMIT 1)"
            )

        ref_name_subq = reference_name_subquery("npt_move.id")
        fallback_ref_name_subq = reference_name_subquery("npt_pick.id")
        missing_ref_name_subq = reference_name_subquery("COALESCE(npt_move.id, npt_source.id)")
        query = f"""
        WITH line_data AS (
            SELECT
                rb.name AS csc_name,
                {ref_name_subq} AS reference_name,
                ou.name AS department,
                sp.scheduled_date AS transfer_date,
                sp.date_done AS rma_receive_date,
                CASE
                    WHEN sp.state = 'done' THEN sld.complete_name
                    ELSE sls.complete_name
                END AS current_position,
                COALESCE(npt_move.picking_name, sp.name) AS nspr_number,
                ppn.name AS item_code,
                pt.name->>'en_US' AS item_name,
                pb.name AS brand,
                pm.name AS model,
                COALESCE(sml.quantity, sm.product_uom_qty, 0) AS qty,
                lot.name AS lot_name,
                sp.id AS picking_id,
                npt_move.id AS nspr_transfer_id,
                sm.id AS move_id,
                CASE
                    WHEN sp.nspr_spare_parts_transfer = TRUE AND sp.state = 'done'
                        THEN 'Transferred'
                    ELSE 'Receive Pending'
                END AS transfer_status,
                pp.id AS product_id
                {from_clause}
                {where_clause}
        ),
        fallback_line_data AS (
            SELECT
                rb.name AS csc_name,
                {fallback_ref_name_subq} AS reference_name,
                ou.name AS department,
                sp.scheduled_date AS transfer_date,
                sp.date_done AS rma_receive_date,
                CASE
                    WHEN sp.state = 'done' THEN sld.complete_name
                    ELSE sls.complete_name
                END AS current_position,
                COALESCE(npt_pick.picking_name, sp_source.name) AS nspr_number,
                ppn.name AS item_code,
                pt.name->>'en_US' AS item_name,
                pb.name AS brand,
                pm.name AS model,
                COALESCE(sml.quantity, sm_source.product_uom_qty, 0) AS qty,
                lot.name AS lot_name,
                sp.id AS picking_id,
                npt_pick.id AS nspr_transfer_id,
                sm_source.id AS move_id,
                CASE
                    WHEN sp.nspr_spare_parts_transfer = TRUE AND sp.state = 'done'
                        THEN 'Transferred'
                    ELSE 'Receive Pending'
                END AS transfer_status,
                pp.id AS product_id
            FROM stock_picking sp
            INNER JOIN {npt_rel} rel_npt ON rel_npt.{npt_col_sp} = sp.id
            INNER JOIN nspr_parts_transfer npt_pick ON npt_pick.id = rel_npt.{npt_col_npt}
            INNER JOIN stock_picking sp_source ON sp_source.id = npt_pick.picking_id
            INNER JOIN stock_move sm_source ON sm_source.picking_id = sp_source.id
                AND sm_source.state IS DISTINCT FROM 'cancel'
            LEFT JOIN product_product pp ON pp.id = sm_source.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN stock_move_line sml ON sml.move_id = sm_source.id
            LEFT JOIN stock_lot lot ON lot.id = sml.lot_id
            LEFT JOIN res_branch rb ON rb.id = sp.branch_id
            LEFT JOIN operating_unit ou ON ou.id = sp.operating_unit_id
            LEFT JOIN stock_location sls ON sls.id = sp.location_id
            LEFT JOIN stock_location sld ON sld.id = sp.location_dest_id
            LEFT JOIN product_brand pb ON pb.id = pt.brand_id
            LEFT JOIN product_model pm ON pm.id = pt.product_model_id
            LEFT JOIN product_part_number ppn ON ppn.id = pt.part_number_id
            {fallback_where_clause}
            AND NOT EXISTS (
                SELECT 1
                FROM stock_move sm_link
                WHERE sm_link.picking_id = sp.id
                AND sm_link.nspr_no_id = rel_npt.{npt_col_npt}
                AND sm_link.state IS DISTINCT FROM 'cancel'
            )
        ),
        all_line_data AS (
            SELECT * FROM line_data
            UNION ALL
            SELECT * FROM fallback_line_data
        ),
        grouped AS (
            SELECT
                MAX(ld.csc_name) AS csc_name,
                MAX(ld.reference_name) AS reference_name,
                MAX(ld.department) AS department,
                MAX(ld.transfer_date) AS transfer_date,
                MAX(ld.rma_receive_date) AS rma_receive_date,
                MAX(ld.current_position) AS current_position,
                MAX(ld.nspr_number) AS nspr_number,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.item_code::text), ''), ' | ')
                    AS item_code,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.item_name::text), ''), ' | ')
                    AS item_name,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.brand::text), ''), ' | ')
                    AS brand,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.model::text), ''), ' | ')
                    AS model,
                SUM(ld.qty) AS qty,
                STRING_AGG(DISTINCT ld.lot_name, ', ')
                    FILTER (
                        WHERE ld.lot_name IS NOT NULL
                        AND BTRIM(ld.lot_name) != ''
                    ) AS serial_number,
                MAX(ld.picking_id) AS picking_id,
                MAX(ld.nspr_transfer_id) AS nspr_transfer_id,
                MAX(ld.transfer_status) AS transfer_status
            FROM all_line_data ld
            GROUP BY ld.picking_id,
                COALESCE('nspr:' || ld.nspr_transfer_id::text, 'move:' || ld.move_id::text),
                COALESCE('product:' || ld.product_id::text, 'move:' || ld.move_id::text)
        ),
        main_data AS (
            SELECT
                ROW_NUMBER() OVER (
                    ORDER BY g.transfer_date NULLS LAST,
                             g.picking_id,
                             g.nspr_number NULLS LAST
                ) AS sl,
                g.csc_name,
                g.reference_name,
                g.department,
                g.transfer_date,
                g.rma_receive_date,
                g.current_position,
                g.nspr_number,
                g.item_code,
                g.item_name,
                g.brand,
                g.model,
                g.qty,
                g.serial_number,
                g.picking_id,
                g.nspr_transfer_id,
                g.transfer_status
            FROM grouped g
        ),

        missing_nspr AS (
            SELECT sp.*
            FROM stock_picking sp
            WHERE 
                sp.name ILIKE '%%NSPR%%'
                AND sp.state = 'done'
                AND NOT EXISTS (
                    SELECT 1 
                    FROM all_line_data ld
                    WHERE ld.nspr_number = sp.name
                )
                {missing_nspr_extra_where}
        ),
        missing_line_data AS (
            SELECT
                rb.name AS csc_name,
                {missing_ref_name_subq} AS reference_name,
                ou.name AS department,
                sp.scheduled_date AS transfer_date,
                sp.date_done AS rma_receive_date,
                CASE
                    WHEN sp.state = 'done' THEN sld.complete_name
                    ELSE sls.complete_name
                END AS current_position,
                COALESCE(npt_move.picking_name, npt_source.picking_name, sp.name) AS nspr_number,
                ppn.name AS item_code,
                pt.name->>'en_US' AS item_name,
                pb.name AS brand,
                pm.name AS model,
                COALESCE(sml.quantity, sm.product_uom_qty, 0) AS qty,
                lot.name AS lot_name,
                sp.id AS picking_id,
                COALESCE(npt_move.id, npt_source.id) AS nspr_transfer_id,
                sm.id AS move_id,
                'Pending' AS transfer_status,
                pp.id AS product_id
            FROM missing_nspr sp
            LEFT JOIN nspr_parts_transfer npt_source ON npt_source.picking_id = sp.id
            LEFT JOIN stock_move sm ON sm.picking_id = sp.id
            LEFT JOIN nspr_parts_transfer npt_move ON npt_move.id = sm.nspr_no_id
            LEFT JOIN product_product pp ON pp.id = sm.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN stock_move_line sml ON sml.move_id = sm.id
            LEFT JOIN stock_lot lot ON lot.id = sml.lot_id
            LEFT JOIN res_branch rb ON rb.id = sp.branch_id
            LEFT JOIN operating_unit ou ON ou.id = sp.operating_unit_id
            LEFT JOIN stock_location sls ON sls.id = sp.location_id
            LEFT JOIN stock_location sld ON sld.id = sp.location_dest_id
            LEFT JOIN product_brand pb ON pb.id = pt.brand_id
            LEFT JOIN product_model pm ON pm.id = pt.product_model_id
            LEFT JOIN product_part_number ppn ON ppn.id = pt.part_number_id
        ),
        missing_grouped AS (
            SELECT
                MAX(ld.csc_name) AS csc_name,
                MAX(ld.reference_name) AS reference_name,
                MAX(ld.department) AS department,
                MAX(ld.transfer_date) AS transfer_date,
                MAX(ld.rma_receive_date) AS rma_receive_date,
                MAX(ld.current_position) AS current_position,
                MAX(ld.nspr_number) AS nspr_number,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.item_code::text), ''), ' | ')
                    AS item_code,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.item_name::text), ''), ' | ')
                    AS item_name,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.brand::text), ''), ' | ')
                    AS brand,
                STRING_AGG(DISTINCT NULLIF(BTRIM(ld.model::text), ''), ' | ')
                    AS model,
                SUM(ld.qty) AS qty,
                STRING_AGG(DISTINCT ld.lot_name, ', ')
                    FILTER (
                        WHERE ld.lot_name IS NOT NULL
                        AND BTRIM(ld.lot_name) != ''
                    ) AS serial_number,
                MAX(ld.picking_id) AS picking_id,
                MAX(ld.nspr_transfer_id) AS nspr_transfer_id,
                MAX(ld.transfer_status) AS transfer_status
            FROM missing_line_data ld
            GROUP BY ld.picking_id,
                COALESCE('nspr:' || ld.nspr_transfer_id::text, 'move:' || ld.move_id::text),
                COALESCE('product:' || ld.product_id::text, 'move:' || ld.move_id::text)
        )

        -- 🔹 Final Result
        SELECT * FROM main_data

        UNION ALL

        SELECT 
            NULL::bigint AS sl,
            g.csc_name,
            g.reference_name,
            g.department,
            g.transfer_date,
            g.rma_receive_date,
            g.current_position,
            g.nspr_number,
            g.item_code,
            g.item_name,
            g.brand,
            g.model,
            g.qty,
            g.serial_number,
            g.picking_id,
            g.nspr_transfer_id,
            g.transfer_status
        FROM missing_grouped g
        """

        # Execute
        self._cr.execute(query, tuple(params + fallback_params + missing_nspr_params))
        result = self._cr.fetchall()

        if not result:
            raise UserError("No data found for the given filters.")

        picking_ids = {row[14] for row in result if row[14]}
        receive_by_map = self._get_receive_by_map(picking_ids)

        nspr_transfer_ids = {row[15] for row in result if row[15]}
        transferred_nspr_ids = set()
        if nspr_transfer_ids:
            returnable_pickings = self.env['stock.picking'].search([
                ('nspr_spare_parts_transfer', '=', True),
                ('nspr_no', 'in', list(nspr_transfer_ids))
            ], order='id desc')
            for picking in returnable_pickings:
                for nspr in picking.nspr_no.ids:
                    if picking.state == 'done' and nspr in nspr_transfer_ids:
                        transferred_nspr_ids.add(nspr)

        # ------------------------
        # CREATE EXCEL
        # ------------------------
        report_name = 'NSPR Returnable Stock Transfer'
        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        worksheet = workbook.add_worksheet(report_name)

        # ------------------------
        # HEADER FORMAT
        # ------------------------
        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'bg_color': '#FFC300',
            'border': 1
        })

        normal_format = workbook.add_format({'border': 1})
        datetime_format = workbook.add_format({
            'border': 1,
            'num_format': 'dd-mm-yyyy hh:mm'
        })

        # Column width
        worksheet.set_column(0, 15, 18)
        # Title format
        title_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'font_size': 14,
            'border': 1,
            'bg_color': '#FFFFDB',
            'font_color': '#000000',
        })
        # Title row
        worksheet.merge_range('E1:K1', 'Returnable Spare Parts - Non-serial', title_format)

        # Header Row
        row = 2
        headers = [
            "SL", "CSC Name", "Reference Name", "Department", "Transfer Date",
            "RMA Receive Date", "Current Position", "NSPR Number", "Item Code",
            "Item Name", "Brand", "Model", "Qty.", "Serial Number",
            "Receive by", "Transfer Status"
        ]

        for col, header in enumerate(headers):
            worksheet.write(row, col, header, header_format)

        # ------------------------
        # DATA ROWS
        # ------------------------
        row += 1

        for data in result:
            nspr_tid = data[15]
            report_status = data[16] or ''
            if report_status == 'Pending':
                reference_name = ''
                transfer_status = 'Pending'
            elif nspr_tid:
                reference_name = data[2] or ''
                transfer_status = (
                    'Transferred'
                    if report_status == 'Transferred' or nspr_tid in transferred_nspr_ids
                    else report_status
                )
            else:
                reference_name = data[2] or ''
                transfer_status = report_status
            worksheet.write(row, 0, data[0], normal_format)
            worksheet.write(row, 1, data[1] or '', normal_format)
            worksheet.write(row, 2, reference_name, normal_format)
            worksheet.write(row, 3, data[3] or '', normal_format)
            status_text = (transfer_status or '').lower()
            is_receive_pending = status_text == 'receive pending'
            is_pending_status = 'pending' in status_text
            transfer_date = data[4]
            if is_pending_status and not is_receive_pending:
                worksheet.write(row, 4, '', normal_format)
            elif isinstance(transfer_date, (datetime.date, datetime.datetime)):
                worksheet.write_datetime(row, 4, transfer_date, datetime_format)
            else:
                worksheet.write(row, 4, transfer_date or '', normal_format)
            rma_receive_date = data[5]
            if is_pending_status:
                worksheet.write(row, 5, '', normal_format)
            elif isinstance(rma_receive_date, (datetime.date, datetime.datetime)):
                worksheet.write_datetime(row, 5, rma_receive_date, datetime_format)
            else:
                worksheet.write(row, 5, rma_receive_date or '', normal_format)
            worksheet.write(row, 6, data[6] or '', normal_format)
            worksheet.write(row, 7, data[7] or '', normal_format)
            worksheet.write(row, 8, data[8] or '', normal_format)
            worksheet.write(row, 9, data[9] or '', normal_format)
            worksheet.write(row, 10, data[10] or '', normal_format)
            worksheet.write(row, 11, data[11] or '', normal_format)
            worksheet.write(row, 12, data[12] or 0, normal_format)
            worksheet.write(row, 13, data[13] or '', normal_format)
            worksheet.write(row, 14, receive_by_map.get(data[14], ''), normal_format)
            worksheet.write(row, 15, transfer_status, normal_format)
            row += 1

        workbook.close()
        file_bytes = fp.getvalue()
        fp.close()
        return self._return_excel_download_action(
            file_bytes,
            'Returnable_Spare_Parts_Non-serial.xlsx',
        )

    def print_return_parts_transfer_excel(self):
        """NSPR sent branch -> head office; stock at HO returnable location."""
        self._check_report_dates()

        nspr_no_f = self.env['stock.picking']._fields['nspr_no']
        npt_rel = nspr_no_f.relation
        npt_col_sp = nspr_no_f.column1
        npt_col_npt = nspr_no_f.column2

        nspr_return_f = self.env['stock.picking']._fields['nspr_no_return']
        npt_return_rel = nspr_return_f.relation
        npt_return_col_sp = nspr_return_f.column1
        npt_return_col_npt = nspr_return_f.column2

        # Branch -> head office transfers; NSPR from move or picking M2M (nspr_no).
        transfer_where = (
            "WHERE sp_tr.nspr_spare_parts_transfer IS TRUE"
            " AND sp_tr.state = 'done'"
            " AND npt.id IS NOT NULL"
        )
        transfer_params = []
        transfer_where, transfer_params = self._append_date_filter(
            transfer_where, transfer_params, 'sp_tr'
        )
        if self.branch_id:
            transfer_where += " AND sp_tr.branch_id = %s"
            transfer_params.append(self.branch_id.id)
        if self.company_id:
            transfer_where += " AND sp_tr.company_id = %s"
            transfer_params.append(self.company_id.id)
        if self.department_id:
            transfer_where += " AND sp_tr.operating_unit_dest_id = %s"
            transfer_params.append(self.department_id.id)
        if self.nspr_no:
            transfer_where += " AND npt.id IN %s"
            transfer_params.append(tuple(self.nspr_no.ids))

        return_where = (
            "WHERE sp_ret.nspr_spare_parts_transfer_return IS TRUE"
            " AND sp_ret.state = 'done'"
        )
        return_params = []
        return_where, return_params = self._append_date_filter(
            return_where, return_params, 'sp_ret'
        )
        if self.branch_id:
            return_where += " AND sp_ret.branch_id = %s"
            return_params.append(self.branch_id.id)
        if self.company_id:
            return_where += " AND sp_ret.company_id = %s"
            return_params.append(self.company_id.id)
        if self.nspr_no:
            return_where += f" AND rel_ret.{npt_return_col_npt} IN %s"
            return_params.append(tuple(self.nspr_no.ids))

        query = f"""
        WITH transfer_lines AS (
            SELECT
                npt.id AS nspr_transfer_id,
                COALESCE(npt.picking_name, sp_recv.name) AS nspr_number,
                sp_recv.id AS receive_picking_id,
                sp_tr.id AS transfer_picking_id,
                sp_tr.branch_id AS branch_id,
                sp_tr.transfer_to_branch AS ho_branch_id,
                sp_tr.location_dest_id AS ho_location_id,
                sp_tr.company_id AS company_id,
                rb.name AS csc_name,
                ou.name AS department,
                sp_tr.scheduled_date AS transfer_date,
                sp_tr.date_done AS rma_receive_date,
                CASE
                    WHEN sp_tr.state = 'done' THEN sld_tr.complete_name
                    ELSE sls_tr.complete_name
                END AS current_position,
                sp_tr.remarks AS remarks,
                sm_src.id AS move_id,
                sm_src.product_id AS product_id,
                ppn.name AS item_code,
                pt.name->>'en_US' AS item_name,
                pb.name AS brand,
                pm.name AS model,
                COALESCE(
                    (
                        SELECT SUM(sm_link.product_uom_qty)
                        FROM stock_move sm_link
                        WHERE sm_link.picking_id = sp_tr.id
                          AND sm_link.nspr_no_id = npt.id
                          AND sm_link.product_id = sm_src.product_id
                          AND sm_link.state IS DISTINCT FROM 'cancel'
                    ),
                    sm_src.product_uom_qty,
                    0
                ) AS line_qty,
                (sp_tr.state = 'done') AS is_done_transfer
            FROM stock_picking sp_tr
            INNER JOIN {npt_rel} rel_npt ON rel_npt.{npt_col_sp} = sp_tr.id
            INNER JOIN nspr_parts_transfer npt ON npt.id = rel_npt.{npt_col_npt}
            INNER JOIN stock_picking sp_recv ON sp_recv.id = npt.picking_id
            INNER JOIN stock_move sm_src ON sm_src.picking_id = sp_recv.id
                AND sm_src.state IS DISTINCT FROM 'cancel'
            LEFT JOIN res_branch rb ON rb.id = sp_tr.branch_id
            LEFT JOIN operating_unit ou ON ou.id = sp_tr.operating_unit_dest_id
            LEFT JOIN stock_location sls_tr ON sls_tr.id = sp_tr.location_id
            LEFT JOIN stock_location sld_tr ON sld_tr.id = sp_tr.location_dest_id
            LEFT JOIN product_product pp ON pp.id = sm_src.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
            LEFT JOIN product_brand pb ON pb.id = pt.brand_id
            LEFT JOIN product_model pm ON pm.id = pt.product_model_id
            LEFT JOIN product_part_number ppn ON ppn.id = pt.part_number_id
            {transfer_where}
        ),
        grouped_receive AS (
            SELECT
                tl.nspr_transfer_id,
                MAX(tl.nspr_number) AS nspr_number,
                MAX(tl.receive_picking_id) AS receive_picking_id,
                MAX(tl.branch_id) AS branch_id,
                MAX(tl.ho_branch_id) AS ho_branch_id,
                MAX(tl.ho_location_id) AS ho_location_id,
                MAX(tl.company_id) AS company_id,
                MAX(tl.csc_name) AS csc_name,
                MAX(tl.department) AS department,
                MAX(tl.transfer_date) AS transfer_date,
                MAX(tl.rma_receive_date) AS rma_receive_date,
                MAX(tl.current_position) AS current_position,
                MAX(tl.remarks) AS remarks,
                tl.product_id,
                STRING_AGG(DISTINCT NULLIF(BTRIM(tl.item_code::text), ''), ' | ')
                    AS item_code,
                STRING_AGG(DISTINCT NULLIF(BTRIM(tl.item_name::text), ''), ' | ')
                    AS item_name,
                STRING_AGG(DISTINCT NULLIF(BTRIM(tl.brand::text), ''), ' | ')
                    AS brand,
                STRING_AGG(DISTINCT NULLIF(BTRIM(tl.model::text), ''), ' | ')
                    AS model,
                STRING_AGG(DISTINCT lot.name, ', ')
                    FILTER (
                        WHERE lot.name IS NOT NULL
                        AND BTRIM(lot.name) != ''
                    ) AS serial_number,
                (
                    SELECT SUM(tl_qty.line_qty)
                    FROM transfer_lines tl_qty
                    WHERE tl_qty.nspr_transfer_id = tl.nspr_transfer_id
                      AND tl_qty.product_id = tl.product_id
                ) AS branch_transfer_qty,
                BOOL_OR(tl.is_done_transfer) AS has_done_transfer
            FROM transfer_lines tl
            LEFT JOIN stock_move_line sml_s ON sml_s.move_id = tl.move_id
            LEFT JOIN stock_lot lot ON lot.id = sml_s.lot_id
            GROUP BY tl.nspr_transfer_id, tl.product_id
        ),
        branch_transfer_qty AS (
            SELECT
                nspr_transfer_id,
                product_id,
                branch_transfer_qty,
                has_done_transfer
            FROM grouped_receive
        ),
        return_transfer_qty AS (
            SELECT
                rel_ret.{npt_return_col_npt} AS nspr_transfer_id,
                sm_ret.product_id AS product_id,
                SUM(COALESCE(sm_ret.product_uom_qty, 0)) AS return_transfer_qty,
                BOOL_OR(sp_ret.state = 'done') AS has_done_return
            FROM {npt_return_rel} rel_ret
            INNER JOIN stock_picking sp_ret ON sp_ret.id = rel_ret.{npt_return_col_sp}
            INNER JOIN stock_move sm_ret ON sm_ret.picking_id = sp_ret.id
                AND sm_ret.state IS DISTINCT FROM 'cancel'
            INNER JOIN nspr_parts_transfer npt_ret
                ON npt_ret.id = rel_ret.{npt_return_col_npt}
            {return_where}
            AND (
                (
                    EXISTS (
                        SELECT 1
                        FROM stock_move sm_link_ret
                        WHERE sm_link_ret.picking_id = sp_ret.id
                          AND sm_link_ret.nspr_no_id = rel_ret.{npt_return_col_npt}
                          AND sm_link_ret.state IS DISTINCT FROM 'cancel'
                    )
                    AND sm_ret.nspr_no_id = rel_ret.{npt_return_col_npt}
                )
                OR (
                    NOT EXISTS (
                        SELECT 1
                        FROM stock_move sm_link_ret
                        WHERE sm_link_ret.picking_id = sp_ret.id
                          AND sm_link_ret.nspr_no_id = rel_ret.{npt_return_col_npt}
                          AND sm_link_ret.state IS DISTINCT FROM 'cancel'
                    )
                    AND sm_ret.product_id IN (
                        SELECT sm_r.product_id
                        FROM stock_move sm_r
                        WHERE sm_r.picking_id = npt_ret.picking_id
                          AND sm_r.state IS DISTINCT FROM 'cancel'
                    )
                )
            )
            GROUP BY rel_ret.{npt_return_col_npt}, sm_ret.product_id
        ),
        latest_return_position AS (
            SELECT DISTINCT ON (rel_ret.{npt_return_col_npt}, sm_ret.product_id)
                rel_ret.{npt_return_col_npt} AS nspr_transfer_id,
                sm_ret.product_id AS product_id,
                sld_ret.complete_name AS current_position,
                sp_ret.remarks AS remarks
            FROM {npt_return_rel} rel_ret
            INNER JOIN stock_picking sp_ret ON sp_ret.id = rel_ret.{npt_return_col_sp}
            INNER JOIN stock_move sm_ret ON sm_ret.picking_id = sp_ret.id
                AND sm_ret.state IS DISTINCT FROM 'cancel'
            INNER JOIN stock_location sld_ret ON sld_ret.id = sp_ret.location_dest_id
            INNER JOIN nspr_parts_transfer npt_ret
                ON npt_ret.id = rel_ret.{npt_return_col_npt}
            {return_where}
            AND (
                sm_ret.nspr_no_id = rel_ret.{npt_return_col_npt}
                OR (
                    sm_ret.nspr_no_id IS NULL
                    AND sm_ret.product_id IN (
                        SELECT sm_r.product_id
                        FROM stock_move sm_r
                        WHERE sm_r.picking_id = npt_ret.picking_id
                          AND sm_r.state IS DISTINCT FROM 'cancel'
                    )
                )
            )
            ORDER BY rel_ret.{npt_return_col_npt},
                     sm_ret.product_id,
                     sp_ret.date_done DESC NULLS LAST,
                     sp_ret.id DESC
        )
        SELECT
            ROW_NUMBER() OVER (
                ORDER BY gr.transfer_date NULLS LAST,
                         gr.nspr_number NULLS LAST,
                         gr.product_id
            ) AS sl,
            gr.csc_name,
            gr.department,
            gr.transfer_date,
            gr.rma_receive_date,
            COALESCE(lrp.current_position, gr.current_position) AS current_position,
            gr.nspr_number,
            gr.item_code,
            gr.item_name,
            gr.brand,
            gr.model,
            gr.serial_number,
            gr.receive_picking_id,
            gr.nspr_transfer_id,
            COALESCE(bt.branch_transfer_qty, 0) AS branch_transfer_qty,
            COALESCE(rt.return_transfer_qty, 0) AS return_transfer_qty,
            GREATEST(
                COALESCE(bt.branch_transfer_qty, 0) - COALESCE(rt.return_transfer_qty, 0),
                0
            ) AS recent_stock_qty,
            COALESCE(bt.has_done_transfer, FALSE) AS has_done_transfer,
            COALESCE(rt.has_done_return, FALSE) AS has_done_return,
            COALESCE(lrp.remarks, gr.remarks, '') AS remarks
        FROM grouped_receive gr
        LEFT JOIN branch_transfer_qty bt ON bt.nspr_transfer_id = gr.nspr_transfer_id
            AND bt.product_id = gr.product_id
        LEFT JOIN return_transfer_qty rt ON rt.nspr_transfer_id = gr.nspr_transfer_id
            AND rt.product_id = gr.product_id
        LEFT JOIN latest_return_position lrp ON lrp.nspr_transfer_id = gr.nspr_transfer_id
            AND lrp.product_id = gr.product_id
        ORDER BY gr.transfer_date NULLS LAST, gr.nspr_number NULLS LAST, gr.product_id
        """

        self._cr.execute(query, tuple(transfer_params + return_params + return_params))
        result = self._cr.fetchall()
        if not result:
            raise UserError("No data found for the given filters.")

        fp = BytesIO()
        workbook = xlsxwriter.Workbook(fp)
        worksheet = workbook.add_worksheet('Return Parts Transfer')

        header_format = workbook.add_format({
            'bold': True, 'align': 'center', 'bg_color': '#FFC300', 'border': 1,
        })
        normal_format = workbook.add_format({'border': 1})
        datetime_format = workbook.add_format({
            'border': 1, 'num_format': 'dd-mm-yyyy hh:mm',
        })
        title_format = workbook.add_format({
            'bold': True, 'align': 'center', 'valign': 'vcenter',
            'font_size': 14, 'border': 1, 'bg_color': '#FFFFDB',
        })
        worksheet.set_column(0, 18, 18)
        worksheet.merge_range('E1:K1', 'Returnable Parts Transfer Return', title_format)

        headers = [
            "SL", "CSC Name", "Department", "Transfer Date", "RMA Receive Date",
            "Current Position", "NSPR Number", "Item Code", "Item Name", "Brand",
            "Model", "Serial Number", "Transfer Status",
            "Branch Transfer qty", "Return Transfer qty", "Recent Stock qty",
            "Remarks",
        ]
        row = 2
        for col, header in enumerate(headers):
            worksheet.write(row, col, header, header_format)
        row += 1

        for data in result:
            has_done_transfer = data[17]
            has_done_return = data[18]
            branch_qty = data[14] or 0
            return_qty = data[15] or 0
            stock_qty = data[16] or 0
            if has_done_return:
                transfer_status = 'Returned'
            else:
                transfer_status = 'Transferred'

            worksheet.write(row, 0, data[0], normal_format)
            worksheet.write(row, 1, data[1] or '', normal_format)
            worksheet.write(row, 2, data[2] or '', normal_format)
            transfer_date = data[3]
            if isinstance(transfer_date, (datetime.date, datetime.datetime)):
                worksheet.write_datetime(row, 3, transfer_date, datetime_format)
            else:
                worksheet.write(row, 3, transfer_date or '', normal_format)
            rma_receive_date = data[4]
            if isinstance(rma_receive_date, (datetime.date, datetime.datetime)):
                worksheet.write_datetime(row, 4, rma_receive_date, datetime_format)
            else:
                worksheet.write(row, 4, rma_receive_date or '', normal_format)
            worksheet.write(row, 5, data[5] or '', normal_format)
            worksheet.write(row, 6, data[6] or '', normal_format)
            worksheet.write(row, 7, data[7] or '', normal_format)
            worksheet.write(row, 8, data[8] or '', normal_format)
            worksheet.write(row, 9, data[9] or '', normal_format)
            worksheet.write(row, 10, data[10] or '', normal_format)
            worksheet.write(row, 11, data[11] or '', normal_format)
            worksheet.write(row, 12, transfer_status, normal_format)
            worksheet.write(row, 13, branch_qty, normal_format)
            worksheet.write(row, 14, return_qty, normal_format)
            worksheet.write(row, 15, stock_qty, normal_format)
            worksheet.write(row, 16, self._html_to_text(data[19]), normal_format)
            row += 1

        workbook.close()
        file_bytes = fp.getvalue()
        fp.close()
        return self._return_excel_download_action(
            file_bytes,
            'Return_Parts_Transfer_Report.xlsx',
        )