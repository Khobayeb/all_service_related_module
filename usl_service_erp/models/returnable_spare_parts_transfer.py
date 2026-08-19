from email.policy import default

from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
# from odoo.tools.populate import compute


class ReturnableSparePartsTransfer(models.Model):
    _inherit = "stock.picking"

    nspr_spare_parts_transfer = fields.Boolean(default=False)
    # nspr_no = fields.Many2many('nspr.parts.transfer', string="NSPR No.",
    #                            domain="['&',('picking_id.non_serial_custom','=',True),('picking_id.state','=','done')]")
    # excluded_nspr_ids = fields.Many2many(
    #     'nspr.parts.transfer',
    #     compute="_compute_excluded_nspr_ids",
    #     store=False
    # )

    #
    # nspr_no = fields.Many2many(
    #     'nspr.parts.transfer',
    #     string="NSPR No.",
    #     domain=lambda self: [
    #         ('id', 'not in', self._compute_excluded_nspr_ids()),
    #         ('picking_id.non_serial_custom', '=', True),
    #         ('picking_id.state', '=', 'done'),
    #         ('picking_id.name', 'ilike', '%NSPR%'),
    #     ]
    # )

    excluded_nspr_ids = fields.Many2many(
        'nspr.parts.transfer',
        compute="_compute_excluded_nspr_ids",
        store=False,
        help="NSPR IDs that are already used in other transfers"
    )

    nspr_no = fields.Many2many(
        'nspr.parts.transfer',
        string="NSPR No.",
        domain="[('id', 'not in', excluded_nspr_ids),"
               "('picking_id.non_serial_custom', '=', True),"
               "('picking_id.state', 'in', ['done', 'cancel']),"
               "('picking_id.name', 'ilike', '%NSPR%')]"
    )


    is_partner_user = fields.Boolean(compute='_compute_is_partner_user', store=False)

    is_nspr_transfer_approver = fields.Boolean(compute='_compute_is_nspr_approver')

    default_rma_partner=fields.Many2many('res.partner',compute="get_default_rma_partner")
    # state_for_ar = fields.Selection([
    #     ('draft', 'Draft'),
    #     ('submitted_for_approval', 'Submitted For Approval'),
    #     ('waiting', 'Waiting'),
    #     ('approved', 'Approved'),
    #     ('confirmed', 'Confirmed'),
    #     ('assigned', 'Assigned'),
    #     ('allocate', 'Allocated'),
    #     ('done', 'Done'),
    #     ('cancel', 'Cancelled')
    # ], string="AR Status", compute="_compute_state_for_ar", store=True)

    @api.depends('transfer_to_branch')
    def get_default_rma_partner(self):
        for rec in self:
            if rec.nspr_spare_parts_transfer:
                get_rma_ou=self.env['operating.unit'].sudo().search([('is_fd_dept','=',True)],limit=1)
                branch_wise_users=self.env['res.users']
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

                rec.default_rma_partner=branch_wise_users.partner_id.ids


    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)

        if self.env.context.get('use_fd_department_default'):
            destination_department = self.env['operating.unit'].sudo().search(
                [('is_fd_dept', '=', True)],
                limit=1
            )
            if destination_department:
                res['operating_unit_dest_id'] = destination_department.id

        return res

    @api.depends('nspr_spare_parts_transfer')
    def _compute_excluded_nspr_ids(self):
        for rec in self:
            # Get all NSPR that have been transferred in other pickings
            used_nspr = self.env['stock.picking'].search([
                ('id', '!=', rec.id),
                ('nspr_no', '!=', False),
                ('nspr_spare_parts_transfer', '=', True),
                ('state', '!=', 'cancel'),
            ]).mapped('nspr_no')
            rec.excluded_nspr_ids = used_nspr
            # return used_nspr.ids or []


    # @api.depends('nspr_spare_parts_transfer')
    # def _compute_excluded_nspr_ids(self):
    #     """Compute NSPR IDs that are already used in other transfers."""
    #     for rec in self:
    #         # Initialize with empty recordset
    #         rec.excluded_nspr_ids = self.env['nspr.parts.transfer']
    #
    #         if rec.nspr_spare_parts_transfer:
    #             # Get all NSPR that have been transferred in other pickings
    #             # excluding the current picking if it exists
    #             domain = [
    #                 ('picking_id.nspr_no', '!=', False),
    #                 ('picking_id.nspr_spare_parts_transfer', '=', True),
    #             ]
    #
    #             # If this is an existing record, exclude it from the search
    #             if rec.id:
    #                 domain.append(('picking_id.id', '!=', rec.id))
    #
    #             # Search for pickings with NSPR transfers
    #             used_pickings = self.env['stock.picking'].search(domain)
    #
    #             # Get all NSPR IDs from those pickings
    #             if used_pickings:
    #                 used_nspr_ids = used_pickings.mapped('nspr_no').ids
    #                 rec.excluded_nspr_ids = [(6, 0, used_nspr_ids)]
    #             else:
    #                 rec.excluded_nspr_ids = [(6, 0, [])]

    def _compute_is_partner_user(self):
        for record in self:
            record.is_partner_user = record.partner_id == self.env.user.partner_id

    def _compute_is_nspr_approver(self):
        for rec in self:
            rec.is_nspr_transfer_approver = False
            get_rma_ou = self.env['operating.unit'].sudo().search([('is_fd_dept', '=', True)], limit=1)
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
                rec.is_nspr_transfer_approver=True

            from_branch_users = users.filtered(
                lambda user: (
                                     rec.branch_id.id in user.branch_ids.ids
                                     or rec.branch_id.id == user.branch_id.id
                             )
            )
            if self.env.user.id in from_branch_users.ids:
                rec.is_nspr_transfer_approver=False



    def action_spare_parts_transfer_permission(self):
        # warehouse_rec = self.env['stock.warehouse'].search([('','',)])

        form_id = self.env.ref('usl_service_erp.returnable_spare_parts_transfer_form').id
        tree_id = self.env.ref('usl_service_erp.returnable_spare_parts_transfer_tree').id
        user = self.env['res.users'].browse(self._context.get('uid'))
        destination_department = self.env['operating.unit'].sudo().search([('is_fd_dept','=',True)],limit=1)

        return {
            'type': 'ir.actions.act_window',
            'name': _('Returnable Parts Transfer'),
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('nspr_spare_parts_transfer', '=', True)],
            'views': [(tree_id, 'list'), (form_id, 'form')],
            'target': 'current',
            'context': {
                'default_partner_id': user.partner_id.id,  # prefill field
                'domain_partner_id': [('customer_rank', '>', 0)],  # restrict partner field domain
                'default_nspr_spare_parts_transfer': True,  # restrict partner field domain
                'default_operating_unit_dest_id': destination_department.id,
                'nspr_spare_parts_transfer': True,
                'search_default_nspr_spare_parts_transfer': True,
                'operating_unit_dest_id': destination_department.id,
            }
        }
        # if self.env.user.has_group('base.group_system'):
        #     return {
        #         'type': 'ir.actions.act_window',
        #         'name': _('Returnable Parts Transfer'),
        #         'view_mode': 'list,form',
        #         'res_model': 'stock.picking',
        #         'domain': [('nspr_spare_parts_transfer','=',True)],
        #         'views': [(tree_id, 'list'), (form_id, 'form')],
        #         'target': 'current',
        #         'context': {
        #             'default_partner_id': user.partner_id.id,  # prefill field
        #             'domain_partner_id': [('customer_rank', '>', 0)],  # restrict partner field domain
        #             'default_nspr_spare_parts_transfer': True,  # restrict partner field domain
        #             'default_operating_unit_dest_id' : destination_department.id,
        #         }
        #     }
        # else:
        #     return {
        #         'type': 'ir.actions.act_window',
        #         'name': _('Returnable Parts Transfer'),
        #         'view_mode': 'list,form',
        #         'res_model': 'stock.picking',
        #         'domain': [('partner_id','=',user.partner_id.id),('nspr_spare_parts_transfer','=',True)],
        #         'views': [(tree_id, 'list'), (form_id, 'form')],
        #         'target': 'current',
        #     }


    @api.onchange('picking_type_id', 'partner_id')
    def _onchange_picking_type(self):
        # Use a flag to prevent re-entry
        if not self.nspr_spare_parts_transfer:
            return
        else:
            location_warehouses = self.env['stock.warehouse'].search([
                ('is_returnable_warehouse', '=', True),
                ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.env.company.id)
            ])
            if location_warehouses:
                location_ids = location_warehouses.mapped('lot_stock_id').ids
                self.location_id = location_ids[0] if location_ids else False
            current_location_dest_id = self.location_dest_id
            destination_warehouses = self.env['stock.warehouse'].search([
                ('is_returnable_warehouse', '=', True),
                ('branch_id', '=', self.transfer_to_branch.id),
                ('company_id', '=', self.env.company.id)
            ])
            if destination_warehouses and current_location_dest_id != destination_warehouses[0]:
                location_ids = destination_warehouses.mapped('lot_stock_id').ids
                self.location_dest_id = location_ids[0]

    # @api.onchange('partner_id')
    # def _onchange_partner_id(self):
    #     if self.nspr_spare_parts_transfer:
    #         location_warehouses = self.env['stock.warehouse'].search([
    #             ('is_returnable_warehouse', '=', True),
    #             ('branch_id', '=', self.branch_id.id),
    #             ('company_id', '=', self.env.company.id)
    #         ])
    #         if location_warehouses:
    #             location_ids = location_warehouses.mapped('lot_stock_id').ids
    #             self.location_id = location_ids[0] if location_ids else False
    #         destination_warehouses = self.env['stock.warehouse'].search([
    #             ('is_returnable_warehouse', '=', True),
    #             ('branch_id', '=', self.transfer_to_branch.id),
    #             ('company_id', '=', self.env.company.id)
    #         ])
    #         if destination_warehouses:
    #             location_ids = destination_warehouses.mapped('lot_stock_id').ids
    #             self.location_dest_id = location_ids[0] if location_ids else False


    @api.onchange('nspr_spare_parts_transfer')
    def _onchange_nspr_spare_parts_transfer(self):
        if self.nspr_spare_parts_transfer:
            transfer_to_branch_status = self.env['repair.status'].sudo().search(
                [('repair_status', 'ilike', 'Transfer To Branch')],
                limit=1
            )
            if transfer_to_branch_status:
                self.destination_type = transfer_to_branch_status
            self._set_is_dept_show()
            self._onchange_destination_type()


    @api.onchange('nspr_no')
    def _onchange_nspr_no(self):
        if not self.nspr_no:
            self.move_ids_without_package = [(5, 0, 0)]
        else:
            self.move_ids_without_package = [(5, 0, 0)]
            new_move_lines = []
            for nspr in self.nspr_no:
                for move in nspr.picking_id.move_ids_without_package:
                    new_move_lines.append((0, 0, {
                        'product_id': move.product_id.id,
                        'description_picking': move.description_picking,
                        'name': move.name,
                        'product_uom_qty': move.product_uom_qty,
                        'picking_type_id': move.picking_type_id.id,
                        'product_uom': move.product_uom.id,
                        'location_id': move.location_id.id,
                        'location_dest_id': move.location_dest_id.id,
                        'branch_id': move.branch_id.id,
                        'nspr_serial_ids':[(6,0,move.lot_ids.ids)],
                        'nspr_no_id':nspr.id
                    }))
            self.move_ids_without_package = new_move_lines

    def button_validate(self):
        res = super(ReturnableSparePartsTransfer, self).button_validate()
        for rec in self:
            if rec.custom_operation_transfer and rec.state == 'done':
                for so in rec.service_order_id:
                    if so.repair_status1.repair_status == 'Initial':
                        so.repair_status1 = self.env['repair.status'].sudo().search([
                            ('transection_type', '=', self.env['transection.type'].sudo().search([
                                ('name', '=ilike', 'pending%')
                            ], limit=1).id)], limit=1, order="sequence asc").id
        return res

    @api.constrains('nspr_spare_parts_transfer', 'nspr_no')
    def _check_nspr_no_required(self):
        for record in self:
            if record.nspr_spare_parts_transfer and not record.nspr_no:
                raise ValidationError("NSPR No. is required when Spare Parts Transfer is enabled.")

            # Check for uniqueness of NSPR No. (ignore cancelled transfers).
            if record.nspr_spare_parts_transfer and record.nspr_no:
                existing_records = self.search([
                    ('nspr_no', 'in', record.nspr_no.ids),
                    ('id', '!=', record.id),
                    ('nspr_spare_parts_transfer', '=', True),
                    ('state', '!=', 'cancel'),
                ])
                if existing_records:
                    raise ValidationError("Another record already exists with the same NSPR No.")

    def action_confirm_nspr(self):
        for rec in self:
            rec.action_confirm()
            if rec.nspr_spare_parts_transfer:
                for move in rec.move_ids_without_package:
                    if move.product_id.tracking=='serial':
                        # Step 1: Unreserve default reservation
                        move._do_unreserve()

                        # Step 2: Remove existing move lines
                        move.move_line_ids.unlink()

                        # Step 3: Validate serial count
                        if len(move.nspr_serial_ids) != int(move.product_uom_qty):
                            raise UserError(_(
                                'Product %s requires %s serial numbers '
                                'but %s are defined.'
                            ) % (
                                                move.product_id.name,
                                                int(move.product_uom_qty),
                                                len(move.nspr_serial_ids),
                                            ))

                        # Step 4: Reserve each predefined serial
                        for lot in move.nspr_serial_ids:

                            # Check serial availability in source location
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

                            # Step 5: Reserve in stock.quant (Odoo 18 signature)
                            rec.env['stock.quant']._update_reserved_quantity(
                                product_id=move.product_id,
                                location_id=move.location_id,
                                quantity=-1,
                                lot_id=lot,
                                package_id=None,
                                owner_id=None,
                                strict=True,
                            )

                            # Step 6: Create move line (Odoo 18 field names)
                            rec.env['stock.move.line'].create({
                                'move_id': move.id,
                                'picking_id': rec.id,
                                'product_id': move.product_id.id,
                                'product_uom_id': move.product_uom.id,
                                'location_id': move.location_id.id,
                                'location_dest_id': move.location_dest_id.id,
                                'lot_id': lot.id,
                                'quantity': 1.0, # ✅ still exists in 18
                            })
                    elif move.product_id.tracking == 'none':

                        # Step 1: Unreserve & clear move lines
                        move._do_unreserve()
                        move.move_line_ids.unlink()

                        # Step 2: Check available qty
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

                        # Step 3: Calculate total available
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

                        # Step 4: Reserve qty across quants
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

                        # Step 5: Create single move line for total qty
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

class ReturnableSparePartsStockMove(models.Model):
    _inherit="stock.move"

    nspr_serial_ids=fields.Many2many('stock.lot','stock_move_nspr_lot_rel',string="NSPR Serial")
    nspr_no_id = fields.Many2one('nspr.parts.transfer')




