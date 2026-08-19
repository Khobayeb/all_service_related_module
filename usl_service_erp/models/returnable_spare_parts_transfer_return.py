from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero


class ReturnableSparePartsTransferReturn(models.Model):
    _inherit = "stock.picking"

    nspr_spare_parts_transfer_return = fields.Boolean(default=False)

    excluded_nspr_ids_return = fields.Many2many(
        'nspr.parts.transfer',
        'stock_picking_excluded_nspr_return_rel',
        'picking_id',
        'nspr_parts_transfer_id',
        compute="_compute_excluded_nspr_ids_return",
        store=False,
        help="NSPR IDs that are already used in other transfer returns",
    )

    eligible_nspr_ids_return = fields.Many2many(
        'nspr.parts.transfer',
        'stock_picking_eligible_nspr_return_rel',
        'picking_id',
        'nspr_parts_transfer_id',
        compute='_compute_eligible_nspr_ids_return',
        store=False,
        help="NSPR from done Returnable Parts Transfer at the selected source location",
    )

    nspr_no_return = fields.Many2many(
        'nspr.parts.transfer',
        'stock_picking_nspr_return_rel',
        'picking_id',
        'nspr_parts_transfer_id',
        string="NSPR No.",
        domain="[('id', 'in', eligible_nspr_ids_return), "
               "('id', 'not in', excluded_nspr_ids_return)]",
    )

    is_partner_user_return = fields.Boolean(
        compute='_compute_is_partner_user_return',
        store=False,
    )

    is_nspr_transfer_return_approver = fields.Boolean(
        compute='_compute_is_nspr_transfer_return_approver',
    )

    default_rma_partner_return = fields.Many2many(
        'res.partner',
        'stock_picking_rma_partner_return_rel',
        'picking_id',
        'partner_id',
        compute="get_default_rma_partner_return",
    )

    @api.depends('transfer_to_branch')
    def get_default_rma_partner_return(self):
        for rec in self:
            if rec.nspr_spare_parts_transfer_return:
                get_rma_ou = self.env['operating.unit'].sudo().search(
                    [('is_fd_dept', '=', True)], limit=1
                )
                branch_wise_users = self.env['res.users']
                users = self.env['res.users'].sudo().search([])
                if get_rma_ou:
                    branch_wise_users = users.filtered(
                        lambda user: (
                            rec.transfer_to_branch.id in user.branch_ids.ids
                            or rec.transfer_to_branch.id == user.branch_id.id
                        )
                        and (
                            get_rma_ou.id in user.operating_unit_ids.ids
                            or get_rma_ou.id == user.default_operating_unit_id.id
                        )
                    )
                else:
                    branch_wise_users = users.filtered(
                        lambda user: (
                            rec.transfer_to_branch.id in user.branch_ids.ids
                            or rec.transfer_to_branch.id == user.branch_id.id
                        )
                    )

                rec.default_rma_partner_return = branch_wise_users.partner_id.ids

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)

        if self.env.context.get('use_fd_department_default_return'):
            destination_department = self.env['operating.unit'].sudo().search(
                [('is_fd_dept', '=', True)],
                limit=1,
            )
            if destination_department:
                res['operating_unit_dest_id'] = destination_department.id

        return res

    def _get_returnable_stock_location(self, branch):
        if not branch:
            return self.env['stock.location']
        warehouse = self.env['stock.warehouse'].search([
            ('is_returnable_warehouse', '=', True),
            ('branch_id', '=', branch.id),
            ('company_id', '=', self.env.company.id),
        ], limit=1)
        return warehouse.lot_stock_id if warehouse else self.env['stock.location']

    def _get_done_transfer_pickings_for_nspr(self):
        """Done transfers for this return: from branch + stock at source location."""
        domain = [
            ('nspr_spare_parts_transfer', '=', True),
            ('state', '=', 'done'),
        ]
        if self.transfer_to_branch:
            domain.append(('branch_id', '=', self.transfer_to_branch.id))
        if self.location_id:
            domain.append(('location_dest_id', '=', self.location_id.id))
        return self.env['stock.picking'].search(domain)

    def _get_eligible_nspr_for_return(self):
        self.ensure_one()
        if not self.nspr_spare_parts_transfer_return:
            return self.env['nspr.parts.transfer']
        if not self.transfer_to_branch or not self.location_id:
            return self.env['nspr.parts.transfer']
        return self._get_done_transfer_pickings_for_nspr().mapped('nspr_no')

    @api.depends(
        'location_id',
        'location_dest_id',
        'branch_id',
        'transfer_to_branch',
        'nspr_spare_parts_transfer_return',
    )
    def _compute_eligible_nspr_ids_return(self):
        for rec in self:
            rec.eligible_nspr_ids_return = rec._get_eligible_nspr_for_return()

    @api.depends('nspr_spare_parts_transfer_return')
    def _compute_excluded_nspr_ids_return(self):
        for rec in self:
            used_nspr = self.env['stock.picking'].search([
                ('id', '!=', rec.id),
                ('nspr_no_return', '!=', False),
                ('nspr_spare_parts_transfer_return', '=', True),
            ]).mapped('nspr_no_return')
            rec.excluded_nspr_ids_return = used_nspr

    def _compute_is_partner_user_return(self):
        for record in self:
            record.is_partner_user_return = (
                record.partner_id == self.env.user.partner_id
            )

    def _compute_is_nspr_transfer_return_approver(self):
        for rec in self:
            rec.is_nspr_transfer_return_approver = False
            get_rma_ou = self.env['operating.unit'].sudo().search(
                [('is_fd_dept', '=', True)], limit=1
            )
            branch_wise_users = self.env['res.users']
            users = self.env['res.users'].sudo().search([])
            if get_rma_ou:
                branch_wise_users = users.filtered(
                    lambda user: (
                        rec.transfer_to_branch.id in user.branch_ids.ids
                        or rec.transfer_to_branch.id == user.branch_id.id
                    )
                    and (
                        get_rma_ou.id in user.operating_unit_ids.ids
                        or get_rma_ou.id == user.default_operating_unit_id.id
                    )
                )
            if self.env.user.id in branch_wise_users.ids:
                rec.is_nspr_transfer_return_approver = True

            from_branch_users = users.filtered(
                lambda user: (
                    rec.branch_id.id in user.branch_ids.ids
                    or rec.branch_id.id == user.branch_id.id
                )
            )
            if self.env.user.id in from_branch_users.ids:
                rec.is_nspr_transfer_return_approver = False

    def action_spare_parts_transfer_return_permission(self):
        form_id = self.env.ref(
            'usl_service_erp.returnable_spare_parts_transfer_return_form'
        ).id
        tree_id = self.env.ref(
            'usl_service_erp.returnable_spare_parts_transfer_return_tree'
        ).id
        user = self.env['res.users'].browse(self._context.get('uid'))
        destination_department = self.env['operating.unit'].sudo().search(
            [('is_fd_dept', '=', True)], limit=1
        )

        return {
            'type': 'ir.actions.act_window',
            'name': _('Returnable Parts Transfer Return'),
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('nspr_spare_parts_transfer_return', '=', True)],
            'views': [(tree_id, 'list'), (form_id, 'form')],
            'target': 'current',
            'context': {
                'default_partner_id': user.partner_id.id,
                'domain_partner_id': [('customer_rank', '>', 0)],
                'default_nspr_spare_parts_transfer_return': True,
                'default_operating_unit_dest_id': destination_department.id,
                'nspr_spare_parts_transfer_return': True,
                'search_default_nspr_spare_parts_transfer_return': True,
                'operating_unit_dest_id': destination_department.id,
            },
        }

    def _refresh_nspr_return_lines(self, clear_nspr=False):
        """Rebuild operation lines when branch/location changes."""
        if not self.nspr_spare_parts_transfer_return:
            return
        if clear_nspr:
            self.nspr_no_return = [(5, 0, 0)]
            self.move_ids_without_package = [(5, 0, 0)]
            return
        if self.nspr_no_return:
            self.move_ids_without_package = [(5, 0, 0)] + self._prepare_return_move_lines_from_nspr()
        else:
            self.move_ids_without_package = [(5, 0, 0)]

    @api.onchange('branch_id')
    def _onchange_branch_id_return(self):
        if not self.nspr_spare_parts_transfer_return:
            return
        if self.branch_id and not self.transfer_to_branch:
            self.location_id = self._get_returnable_stock_location(self.branch_id)
        self._refresh_nspr_return_lines()

    @api.onchange('transfer_to_branch')
    def _onchange_transfer_to_branch_return(self):
        if not self.nspr_spare_parts_transfer_return:
            return
        if self.transfer_to_branch:
            self.location_dest_id = self._get_returnable_stock_location(
                self.transfer_to_branch
            )
            last_transfer = self.env['stock.picking'].search([
                ('nspr_spare_parts_transfer', '=', True),
                ('state', '=', 'done'),
                ('branch_id', '=', self.transfer_to_branch.id),
            ], order='id desc', limit=1)
            if last_transfer.location_dest_id:
                self.location_id = last_transfer.location_dest_id
        self._refresh_nspr_return_lines(clear_nspr=True)

    @api.onchange('picking_type_id', 'partner_id')
    def _onchange_picking_type_return(self):
        if not self.nspr_spare_parts_transfer_return:
            return
        if self.branch_id:
            self.location_id = self._get_returnable_stock_location(self.branch_id)
        if self.transfer_to_branch:
            self.location_dest_id = self._get_returnable_stock_location(
                self.transfer_to_branch
            )

    @api.onchange('location_id', 'location_dest_id')
    def _onchange_location_id_nspr_return(self):
        if not self.nspr_spare_parts_transfer_return:
            return
        self._refresh_nspr_return_lines()

    @api.onchange('nspr_spare_parts_transfer_return')
    def _onchange_nspr_spare_parts_transfer_return(self):
        if self.nspr_spare_parts_transfer_return:
            transfer_to_branch_status = self.env['repair.status'].sudo().search(
                [('repair_status', 'ilike', 'Transfer To Branch')],
                limit=1,
            )
            if transfer_to_branch_status:
                self.destination_type = transfer_to_branch_status
            self._set_is_dept_show()
            self._onchange_destination_type()
            if self.transfer_to_branch:
                self._onchange_transfer_to_branch_return()
            elif self.branch_id:
                self._onchange_branch_id_return()

    def _get_transfer_picking_for_nspr(self, nspr):
        self.ensure_one()
        domain = [
            ('nspr_spare_parts_transfer', '=', True),
            ('state', '=', 'done'),
            ('nspr_no', 'in', nspr.ids),
        ]
        if self.transfer_to_branch:
            domain.append(('branch_id', '=', self.transfer_to_branch.id))
        pickings = self.env['stock.picking'].search(domain, order='id desc')
        if self.location_id:
            pickings = pickings.filtered(
                lambda p: p.location_dest_id == self.location_id
            )
        return pickings[:1]

    def _get_moves_for_nspr_return(self, nspr, transfer_picking):
        """Only moves for this NSPR — never all products from the transfer picking."""
        moves = self.env['stock.move']
        if transfer_picking:
            moves = transfer_picking.move_ids_without_package.filtered(
                lambda m: m.nspr_no_id == nspr
            )
            if not moves and nspr in transfer_picking.nspr_no and len(transfer_picking.nspr_no) == 1:
                moves = transfer_picking.move_ids_without_package
        if not moves and nspr.picking_id:
            moves = nspr.picking_id.move_ids_without_package
        return moves

    def _prepare_return_move_lines_from_nspr(self):
        self.ensure_one()
        line_vals = []
        for nspr in self.nspr_no_return:
            transfer_picking = self._get_transfer_picking_for_nspr(nspr)
            for move in self._get_moves_for_nspr_return(nspr, transfer_picking):
                serial_ids = move.nspr_serial_ids.ids or move.lot_ids.ids
                source_loc = (
                    self.location_id.id
                    or (transfer_picking.location_dest_id.id if transfer_picking else move.location_dest_id.id)
                )
                dest_loc = (
                    self.location_dest_id.id
                    or (transfer_picking.location_id.id if transfer_picking else move.location_id.id)
                )
                max_qty = move.product_uom_qty
                line_vals.append((0, 0, {
                    'product_id': move.product_id.id,
                    'description_picking': move.description_picking,
                    'name': move.name,
                    'product_uom_qty': max_qty,
                    'nspr_return_max_qty': max_qty,
                    'picking_type_id': self.picking_type_id.id or move.picking_type_id.id,
                    'product_uom': move.product_uom.id,
                    'location_id': source_loc,
                    'location_dest_id': dest_loc,
                    'branch_id': self.transfer_to_branch.id or self.branch_id.id,
                    'nspr_serial_ids': [(6, 0, serial_ids)],
                    'nspr_no_id': nspr.id,
                }))
        return line_vals

    @api.onchange('nspr_no_return')
    def _onchange_nspr_no_return(self):
        if not self.nspr_spare_parts_transfer_return:
            return
        if not self.nspr_no_return:
            self.move_ids_without_package = [(5, 0, 0)]
            return
        self.move_ids_without_package = [(5, 0, 0)] + self._prepare_return_move_lines_from_nspr()

    def button_validate(self):
        res = super().button_validate()
        for rec in self:
            if (
                rec.custom_operation_transfer
                and rec.state == 'done'
                and rec.nspr_spare_parts_transfer_return
            ):
                for so in rec.service_order_id:
                    if so.repair_status1.repair_status == 'Initial':
                        so.repair_status1 = self.env['repair.status'].sudo().search([
                            ('transection_type', '=', self.env['transection.type'].sudo().search([
                                ('name', '=ilike', 'pending%'),
                            ], limit=1).id),
                        ], limit=1, order="sequence asc").id
        return res

    @api.constrains('nspr_spare_parts_transfer_return', 'nspr_no_return')
    def _check_nspr_no_return_required(self):
        for record in self:
            if record.nspr_spare_parts_transfer_return and not record.nspr_no_return:
                raise ValidationError(
                    "NSPR No. is required when Spare Parts Transfer Return is enabled."
                )

            if record.nspr_spare_parts_transfer_return and record.nspr_no_return:
                if not record.transfer_to_branch or not record.location_dest_id:
                    raise ValidationError(
                        "To Branch and Destination Location are required before selecting NSPR No."
                    )
                if not record.location_id:
                    raise ValidationError(
                        "Source Location is required before selecting NSPR No."
                    )
                eligible = record._get_eligible_nspr_for_return()
                invalid_nspr = record.nspr_no_return - eligible
                if invalid_nspr:
                    raise ValidationError(
                        "Selected NSPR is not available for the chosen Source Location "
                        "or was not transferred on a completed Returnable Parts Transfer."
                    )
                existing_records = self.search([
                    ('nspr_no_return', 'in', record.nspr_no_return.ids),
                    ('id', '!=', record.id),
                    ('nspr_spare_parts_transfer_return', '=', True),
                ])
                if existing_records:
                    raise ValidationError(
                        "Another record already exists with the same NSPR No."
                    )

    def action_confirm_nspr_return(self):
        for rec in self:
            rec.action_confirm()
            if rec.nspr_spare_parts_transfer_return:
                for move in rec.move_ids_without_package:
                    if move.product_id.tracking == 'serial':
                        move._do_unreserve()
                        move.move_line_ids.unlink()

                        if len(move.nspr_serial_ids) != int(move.product_uom_qty):
                            raise UserError(_(
                                'Product %s requires %s serial numbers '
                                'but %s are defined.'
                            ) % (
                                move.product_id.name,
                                int(move.product_uom_qty),
                                len(move.nspr_serial_ids),
                            ))

                        for lot in move.nspr_serial_ids:
                            quant = rec.env['stock.quant'].search([
                                ('product_id', '=', move.product_id.id),
                                ('lot_id', '=', lot.id),
                                ('location_id', '=', move.location_id.id),
                                ('quantity', '>', 0),
                            ], limit=1)

                            if not quant:
                                raise UserError(_(
                                    'Serial number %s for product %s '
                                    'is not available in location %s'
                                ) % (
                                    lot.name,
                                    move.product_id.name,
                                    move.location_id.name,
                                ))

                            rec.env['stock.quant']._update_reserved_quantity(
                                product_id=move.product_id,
                                location_id=move.location_id,
                                quantity=-1,
                                lot_id=lot,
                                package_id=None,
                                owner_id=None,
                                strict=True,
                            )

                            rec.env['stock.move.line'].create({
                                'move_id': move.id,
                                'picking_id': rec.id,
                                'product_id': move.product_id.id,
                                'product_uom_id': move.product_uom.id,
                                'location_id': move.location_id.id,
                                'location_dest_id': move.location_dest_id.id,
                                'lot_id': lot.id,
                                'quantity': 1.0,
                            })
                    elif move.product_id.tracking == 'none':
                        move._do_unreserve()
                        move.move_line_ids.unlink()

                        quants = rec.env['stock.quant'].search([
                            ('product_id', '=', move.product_id.id),
                            ('location_id', '=', move.location_id.id),
                            ('quantity', '>', 0),
                        ])

                        if not quants:
                            raise UserError(_(
                                'Product %s is not available '
                                'in location %s'
                            ) % (
                                move.product_id.name,
                                move.location_id.name,
                            ))

                        total_available = sum(
                            q.quantity - q.reserved_quantity for q in quants
                        )

                        if total_available < move.product_uom_qty:
                            raise UserError(_(
                                'Not enough stock for product %s. '
                                'Available: %s, Required: %s'
                            ) % (
                                move.product_id.name,
                                total_available,
                                move.product_uom_qty,
                            ))

                        remaining_qty = move.product_uom_qty
                        for q in quants:
                            if remaining_qty <= 0:
                                break

                            available = q.quantity - q.reserved_quantity
                            if available <= 0:
                                continue

                            reserve_qty = min(available, remaining_qty)

                            rec.env['stock.quant']._update_reserved_quantity(
                                product_id=move.product_id,
                                location_id=move.location_id,
                                quantity=-reserve_qty,
                                lot_id=None,
                                package_id=None,
                                owner_id=None,
                                strict=False,
                            )

                            remaining_qty -= reserve_qty

                        rec.env['stock.move.line'].create({
                            'move_id': move.id,
                            'picking_id': rec.id,
                            'product_id': move.product_id.id,
                            'product_uom_id': move.product_uom.id,
                            'location_id': move.location_id.id,
                            'location_dest_id': move.location_dest_id.id,
                            'lot_id': False,
                            'quantity': move.product_uom_qty,
                        })


