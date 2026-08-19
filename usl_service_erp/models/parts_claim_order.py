from collections import defaultdict

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_is_zero
from datetime import date
from datetime import datetime


class PartsClaimOrder(models.Model):
    _name = "parts.claim.order"
    _inherit = ['mail.thread']

    name = fields.Char(string="Order Reference", required=True, copy=False, readonly=True, default="New")
    is_parts_claim = fields.Boolean(default=False)
    is_labour_claim = fields.Boolean(default=False)
    claim_accounting_mode = fields.Selection(
        [
            ('standard', 'Other Principal Account'),
            ('stbl', 'STBL'),
        ],
        string='Claim accounts',
        default='standard',
        help='Standard: income and COGS from Parts/Labour claim accounts on Sales Purchase '
             'Accounting Setup. STBL: STBL Parts Income and STBL Parts COGS (parts), or '
             'STBL Labour Income (labour).',
    )
    partner_id = fields.Many2one('res.partner', string="Supplier/Principle")
    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    brand_id = fields.Many2many('product.brand', string="Brand", required=True)
    departments = fields.Many2one('operating.unit', string='Department', tracking=True, )
    branch_id = fields.Many2one('res.branch', string="Branch", default=lambda self: self.env.user.branch_id.id)
    date = fields.Datetime(string="Date", default=fields.Datetime.now)
    total_amt = fields.Integer(String="Total")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit_for_approval','Submit For Approval'),
        ('posted', 'Posted'),
        ('cancel', 'Cancelled')
    ], string='State', readonly=True, default='draft')

    claim_order_line_ids = fields.One2many(
        'parts.claim.order.line', 'parts_claim_order_id', string="Parts Claim Lines",
        store=True, required=True
    )
    changed_unit_price_claim_order_line_ids = fields.Many2many(
        'parts.claim.order.line', string="Claim Lines with Changed Unit Price",
        compute="_compute_changed_unit_price_claim_order_lines"
        # domain=[('unit_price_changed', '=', True)]
    )
    assign_labour_cost = fields.Float(string="Assign Labour Cost")
    remarks = fields.Html(string="Remarks")
    invoice_id = fields.Many2one('account.move', string="Invoice", readonly=True)
    modification_approved = fields.Boolean(default=False)
    modification_rejected = fields.Boolean(default=False)
    invoice_ids = fields.One2many('account.move', 'claim_order_id', string='Invoices')
    part_line_id = fields.Many2one('add.part', string="Part")

    # Delivery fields
    delivery_ids = fields.One2many('stock.picking', 'parts_claim_order_id', string='Deliveries')
    delivery_count = fields.Integer(string='Delivery Count', compute='_compute_delivery_count')

    def _compute_delivery_count(self):
        for record in self:
            record.delivery_count = len(record.delivery_ids)

    def action_approve_changes(self):
        self.modification_approved = True

    def action_reject_changes(self):
        self.ensure_one()
        for line in self.changed_unit_price_claim_order_line_ids:
            if line.unit_price_changed:
                line.unit_price = line.def_unit_price
                self.modification_rejected = True

    @api.onchange('assign_labour_cost')
    def _onchange_assign_labour_cost(self):
        for rec in self:
            if rec.assign_labour_cost:
                rec.claim_order_line_ids.unit_price = rec.assign_labour_cost

    def action_cancel(self):
        self.ensure_one()
        if self.invoice_ids:
            for invoice in self.invoice_ids:
                if invoice.state != 'cancel':
                    invoice.button_cancel()
        for line in self.claim_order_line_ids:
            if self.is_parts_claim:
                if line.move_id:
                    line.move_id.is_parts_claimed = False
                if line.so_id:
                    line.so_id.is_parts_claimed = False
                else:
                    line.claim_id.is_parts_claimed = False
            elif self.is_labour_claim:
                if line.move_id:
                    line.move_id.is_labour_claimed = False
                if line.so_id:
                    line.so_id.is_labour_claimed = False
                else:
                    line.claim_id.is_labour_claimed = False
        self.state = 'cancel'

    def action_submit_for_approval(self):
        if self.state == 'draft':
            self.state='submit_for_approval'

    @api.depends('claim_order_line_ids')
    def _compute_changed_unit_price_claim_order_lines(self):
        for record in self:
            changed_lines = record.claim_order_line_ids.filtered(
                lambda line: line.unit_price_changed == True)
            record.changed_unit_price_claim_order_line_ids = [(6, 0, changed_lines.ids)]

    @api.model
    def create(self, vals):
        # For Sequence Number Generate M
        if vals.get('name', 'New') == 'New':  # Only generate if it's a new record
            if vals.get('is_parts_claim', False):
                last_record = self.search(
                    [('is_parts_claim', '=', True), ('name', '=like', 'PCO-%')],
                    order='name desc',
                    limit=1
                )
                if last_record and last_record.name.startswith('PCO-'):
                    last_sequence_number = int(last_record.name.split('-')[-1])
                else:
                    last_sequence_number = 0
                vals['name'] = f'PCO-{str(last_sequence_number + 1).zfill(5)}'

            elif vals.get('is_labour_claim', False):
                last_record = self.search(
                    [('is_labour_claim', '=', True), ('name', '=like', 'LCO-%')],
                    order='name desc',
                    limit=1
                )
                if last_record and last_record.name.startswith('LCO-'):
                    last_sequence_number = int(last_record.name.split('-')[-1])
                else:
                    last_sequence_number = 0
                vals['name'] = f'LCO-{str(last_sequence_number + 1).zfill(5)}'

        record = super(PartsClaimOrder, self).create(vals)

        for line in record.claim_order_line_ids:
            if record.is_parts_claim:
                if line.move_id:
                    line.move_id.is_parts_claimed = True
                else:
                    line.claim_id.is_parts_claimed = True
            elif record.is_labour_claim:
                if line.so_id:
                    line.so_id.is_labour_claimed = True
        for claim_line in vals.get('claim_order_line_ids', []):
            if claim_line[0] in [0, 1]:
                claim_vals = claim_line[2] if claim_line[0] == 0 else claim_line[2] or {}
                origin = claim_vals.get('origin')
                if origin:
                    so_id = self.env['field.service'].sudo().search([
                        ('order_no', '=', origin)
                    ], limit=1)

                    if so_id:
                        log_data = self.env['service.transaction.log'].sudo().search([
                            ('service_order_id', '=', so_id.id),
                            ('service_type', '=', so_id.service_type.id)
                        ])
                        for log in log_data:
                            if log.part_claim_order_number:
                                log.part_claim_order_number += ', ' + vals['name']
                            else:
                                log.part_claim_order_number = vals['name']
                            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                            if log.parts_order_claim_date:
                                log.parts_order_claim_date += ' | ' + current_time
                            else:
                                log.parts_order_claim_date = current_time
        return record

    @api.onchange('brand_id', 'from_date','to_date', 'departments' ) # 'from_date', 'to_date'
    def _onchange_compute_claim_order_lines(self):
        if self.from_date and self.to_date and self.from_date > self.to_date:
            raise ValidationError(_("From Date must be earlier than To Date."))
        sum=0

        self.claim_order_line_ids = [(5,)]
        claim_lines = []
        if self.is_parts_claim:
            transfer_nspr = self.env['stock.picking'].search([
                ('nspr_no', '!=', False),
                ('nspr_spare_parts_transfer', '=', True),
            ]).mapped('nspr_no')
            filtered_move_ids = self.env['stock.move'].search([
                ('picking_id', 'in', transfer_nspr.picking_id.ids),
                ('product_id.brand_id', 'in', self.brand_id.ids),
                ('state', '=', 'done'),
                ('date', '>=', self.from_date),
                ('date', '<=', self.to_date),
                ('is_parts_claimed', '=', False)
            ])

            stock_moves = self.env['stock.move'].search([
                ('product_id.brand_id', 'in', self.brand_id.ids),
                ('state', '=', 'done'),
                ('picking_id.is_delivery', '=', True),
                # ('picking_id.delivery_btn_flg', '=', True),
                ('date', '>=', self.from_date),
                ('date', '<=', self.to_date),
                ('is_parts_claimed', '=', False)
            ])
            stock_moves = filtered_move_ids | stock_moves
            item_consumptions = self.env['so.item.consumption'].search([
                ('stock_type', '=', 'warranty'),
                ('create_date', '>=', self.from_date),
                ('create_date', '<=', self.to_date),
                ('product_id.brand_id', 'in', self.brand_id.ids),
                ('is_parts_claimed', '=', False),
                ('consumed_status', '=', 'consumed')
            ])
            # claim_lines = []
            for item in item_consumptions:
                if item.is_parts_claimed != True:
                    claim_line = (0, 0, {
                        'product_id': item.product_id.id,
                        'quantity': item.consume_quantity,
                        'date': item.create_date,
                        'origin': item.so_id.order_no,
                        'brand_id': item.product_id.brand_id.id,
                        # 'serial_no': item.allocated_lot.ids if item.allocated_lot.ids else None,
                        'serial_no': ', '.join(item.allocated_lot.mapped('name')) if item.allocated_lot else None,
                        'branch_id': item.branch_id.id,
                        'unit_price': item.part_line_id.unit_price,
                        'def_unit_price': item.part_line_id.unit_price,
                        'last_purchase_price': item.last_purchase_price,
                        'claim_id': item.id,
                    })
                    claim_lines.append(claim_line)
            for move in stock_moves:
                if move.is_parts_claimed != True:
                    claim_line = (0, 0, {
                        'product_id': move.product_id.id,
                        'quantity': move.product_uom_qty,
                        'location_id': move.location_id.id,
                        'location_dest_id': move.location_dest_id.id,
                        'date': move.date,
                        'origin': move.picking_id.service_order_id.order_no if move.picking_id.service_order_id else move.picking_id.origin,
                        'brand_id': move.product_id.brand_id.id,
                        'serial_no': move.serial_no,
                        'branch_id': move.branch_id.id,
                        'unit_price': move.unit_price,
                        'def_unit_price': move.unit_price,
                        'last_purchase_price': move.last_purchase_price,
                        'move_id': move.id,
                    })
                    claim_lines.append(claim_line)
        elif self.is_labour_claim:
            service_order = self.env['field.service'].search([
                ('state', '=', 'confirm'),
                ('product_id.brand_id', 'in', self.brand_id.ids),
                ('order_date', '>=', self.from_date),
                ('order_date', '<=', self.to_date),
                ('warranty_status.is_warranty', '=', True),
                ('is_labour_claimed', '=', False)
            ])
            stock_moves = self.env['stock.move'].search([
                ('product_id.brand_id', 'in', self.brand_id.ids),
                ('state', '=', 'done'),
                ('picking_id.delivery_btn_flg', '=', True),
                ('date', '>=', self.from_date),
                ('date', '<=', self.to_date),
                ('is_labour_claimed', '=', False)
            ])

            # claim_lines = []
            for move in stock_moves:
                service_type_id = move.picking_id.service_order_id.service_type.id if move.picking_id.service_order_id else False
                if service_type_id:
                    # Initial domain with mandatory fields only
                    base_domain = [('service_type', '=', service_type_id), ('company_id', '=', self.env.company.id)]

                    # Get all `fixed.labour.config` records that match the mandatory fields
                    possible_fix_labours = self.env['fixed.labour.config'].search(base_domain)

                    # Filter based on each config record's specific non-empty fields
                    fix_labour = possible_fix_labours.filtered(lambda config:
                                        (not config.customer_category or config.customer_category.id == move.picking_id.partner_id.category_id.id) and
                                                                         (not config.customer or config.customer.id == move.picking_id.partner_id.id) and
                                                                         (not config.item_category or config.item_category.id == move.product_id.categ_id.id) and
                                                                         (not config.item_brand or config.item_brand.id == move.product_id.brand_id.id)
                                                                         )

                    if move.is_labour_claimed != True:
                        claim_line = (0, 0, {
                            'product_id': move.product_id.id,
                            'quantity': move.product_uom_qty,
                            'location_id': move.location_id.id,
                            'location_dest_id': move.location_dest_id.id,
                            'date': move.date,
                            'origin': move.picking_id.service_order_id.order_no if move.picking_id.service_order_id else move.picking_id.origin,
                            'brand_id': move.product_id.brand_id.id,
                            'serial_no': move.serial_no,
                            'branch_id': move.branch_id.id,
                            'unit_price': fix_labour.fixed_amount,
                            # 'distance_amount': distance_labour.amount,
                            'move_id': move.id,
                        })
                        claim_lines.append(claim_line)
            for move in service_order:
                base_domain = [('service_type', '=', move.service_type.id), ('company_id', '=', self.env.company.id)]
                possible_fix_labours = self.env['fixed.labour.config'].search(base_domain)
                fix_labour = possible_fix_labours.filtered(lambda config:
                                             (not config.customer_category or config.customer_category.id == move.customer_id.category_id.id) and
                                              (not config.customer or config.customer.id == move.customer_id.id) and
                                               (not config.item_category or config.item_category.id == move.product_id.categ_id.id) and
                                                (not config.item_brand or config.item_brand.id == move.product_id.brand_id.id))
                distance_labour = self.env['distance.labour.config'].search([
                    ('start_distance', '<=', move.distance),
                    ('end_distance', '>=', move.distance),
                    ('company_id', '=', self.env.company.id)
                ])
                if move.is_labour_claimed != True:
                    if fix_labour:
                        claim_line = (0, 0, {
                            'product_id': move.product_id.id,
                            'quantity': 1,
                            # 'location_id': move.location_id.id,
                            # 'location_dest_id': move.location_dest_id.id,
                            'date': move.order_date,
                            'origin': move.order_no if move.order_no else None,
                            'brand_id': move.product_id.brand_id.id,
                            'serial_no': move.imei_no if move.imei_no else None,
                            'unit_price': fix_labour.fixed_amount,
                            'service_type': move.service_type.id,
                            'branch_id': move.so_created_branch.id,
                            # 'unit_price': move.unit_price,
                            # 'def_unit_price': move.unit_price,
                            # 'last_purchase_price': move.last_purchase_price,
                            'so_id': move.id,

                        })
                        claim_lines.append(claim_line)
                    if distance_labour:
                        claim_line = (0, 0, {
                            'product_id': distance_labour.service_item.id,
                            'quantity': 1,
                            # 'location_id': move.location_id.id,
                            # 'location_dest_id': move.location_dest_id.id,
                            'date': move.order_date,
                            'origin': move.order_no if move.order_no else None,
                            'brand_id': move.product_id.brand_id.id,
                            'serial_no': move.imei_no if move.imei_no else None,
                            'unit_price': distance_labour.amount,
                            'service_type': move.service_type.id,
                            'branch_id': move.so_created_branch.id,
                            # 'unit_price': move.unit_price,
                            # 'def_unit_price': move.unit_price,
                            # 'last_purchase_price': move.last_purchase_price,
                            'so_id': move.id,

                        })
                        claim_lines.append(claim_line)

        self.claim_order_line_ids = claim_lines
        for i in self.claim_order_line_ids:
            sum+=i.total_price
        self.total_amt = sum

    def _parts_claim_get_warranty_stock_type_cost_unit(self, product, company):
        """Unit cost from ``stock.type.cost.price`` for active Warranty stock type, or ``False``."""
        if not product:
            return False
        if (
            'stock.type.cost.price' not in self.env
            or 'cost.price.customization' not in self.env
        ):
            return False
        company_rec = self.env['cost.price.customization'].sudo().search(
            [('company_id', '=', company.id)], limit=1
        )
        if not company_rec or not company_rec.is_stock_type_cost_price:
            return False
        warranty_type = self.env['stock.type.config'].sudo().search(
            [('name', 'ilike', 'Warranty'), ('is_active', '=', True)], limit=1
        )
        if not warranty_type:
            return False
        STCP = self.env['stock.type.cost.price'].sudo()
        stcp = STCP.search(
            [
                ('product_product_id', '=', product.id),
                ('stock_type_id', '=', warranty_type.id),
                ('company_id', '=', company.id),
            ],
            limit=1,
        )
        if not stcp:
            stcp = STCP.search(
                [
                    ('product_tmpl_id', '=', product.product_tmpl_id.id),
                    ('stock_type_id', '=', warranty_type.id),
                    ('company_id', '=', company.id),
                ],
                limit=1,
            )
        if stcp:
            return stcp.cost_price
        return False

    def _parts_claim_find_consumption(self, invoice_line):
        """Return matching ``so.item.consumption`` for this claim invoice line, or empty."""
        claim_line = invoice_line.claim_order_line_id
        if not claim_line or claim_line.parts_claim_order_id != self:
            return self.env['so.item.consumption']

        consumption = claim_line.claim_id
        if consumption and consumption.product_id == invoice_line.product_id:
            return consumption

        Consumption = self.env['so.item.consumption'].sudo()
        if claim_line.move_id and claim_line.move_id.picking_id:
            consumption = Consumption.search(
                [
                    ('consumed_picking_id', '=', claim_line.move_id.picking_id.id),
                    ('product_id', '=', invoice_line.product_id.id),
                    ('consumed_status', '=', 'consumed'),
                    ('stock_type', '=', 'warranty'),
                ],
                order='id desc',
                limit=1,
            )
            if consumption:
                return consumption

        service_order = claim_line.move_id.picking_id.service_order_id
        if not service_order and claim_line.origin:
            service_order = self.env['field.service'].sudo().search(
                [('order_no', '=', claim_line.origin)], limit=1
            )
        if service_order:
            return Consumption.search(
                [
                    ('so_id', '=', service_order.id),
                    ('product_id', '=', invoice_line.product_id.id),
                    ('consumed_status', '=', 'consumed'),
                    ('stock_type', '=', 'warranty'),
                ],
                order='id desc',
                limit=1,
            )

        return self.env['so.item.consumption']

    def _parts_claim_get_claim_line_unit_cost(self, invoice_line):
        claim_line = invoice_line.claim_order_line_id
        return claim_line.unit_price if claim_line else 0.0

    def _parts_claim_get_invoice_line_cogs_unit_cost(self, invoice_line, product, company, price_prec):
        """COGS: consumption unit_price; if consumption zero then claim line unit_price;
        if no consumption then warranty cost; if no warranty then claim line unit_price."""
        consumption = self._parts_claim_find_consumption(invoice_line)
        if consumption:
            unit = consumption.unit_price
            if not float_is_zero(unit, precision_digits=price_prec):
                return unit
            return self._parts_claim_get_claim_line_unit_cost(invoice_line)

        unit = self._parts_claim_get_warranty_stock_type_cost_unit(product, company)
        if unit is not False:
            return unit

        return self._parts_claim_get_claim_line_unit_cost(invoice_line)

    def _parts_claim_cap_cogs_to_sales_price(self, invoice_line, product, unit):
        """If COGS exceeds invoice sales price, use sales price as COGS (parts claim only)."""
        line_uom = invoice_line.product_uom_id or product.uom_id
        cost_per_line_uom = product.uom_id._compute_price(unit, line_uom)
        sales_price = invoice_line.price_unit or 0.0
        if cost_per_line_uom > sales_price:
            cost_per_line_uom = sales_price
        return cost_per_line_uom

    def _parts_claim_product_needs_cogs(self, product):
        """Odoo 18 uses ``is_storable``; older versions used ``type == 'product'``."""
        if not product:
            return False
        if 'is_storable' in product._fields:
            return product.is_storable
        return product.type == 'product'

    def _parts_claim_get_parts_cogs_expense_account(self, invoice_move):
        setup = self.env['product.sale.accounting'].search(
            [('company_id', '=', invoice_move.company_id.id)],
            limit=1,
        )
        if not setup:
            return False
        if self.claim_accounting_mode == 'stbl':
            account = setup.expense_account_stbl_parts_cogs
        else:
            account = setup.expense_account_parts_claim
        if account and invoice_move.fiscal_position_id:
            account = invoice_move.fiscal_position_id.map_account(account)
        return account

    def _parts_claim_prepare_missing_cogs_vals(self, invoice_move, invoice_lines, price_prec):
        """Create COGS dicts for claim products skipped by Odoo's default generator."""
        expense_account = self._parts_claim_get_parts_cogs_expense_account(invoice_move)
        if not expense_account:
            return []

        cogs_vals = []
        sign = -1 if invoice_move.move_type == 'out_refund' else 1
        aml_fields = self.env['account.move.line']._fields
        for line in invoice_lines:
            product = line.product_id.with_company(invoice_move.company_id)
            if not self._parts_claim_product_needs_cogs(product):
                continue
            line_uom = line.product_uom_id or product.uom_id
            if float_is_zero(line.quantity, precision_rounding=line_uom.rounding):
                continue
            if not hasattr(product.product_tmpl_id, '_get_company_wise_accounts'):
                continue
            try:
                accounts = product.product_tmpl_id._get_company_wise_accounts()
            except (ValidationError, UserError):
                continue
            stock_output_account = accounts.get('stock_output')
            if stock_output_account and invoice_move.fiscal_position_id:
                stock_output_account = invoice_move.fiscal_position_id.map_account(stock_output_account)
            if not stock_output_account:
                continue

            unit = self._parts_claim_get_invoice_line_cogs_unit_cost(
                line, product, invoice_move.company_id, price_prec
            )
            if unit is False:
                continue
            cost_per_line_uom = self._parts_claim_cap_cogs_to_sales_price(line, product, unit)
            amount_currency = sign * line.quantity * cost_per_line_uom
            name = (line.name or product.display_name or '')[:64]
            base_vals = {
                'name': name,
                'move_id': invoice_move.id,
                'partner_id': invoice_move.commercial_partner_id.id,
                'product_id': product.id,
                'product_uom_id': line_uom.id,
                'quantity': line.quantity,
                'currency_id': invoice_move.currency_id.id,
                'display_type': 'cogs',
                'cogs_origin_id': line.id,
            }
            if 'analytic_distribution' in aml_fields:
                base_vals['analytic_distribution'] = line.analytic_distribution
            cogs_vals.append(dict(
                base_vals,
                account_id=stock_output_account.id,
                price_unit=cost_per_line_uom,
                amount_currency=-amount_currency,
            ))
            cogs_vals.append(dict(
                base_vals,
                account_id=expense_account.id,
                price_unit=-cost_per_line_uom,
                amount_currency=amount_currency,
            ))
        return cogs_vals

    def _patch_parts_claim_cogs_warranty_unit_cost(self, invoice_move, lines_vals_list):
        """Set parts-claim COGS unit cost from consumption first, then Warranty cost."""
        self.ensure_one()
        invoice_move.ensure_one()
        lines_vals_list = lines_vals_list or []

        by_origin = defaultdict(list)
        for vals in lines_vals_list:
            if vals.get('display_type') != 'cogs':
                continue
            oid = vals.get('cogs_origin_id')
            if oid:
                by_origin[oid].append(vals)

        origin_lines = self.env['account.move.line'].browse(list(by_origin.keys()))
        sign = -1 if invoice_move.move_type == 'out_refund' else 1
        price_prec = self.env['decimal.precision'].precision_get('Product Price')
        skipped_cogs_vals = set()

        for origin_id, group_vals in by_origin.items():
            line = origin_lines.filtered(lambda l: l.id == origin_id)[:1]
            if not line or not line.product_id:
                continue
            product = line.product_id.with_company(invoice_move.company_id)
            unit = self._parts_claim_get_invoice_line_cogs_unit_cost(
                line, product, invoice_move.company_id, price_prec
            )
            if unit is False:
                skipped_cogs_vals.update(id(vals) for vals in group_vals)
                continue
            cost_per_line_uom = self._parts_claim_cap_cogs_to_sales_price(line, product, unit)
            amount_currency = sign * line.quantity * cost_per_line_uom
            for vals in group_vals:
                pu = vals.get('price_unit')
                if pu is None:
                    continue
                if pu > 0:
                    vals['price_unit'] = cost_per_line_uom
                    vals['amount_currency'] = -amount_currency
                elif pu < 0:
                    vals['price_unit'] = -cost_per_line_uom
                    vals['amount_currency'] = amount_currency
        if skipped_cogs_vals:
            lines_vals_list = [vals for vals in lines_vals_list if id(vals) not in skipped_cogs_vals]
        existing_origin_ids = set(by_origin)
        missing_lines = invoice_move.invoice_line_ids.filtered(
            lambda l: l.id not in existing_origin_ids and l.product_id
        )
        if missing_lines:
            lines_vals_list += self._parts_claim_prepare_missing_cogs_vals(
                invoice_move, missing_lines, price_prec
            )
        return lines_vals_list

    def _patch_anglo_saxon_vals_for_parts_claim_expense(self, invoice_move, lines_vals_list):
        """Adjust parts-claim anglo-saxon dicts: Warranty ``stock.type.cost.price`` COGS amounts, then claim expense account.

        Called from ``account.move._stock_account_prepare_anglo_saxon_out_lines_vals`` because
        Odoo builds those journal line values during invoice posting, not from this model.
        """
        self.ensure_one()
        invoice_move.ensure_one()
        if not self.is_parts_claim:
            return lines_vals_list
        lines_vals_list = self._patch_parts_claim_cogs_warranty_unit_cost(invoice_move, lines_vals_list)
        pc_exp = self._parts_claim_get_parts_cogs_expense_account(invoice_move)
        if not pc_exp:
            return lines_vals_list

        for vals in lines_vals_list:
            pid = vals.get('product_id')
            if not pid:
                continue
            product = self.env['product.product'].browse(pid)
            if len(product) != 1:
                continue
            tmpl = product.product_tmpl_id
            if len(tmpl) != 1:
                continue
            # Avoid get_product_accounts / _get_product_accounts here: Odoo 18 core passes
            # fiscal_pos only to get_product_accounts; some stacks still surface TypeError on
            # _get_product_accounts. Company-wise expense from custom setup matches COGS expense
            # lines built in stock_account (same source as get_product_accounts for this module).
            if not hasattr(tmpl, '_get_company_wise_accounts'):
                continue
            try:
                raw = tmpl._get_company_wise_accounts()
            except (ValidationError, UserError):
                continue
            expense_acc = raw.get('expense')
            if not expense_acc:
                continue
            if invoice_move.fiscal_position_id:
                expense_acc = invoice_move.fiscal_position_id.map_account(expense_acc)
            if vals.get('account_id') != expense_acc.id:
                continue
            if vals.get('display_type') and vals['display_type'] != 'cogs':
                continue
            vals['account_id'] = pc_exp.id
        return lines_vals_list

    def _check_stbl_accounts_configured(self):
        """Ensure STBL accounts exist on company setup when mode is STBL."""
        self.ensure_one()
        if self.claim_accounting_mode != 'stbl':
            return
        setup = self.env['product.sale.accounting'].search(
            [('company_id', '=', self.env.company.id)],
            limit=1,
        )
        if not setup:
            raise UserError(
                _('Configure Sales Purchase Accounting Setup for this company before using STBL.')
            )
        if self.is_parts_claim:
            if not setup.income_account_stbl_parts or not setup.expense_account_stbl_parts_cogs:
                raise UserError(
                    _('STBL Parts Income and STBL Parts COGS must be set on Sales Purchase Accounting Setup.')
                )
        elif self.is_labour_claim:
            if not setup.income_account_stbl_labour:
                raise UserError(
                    _('STBL Labour Income must be set on Sales Purchase Accounting Setup.')
                )

    def action_post(self):
        self.ensure_one()
        self._check_stbl_accounts_configured()

        new_invoice = self._create_invoice(self._get_invoice_to_repost())
        self.invoice_ids = [(4, new_invoice.id)]

        self.invoice_id = new_invoice.id

        # Create delivery for parts claim order
        if self.is_parts_claim and not self.delivery_ids.filtered(lambda picking: picking.state != 'cancel'):
            self._create_delivery()

        self.state = 'posted'
    # def action_post(self):
    #     self.ensure_one()
    #     # if self.state != 'submit_for_approval':
    #     #     raise UserError("Only draft orders can be posted.")
    #
    #     if self.changed_unit_price_claim_order_line_ids:
    #         if not self.modification_approved and not self.modification_rejected:
    #             raise UserError("Please resolve the changes.")
    #
    #     new_invoice = self._create_invoice()
    #     self.invoice_ids = [(4, new_invoice.id)]
    #
    #     self.invoice_id = new_invoice.id
    #
    #     # Create delivery for parts claim order
    #     if self.is_parts_claim:
    #         self._create_delivery()
    #
    #     self.state = 'posted'

    def _get_invoice_to_repost(self):
        self.ensure_one()
        if self.invoice_id and self.invoice_id.state == 'draft':
            return self.invoice_id
        return self.invoice_ids.filtered(lambda invoice: invoice.state == 'draft').sorted('id')[-1:]

    def _clear_claim_invoice_lines(self, invoice):
        invoice.ensure_one()
        invoice = invoice.with_context(check_move_validity=False)
        aml_fields = self.env['account.move.line']._fields
        cogs_lines = invoice.line_ids.filtered(lambda line: line.display_type == 'cogs')
        if 'cogs_origin_id' in aml_fields:
            cogs_lines |= invoice.line_ids.filtered(lambda line: line.cogs_origin_id)
        lines_to_remove = invoice.invoice_line_ids | cogs_lines
        if lines_to_remove:
            lines_to_remove.unlink()

    def _create_invoice(self, invoice=False):
        parts_claim_income = False
        labour_claim_income = False
        if self.is_parts_claim or self.is_labour_claim:
            company_accounts = self.env['product.sale.accounting'].search(
                [('company_id', '=', self.env.company.id)],
                limit=1,
            )
            if company_accounts:
                if self.is_parts_claim:
                    if self.claim_accounting_mode == 'stbl':
                        parts_claim_income = company_accounts.income_account_stbl_parts
                    else:
                        parts_claim_income = company_accounts.income_account_parts_claim
                if self.is_labour_claim:
                    if self.claim_accounting_mode == 'stbl':
                        labour_claim_income = company_accounts.income_account_stbl_labour
                    else:
                        labour_claim_income = company_accounts.income_account_labour_claim

        invoice_vals = {
            'partner_id': self.partner_id.id,
            'move_type': 'out_invoice',
            'invoice_date': fields.Date.today(),
            'branch_id': self.branch_id.id,
            'invoice_origin': self.name,
            'journal_id': self._get_sales_journal_id(),
            'claim_order_id': self.id,
            'operating_unit_id': self.departments.id,
        }
        if invoice:
            invoice.ensure_one()
            if invoice.state != 'draft':
                raise UserError(_("Only a draft claim invoice can be reposted."))
            write_vals = dict(invoice_vals)
            write_vals.pop('move_type', None)
            invoice.write(write_vals)
            self._clear_claim_invoice_lines(invoice)
        else:
            invoice = self.env['account.move'].create(invoice_vals)

        invoice_line_vals = []
        for line in self.claim_order_line_ids:
            claim_income_account = parts_claim_income or labour_claim_income
            line_vals = {
                'move_id': invoice.id,
                'product_id': line.product_id.id,
                'quantity': line.quantity,
                'price_unit': line.unit_price if line.unit_price else line.total_labour_amt,
                'name': line.product_id.name,
                'branch_id': line.branch_id.id,
                'claim_order_line_id': line.id,
                # 'account_id': line.product_id.categ_id.property_account_income_categ_id.id,
                'account_id': (claim_income_account.id if claim_income_account else line.product_id.categ_id.property_account_income_categ_id.id),
            }
            invoice_line_vals.append((0, 0, line_vals))

        invoice.write({'invoice_line_ids': invoice_line_vals})
        invoice.action_post()

        return invoice

    def _get_sales_journal_id(self):
        """ Get the default sales journal """
        journal = self.env['account.journal'].search([('type', '=', 'sale')], limit=1)
        if not journal:
            raise UserError(_("No sales journal found. Please configure at least one sales journal."))
        return journal.id

    def action_view_invoice(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Invoices',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.invoice_ids.ids)],
            'context': {'create': False},
        }

    def action_print_invoice(self):
        self.ensure_one()
        report = self.env.ref('usl_service_erp.action_report_parts_claim_order_invoice', raise_if_not_found=False)
        if not report:
            raise UserError(_("Claim invoice report action not found."))
        return report.report_action(self)

    def reset_to_draft(self):
        self.ensure_one()
        for line in self.claim_order_line_ids:
            if self.is_parts_claim:
                if line.move_id:
                    line.move_id.is_parts_claimed = True
                else:
                    line.claim_id.is_parts_claimed = True
            elif self.is_labour_claim:
                if line.move_id:
                    line.move_id.is_labour_claimed = True
                elif line.so_id:
                    line.so_id.is_labour_claimed = True
                else:
                    line.claim_id.is_labour_claimed = True
        invoices = self.invoice_id if self.invoice_id else self.invoice_ids
        for invoice in invoices:
            if invoice.state != 'draft':
                invoice.button_draft()
            self.invoice_id = invoice.id

        self.state = 'draft'

    # def create_claim_order(self):
    #     for rec in self:
    #         # Search for existing claim order
    #         get_claim = self.env['stock.picking'].sudo().search([
    #             ('part_line_id', '=', rec.id),
    #             ('is_receive_from_principle', '=', True)
    #         ], limit=1)
    #
    #         # If no existing claim, create one
    #         if not get_claim:
    #             # Create picking with minimal required fields
    #             picking_vals = {
    #                 'picking_type_id': self.env.ref('stock.picking_type_in').id,
    #                 'location_id': self.env.ref('stock.stock_location_suppliers').id,
    #                 'location_dest_id': self.env.ref('stock.stock_location_stock').id,
    #                 'is_receive_from_principle': True,
    #                 'part_line_id': rec.id,
    #             }
    #
    #             # Add optional fields if they exist
    #             if rec.partner_id:
    #                 picking_vals['partner_id'] = rec.partner_id.id
    #             if rec.name:
    #                 picking_vals['origin'] = rec.name
    #             if rec.branch_id:
    #                 picking_vals['branch_id'] = rec.branch_id.id
    #                 picking_vals['dest_branch_id'] = rec.branch_id.id
    #
    #             get_claim = self.env['stock.picking'].sudo().create(picking_vals)
    #
    #             # Add move line
    #             if rec.part_line_id and rec.part_line_id.part_id:
    #                 self.env['stock.move'].create({
    #                     'picking_id': get_claim.id,
    #                     'product_id': rec.part_line_id.part_id.id,
    #                     'product_uom_qty': rec.part_line_id.quantity,
    #                     'product_uom': rec.part_line_id.part_id.uom_id.id,
    #                     'name': rec.part_line_id.part_id.name,
    #                     'location_id': get_claim.location_id.id,
    #                     'location_dest_id': get_claim.location_dest_id.id,
    #                 })
    #
    #         # Try using a simpler return without specifying view
    #         return {
    #             'type': 'ir.actions.act_window',
    #             'name': 'Receive from Principle',
    #             'view_mode': 'form',
    #             'res_model': 'stock.picking',
    #             'res_id': get_claim.id,
    #             'target': 'new',
    #         }

    # def create_claim_order(self):
    #     for rec in self:
    #         # Search for existing claim order
    #         get_claim = self.env['stock.picking'].sudo().search(
    #             [('part_line_id', '=', rec.id)], limit=1)
    #
    #         # Get stock type ID
    #         stock_type_id = False
    #         if rec.part_line_id and rec.part_line_id.stock_type:
    #             stock_type_name = 'Warranty' if rec.part_line_id.stock_type == 'warranty' else 'Non-Warranty'
    #             stock_type_id = self.env['stock.type.config'].sudo().search(
    #                 [('name', 'ilike', stock_type_name)], limit=1
    #             )
    #
    #         # Prepare move line
    #         line_vals = []
    #         if rec.part_line_id and rec.part_line_id.part_id:
    #             line_vals.append((0, 0, {
    #                 'product_id': rec.part_line_id.part_id.id,
    #                 'quantity': rec.part_line_id.quantity,
    #             }))
    #
    #         # Get the view reference
    #         view = self.env.ref('custom_inventory_module.action_receive_from_principle')
    #
    #         # Prepare context values
    #         context = {
    #             'default_partner_id': rec.partner_id.id if rec.partner_id else False,
    #             'default_origin': rec.name or '',
    #             'default_location_id': rec.part_line_id.warehouse_location.id or '',
    #             'default_location_dest_id': rec.part_line_id.warehouse_location.id or '',
    #             'default_branch_id': rec.branch_id.id if rec.branch_id else False,
    #             'default_dest_branch_id': rec.branch_id.id if rec.branch_id else False,
    #             'default_is_receive_from_principle': True,
    #             'default_move_ids_without_package': line_vals,
    #         }
    #
    #         # Add stock_type_id if exists
    #         if stock_type_id:
    #             context['default_stock_type_id'] = stock_type_id.id
    #
    #         # If no existing claim, we need to create one first
    #         if not get_claim:
    #             # You might need to create the stock.picking first
    #             picking_vals = {
    #                 'partner_id': rec.partner_id.id if rec.partner_id else False,
    #                 'origin': rec.name or '',
    #                 'location_id': rec.part_line_id.warehouse_location.id or '',
    #                 'location_dest_id': rec.part_line_id.warehouse_location.id or '',
    #                 'branch_id': rec.branch_id.id if rec.branch_id else False,
    #                 'dest_branch_id': rec.branch_id.id if rec.branch_id else False,
    #                 'is_receive_from_principle': True,
    #                 'part_line_id': rec.id,
    #             }
    #             if stock_type_id:
    #                 picking_vals['stock_type_id'] = stock_type_id.id
    #
    #             get_claim = self.env['stock.picking'].sudo().create(picking_vals)
    #
    #         return {
    #             'type': 'ir.actions.act_window',
    #             'name': 'Receive from Principle',
    #             'view_mode': 'form',
    #             'res_model': 'stock.picking',
    #             'views': [(view.id, 'form')],
    #             'view_id': view.id,
    #             'res_id': get_claim.id,
    #             'target': 'new',
    #             'context': context,
    #         }

    def compute_claim_order(self):
        for record in self:
            record.claim_count = self.env['stock.picking'].search_count([('origin', '=', self.name)])

    def _create_delivery(self):
        """Create a delivery (stock picking) for the parts claim order"""
        self.ensure_one()

        # Get the stock type id
        stock_type = self.env['stock.type.config'].search([('name', 'ilike', 'Returnable Damage')],limit=1)
        # Search for the picking type where the destination location's stock_type matches
        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'outgoing'),
            ('warehouse_id.stock_type', '=', stock_type.id),
            ('warehouse_id.is_returnable_warehouse', '=', True),
            ('warehouse_id.is_engineering_warehouse', '=', False),
            ('warehouse_id.company_id', '=', self.env.company.id)
        ], limit=1)

        if not picking_type:
            raise UserError(_("No outgoing picking type found. Please configure one."))

        # Get source and destination locations
        location_id = self.env.ref('stock.stock_location_stock').id
        location_dest_id = self.partner_id.property_stock_customer.id if self.partner_id.property_stock_customer else self.env.ref('stock.stock_location_customers').id

        # Create the picking
        picking_vals = {
            'stock_type_id': stock_type.id,
            'picking_type_id': picking_type.id,
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'location_id': location_id,
            'location_dest_id': location_dest_id,
            'branch_id': self.branch_id.id,
            'parts_claim_order_id': self.id,
            'move_ids_without_package': [],
        }

        # Prepare move lines from claim order lines
        move_lines = []
        for line in self.claim_order_line_ids:
            move_lines.append((0, 0, {
                'product_id': line.product_id.id,
                'product_uom_qty': line.quantity,
                'product_uom': line.product_id.uom_id.id,
                'name': line.product_id.name,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
            }))

        picking_vals['move_ids_without_package'] = move_lines

        picking = self.env['stock.picking'].create(picking_vals)
        return picking

    def action_view_delivery(self):
        """Action to view related deliveries"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Deliveries'),
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'domain': [('parts_claim_order_id', '=', self.id)],
            'context': {'create': False},
        }