class ReturnableSparePartsTransferReturnMove(models.Model):
    _inherit = 'stock.move'

    nspr_return_max_qty = fields.Float(
        string='Max Return Qty',
        digits='Product Unit of Measure',
        copy=False,
        help='Original demand from transfer/NSPR; return demand cannot exceed this.',
    )

    @api.onchange('product_uom_qty')
    def _onchange_nspr_return_demand_qty(self):
        for move in self:
            if not move.picking_id.nspr_spare_parts_transfer_return:
                continue
            if not move.nspr_return_max_qty:
                continue
            rounding = move.product_uom.rounding
            if float_compare(
                move.product_uom_qty,
                move.nspr_return_max_qty,
                precision_rounding=rounding,
            ) > 0:
                return {
                    'warning': {
                        'title': _('Quantity too high'),
                        'message': _(
                            'Demand for %(product)s cannot be higher than %(max)s '
                            '(original transfer quantity).',
                            product=move.product_id.display_name,
                            max=move.nspr_return_max_qty,
                        ),
                    },
                }

    @api.constrains('product_uom_qty', 'nspr_return_max_qty')
    def _check_nspr_return_demand_qty(self):
        for move in self:
            picking = move.picking_id
            if not picking or not picking.nspr_spare_parts_transfer_return:
                continue
            if not move.nspr_return_max_qty:
                continue
            rounding = move.product_uom.rounding
            if float_is_zero(move.product_uom_qty, precision_rounding=rounding):
                raise ValidationError(_(
                    'Demand quantity must be greater than zero for %(product)s.',
                    product=move.product_id.display_name,
                ))
            if float_compare(
                move.product_uom_qty,
                move.nspr_return_max_qty,
                precision_rounding=rounding,
            ) > 0:
                raise ValidationError(_(
                    'Demand for %(product)s cannot be higher than %(max)s '
                    '(original transfer quantity). You may decrease the quantity only.',
                    product=move.product_id.display_name,
                    max=move.nspr_return_max_qty,
                ))
