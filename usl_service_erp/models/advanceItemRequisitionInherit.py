from email.policy import default

from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools import float_compare


class AdvanceItemRequisitionInherit(models.Model):
    _inherit = "stock.picking"
    _order = 'name desc'

    picking_custom = fields.Boolean(default=False)
    partner_id = fields.Many2one('res.partner', default=lambda self: self._get_default_partner(), store=True)
    requisition_no_1 = fields.Char(readonly=True,
                                   default=lambda self: _('New'), string="Requisition No")
    requisition_date = fields.Date(default=fields.Datetime.now, string="Requisition Date", tracking=True)

    item_type = fields.Selection(
        [('warranty', 'Warranty'),
         ('non_warranty', 'Non Warranty')],
        string="Stock type")

    branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    currency = fields.Many2one('res.currency', string="Currency")
    remark = fields.Text(string="Remark")

    picking_type_id = fields.Many2one(
        'stock.picking.type', 'Operation Type',
        required=True,default = lambda self: self._set_operation_type_id(),
        states={'draft': [('readonly', False)]}
    )

    location_id = fields.Many2one(
        'stock.location', "Source Location",
        check_company=True, domain=[('usage', '=', 'internal')],
        states={'draft': [('readonly', False)]}
    )

    location_dest_id = fields.Many2one(
        'stock.location', "Destination Location",domain=[('usage', '=', 'internal')],
    )
    show_submit_for_approval = fields.Boolean(
        compute='_compute_show_submit_for_approval',
        help='Technical field used to compute whether the button "Request For Approve" should be displayed.')

    state = fields.Selection(selection_add=[
        ('submitted_for_approval', 'Submitted For Approval'),
        ('approved', 'Approved'),
        # ('waiting',)
        ('allocate','Allocate')
    ])

    state_for_ar = fields.Selection([
        ('draft', 'Draft'),
        ('submitted_for_approval', 'Submitted For Approval'),
        ('waiting','Waiting'),
        ('approved', 'Approved'),
        ('confirmed', 'Confirmed'),
        ('assigned', 'Assigned'),
        ('allocate', 'Allocated'),
        ('done', 'Done'),
        ('cancel', 'Cancelled')
    ], string="AR Status", compute="_compute_state_for_ar", store=True)
    requisition_to = fields.Many2one('res.users', string='Requisition To')
    # show_approve_button = fields.Boolean(compute='_compute_show_approve_button', default=False, store=True)
    # show_allocation_button = fields.Boolean(compute='_compute_show_allocation_button', default=False, store=True)
    # show_receipt_button = fields.Boolean(compute='_compute_show_receipt_button', default=False, store=True)

    show_approve_button = fields.Boolean(compute='_compute_show_approve_button', default=False)
    show_allocation_button = fields.Boolean(compute='_compute_show_allocation_button', default=False)
    show_receipt_button = fields.Boolean(compute='_compute_show_receipt_button', default=False)
    so_reference = fields.Char(string='SO Reference')
    is_from_service = fields.Boolean('From Service page',default=False)
    modified_contact = fields.Boolean(compute='_compute_modified_contact', default=False)

    @api.depends('state')
    def _compute_state_for_ar(self):
        for rec in self:
            if rec.state == 'draft':
                rec.state_for_ar = 'draft'
            elif rec.state == 'submitted_for_approval':
                rec.state_for_ar = 'submitted_for_approval'
            elif rec.state in ('approved','waiting'):
                rec.state_for_ar = 'approved'
            elif rec.state == 'confirmed':
                rec.state_for_ar = 'confirmed'
            elif rec.state == 'assigned':
                rec.state_for_ar = 'assigned'
            elif rec.state == 'allocate':
                rec.state_for_ar = 'allocate'
            elif rec.state == 'done':
                rec.state_for_ar = 'done'
            elif rec.state == 'cancel':
                rec.state_for_ar = 'cancel'
    
    # def action_assign(self):
    #     """ Check availability of picking moves.
    #     This has the effect of changing the state and reserve quants on available moves, and may
    #     also impact the state of the picking as it is computed based on move's states.
    #     @return: True
    #     """
    #     if self.picking_custom:
    #         self.mapped('package_level_ids').filtered(lambda pl: pl.state == 'draft' and not pl.move_ids)._generate_moves()
    #         self.filtered(lambda picking: picking.state == 'draft').action_confirm()
    #         moves = self.move_ids.filtered(lambda move: move.state not in ('cancel', 'done')).sorted(
    #             key=lambda move: (-int(move.priority), not bool(move.date_deadline), move.date_deadline, move.date, move.id)
    #         )
    #         if not moves:
    #             raise UserError(_('Nothing to check the availability for.'))
    #         moves._action_assign()
    #         return True
    #     else:
    #         return super(AdvanceItemRequisitionInherit, self).action_assign()
    
    # def action_assign(self):
    #     """ Check availability of picking moves.
    #     This has the effect of changing the state and reserve quants on available moves, and may
    #     also impact the state of the picking as it is computed based on move's states.
    #     @return: True
    #     """
    #     if self.picking_custom:
    #         self.mapped('package_level_ids').filtered(lambda pl: pl.state in  ('approved','confirmed','assigned') and not pl.move_ids)._generate_moves()
    #         self.filtered(lambda picking: picking.state in ('approved','confirmed','assigned')).action_confirm()
    #         moves = self.move_ids.filtered(lambda move: move.state not in ('cancel', 'done')).sorted(
    #             key=lambda move: (-int(move.priority), not bool(move.date_deadline), move.date_deadline, move.date, move.id)
    #         )
    #         if not moves:
    #             raise UserError(_('Nothing to check the availability for.'))
    #         moves._action_assign()
    #         return True
    #     else:
    #         return super(AdvanceItemRequisitionInherit, self).action_assign()
    #
    # def action_confirm(self):
    #     self._check_company()
    #     if self.picking_custom:
    #         self.mapped('package_level_ids').filtered(lambda pl: pl.state in ('approved','confirmed','assigned') and not pl.move_ids)._generate_moves()
    #         # call `_action_confirm` on every draft move
    #         self.move_ids.filtered(lambda move: move.state in ('approved','confirmed','assigned'))._action_confirm()
    #
    #         # run scheduler for moves forecasted to not have enough in stock
    #         self.move_ids.filtered(lambda move: move.state not in ('draft', 'cancel', 'done'))._trigger_scheduler()
    #         return True
    #     else:
    #         return super(AdvanceItemRequisitionInherit, self).action_confirm()


    def _compute_show_check_availability(self):
        """ According to `picking.show_check_availability`, the "check availability" button will be
        displayed in the form view of a picking.
        """
        if self.picking_custom:
            for picking in self:
                if picking.immediate_transfer or not picking.is_locked or picking.state not in (
                'confirmed', 'waiting','approved'):
                    # , 'assigned'
                    picking.show_check_availability = False
                    continue
                picking.show_check_availability = any(
                    move.state in ('draft','waiting', 'confirmed', 'partially_available','approved') and
                    float_compare(move.product_uom_qty, 0, precision_rounding=move.product_uom.rounding)
                    for move in picking.move_ids
                ) and picking.requisition_to.id==picking.env.user.id

        else:
            return super(AdvanceItemRequisitionInherit, self)._compute_show_check_availability()

    @api.depends('state', 'partner_id','requisition_to')
    def _compute_show_receipt_button(self):
        for rec in self:
            result = rec.env['res.users'].search([('partner_id', '=', rec.partner_id.id)])
            if result and result.id == rec.env.user.id:
                rec.show_receipt_button = True
            else:
                rec.show_receipt_button = False
            # if rec.state == 'assigned':
            #     result = rec.env['res.users'].search([('partner_id', '=', rec.partner_id.id)])
            #     if result and result.id == rec.env.user.id:
            #         rec.show_receipt_button = True
            #     else:
            #         rec.show_receipt_button = False
            # else:
            #     rec.show_receipt_button = False


    # @api.depends('state', 'requisition_to')
    # def _compute_show_allocation_button(self):
    #     for rec in self:
    #         group = rec.env.ref('usl_service_erp.group_service_manager', raise_if_not_found=False)
    #         users = group.users.ids if group else []
    #         # if rec.env.user.id in users and self.requisition_to.id == self.env.user.id and rec.picking_custom and rec.state == 'approved':
    #         if rec.env.user.id in users and self.requisition_to.id == self.env.user.id and rec.picking_custom and rec.state == 'assigned':
    #             rec.show_allocation_button = True
    #         else:
    #             rec.show_allocation_button = False

    @api.depends('state', 'requisition_to')
    def _compute_show_allocation_button(self):
        for rec in self:
            group = rec.env.ref('usl_service_erp.group_requisition_allocation_permission', raise_if_not_found=False)
            users = group.users.ids if group else []
            # if rec.env.user.id in users and self.requisition_to.id == self.env.user.id and rec.picking_custom and rec.state == 'approved':
            if rec.env.user.id in users and rec.location_id.id in self.env.user.allowed_warehouse_ids.lot_stock_id.ids and rec.picking_custom and rec.state == 'assigned':
                rec.show_allocation_button = True
            else:
                rec.show_allocation_button = False

    @api.depends('state', 'requisition_to')
    def _compute_show_approve_button(self):
        for rec in self:
            if rec.picking_custom and rec.state == 'submitted_for_approval':
                group = rec.env.ref('usl_service_erp.group_service_manager', raise_if_not_found=False)
                users = group.users.ids if group else []
                if rec.env.user.id in users and rec.branch_id.id in rec.env.user.branch_ids.ids:
                    rec.show_approve_button = True
                else:
                    rec.show_approve_button = False
            else:
                rec.show_approve_button = False





    custom_allowed_picking_type_ids = fields.Many2many(
        'stock.picking.type',
        compute='_compute_custom_allowed_picking_type_ids',
        store=False
    )

    allowed_location_dest_ids = fields.Many2many(
        'stock.location',
        compute='_compute_allowed_location_dest_ids',
        store=False
    )


    custom_allowed_location_ids = fields.Many2many(
        'stock.location',
        compute='_compute_custom_allowed_picking_type_ids',
        store=False
    )



    @api.depends('stock_type_id','dest_branch_id','is_non_saleable_warehouse_transfer','branch_id')
    def _compute_custom_allowed_picking_type_ids(self):

        PickingType = self.env['stock.picking.type']
        Warehouse = self.env['stock.warehouse']

        for rec in self:
            rec.custom_allowed_picking_type_ids = False
            rec.custom_allowed_location_ids = False

            if rec.picking_custom:
                domain = [
                    ('warehouse_id.is_engineering_warehouse', '=', False),
                ]

                location_domain = [
                    ('is_engineering_warehouse', '=', False),
                ]


                domain.append(
                    ('code', '=', 'internal')
                )

                if rec.dest_branch_id:
                    domain.append(
                        ('warehouse_id.branch_id', '=', rec.dest_branch_id.id)
                    )
                    location_domain.append(
                        ('branch_id', '=', rec.dest_branch_id.id),
                    )

                if rec.stock_type_id:
                    domain.append(
                        ('warehouse_id.stock_type', '=', rec.stock_type_id.id)
                    )
                    location_domain.append(
                        ('stock_type', '=', rec.stock_type_id.id),
                    )

                rec.custom_allowed_picking_type_ids = PickingType.search(domain)

                warehouses = Warehouse.search(location_domain)
                locations = warehouses.mapped('lot_stock_id')
                rec.custom_allowed_location_ids = locations


            if not rec.picking_custom:
                domain = [
                    ('warehouse_id.is_engineering_warehouse', '=', False),
                ]

                location_domain = [
                    ('is_engineering_warehouse', '=', False),
                ]

                restricted_picking_type = self.env.context.get('restricted_picking_type_code')
                if restricted_picking_type:
                    domain.append(('code', '=', restricted_picking_type))
                else:
                    domain.append(
                        ('code', 'in', ['internal', 'incoming', 'outgoing'])
                    )

                if rec.branch_id:
                    domain.append(
                        ('warehouse_id.branch_id', '=', rec.branch_id.id)
                    )
                    location_domain.append(
                        ('branch_id', '=', rec.branch_id.id),
                    )

                if rec.stock_type_id:
                    domain.append(
                        ('warehouse_id.stock_type', '=', rec.stock_type_id.id)
                    )
                    location_domain.append(
                        ('stock_type', '=', rec.stock_type_id.id),
                    )

                if rec.is_non_saleable_warehouse_transfer:
                    domain.append(('warehouse_id.is_non_saleable_warehouse', '=', True))
                    location_domain.append(('is_non_saleable_warehouse', '=', True))
                else:
                    domain.append(('warehouse_id.is_non_saleable_warehouse', '=', False))
                    location_domain.append(('is_non_saleable_warehouse', '=', False))

                rec.custom_allowed_picking_type_ids = PickingType.search(domain)

                warehouses = Warehouse.search(location_domain)
                locations = warehouses.mapped('lot_stock_id')
                rec.custom_allowed_location_ids = locations



    @api.onchange('stock_type_id','branch_id','is_non_saleable_warehouse_transfer')
    def _onchange_set_picking_type(self):
        if self.is_from_service or self.non_serial_delivery:
            return
        if not self.picking_custom:
            self.picking_type_id = None
            self.location_id = None
            self.location_dest_id = None

            if self.custom_allowed_picking_type_ids and (self.branch_id or self.picking_type_id) :
                self.picking_type_id = self.custom_allowed_picking_type_ids[0]
                self.dest_branch_id=None
            if self.env.context.get('default_bulk_so'):
                delivery = self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'outgoing')])
                self.picking_type_id = delivery[:1].id




    @api.onchange('stock_type_id', 'dest_branch_id',)
    def _onchange_set_picking_type_custom(self):
        if self.picking_custom:
            self.picking_type_id = None
            self.location_id = None
            self.location_dest_id = None

            if self.custom_allowed_picking_type_ids and (self.dest_branch_id or self.picking_type_id) :
                self.picking_type_id = self.custom_allowed_picking_type_ids[0]
                self.branch_id=None




    @api.depends('dest_branch_id','branch_id','is_cross_transfer','is_non_saleable_warehouse_transfer','transfer_to_branch')
    def _compute_allowed_location_dest_ids(self):
        Warehouse = self.env['stock.warehouse']
        user = self.env.user

        for rec in self:
            rec.allowed_location_dest_ids = False

            if rec.picking_custom:
                if not rec.branch_id or not rec.stock_type_id:
                    continue

                user_warehouse_ids = user.allowed_warehouse_ids.ids

                domain = [
                    ('branch_id', '=', rec.branch_id.id),
                    ('id', 'in', user_warehouse_ids),
                    # ('is_engineering_warehouse', '=', False),
                ]

                if rec.is_cross_transfer:
                    domain.append(('stock_type', '!=', rec.stock_type_id.id))
                else:
                    domain.append(('stock_type', '=', rec.stock_type_id.id))

                warehouses = Warehouse.search(domain)

                locations = warehouses.mapped('lot_stock_id')

                rec.allowed_location_dest_ids = locations


            if not rec.picking_custom:
                # if not rec.dest_branch_id or not rec.stock_type_id or not rec.transfer_to_branch:
                if not rec.stock_type_id or (not rec.dest_branch_id and not rec.transfer_to_branch):
                    continue

                domain = [
                    ('branch_id', '=', rec.dest_branch_id.id if rec.dest_branch_id else rec.transfer_to_branch.id),
                    ('is_engineering_warehouse', '=', False),
                ]

                if rec.is_cross_transfer or rec.is_non_saleable_warehouse_transfer:
                    domain.append(('stock_type', '!=', rec.stock_type_id.id))
                    domain.append(('is_non_saleable_warehouse', '=', False))
                else:
                    domain.append(('stock_type', '=', rec.stock_type_id.id))

                warehouses = Warehouse.search(domain)

                locations = warehouses.mapped('lot_stock_id')

                rec.allowed_location_dest_ids = locations



    @api.onchange(
        'branch_id','is_cross_transfer'
    )
    def _onchange_set_dest_location_custom(self):

        if self.picking_custom:
            if self.allowed_location_dest_ids:
                self.location_dest_id = self.allowed_location_dest_ids[0]



    @api.onchange(
        'dest_branch_id','is_cross_transfer','transfer_to_branch'
    )
    def _onchange_set_dest_location(self):

        if not self.picking_custom:
            if self.allowed_location_dest_ids:
                self.location_dest_id = self.allowed_location_dest_ids[0]




    # @api.onchange('stock_type_id')
    # def _onchange_stock_type_id(self):
    #     stock_rec = super(AdvanceItemRequisitionInherit, self)._onchange_stock_type_id()
    #     domain = {}
    #     allowed_warehouses = self.env['stock.warehouse'].browse(self.env.user.allowed_warehouse_ids.ids)
    #     if self.picking_custom and self.stock_type_id:
    #         if self.stock_type_id.name == 'Warranty':
    #             warehouses = allowed_warehouses.filtered(lambda w: w.is_warranty_warehouse)
    #         else:
    #             warehouses = allowed_warehouses.filtered(lambda w: not w.is_warranty_warehouse and not w.is_non_saleable_warehouse and not w.is_returnable_warehouse)
    #
    #         picking_type = self.env['stock.picking.type'].search([
    #             ('warehouse_id', 'in', warehouses.ids),
    #             ('code', '=', 'internal'),
    #             ('sequence_code', 'not in', ['ISSUE', 'ISSUER'])
    #         ])
    #
    #         allowed_operating_unit_ids = self.env.user.operating_unit_ids.ids
    #         locations_dest = self.env['stock.location'].search(
    #             [('branch_id', 'in', self.env.user.branch_ids.ids),
    #              ('id','in',warehouses.mapped('lot_stock_id').ids),
    #              ('operating_unit_id', 'in', allowed_operating_unit_ids)]
    #         )
    #         location_ids = self.env['stock.location'].search([('id','in', warehouses.mapped('lot_stock_id').ids)])
    #         if location_ids:
    #             domain['location_id'] = [('id', 'in', location_ids.ids)]
    #         if locations_dest:
    #             domain['location_dest_id'] = [('id', 'in', locations_dest.ids)]
    #         else:
    #             domain['location_dest_id'] = [('id', 'in', [])]
    #         if picking_type:
    #             domain['picking_type_id'] = [('id', 'in', picking_type.ids)]
    #
    #         return {'domain': domain}
    #
    #     elif not self.stock_type_id:
    #         domain = {'picking_type_id': [('id', 'in', [])]}
    #         return {'domain': domain}
    #
    #     return stock_rec

    # @api.onchange('picking_type_id')
    # def _onchange_picking_type_id(self):
    #     super(AdvanceItemRequisitionInherit, self).picking_type_id()
    #     domain = {}
    #     allowed_warehouse_ids = self.env.user.allowed_warehouse_ids
    #     if allowed_warehouse_ids and self.picking_custom:
    #         if self.picking_type_id:
    #             location_id = self.env['stock.location'].search([('id','=',self.picking_type_id.warehouse_id.lot_stock_id)])
                # locations_dest = self.env['stock.location'].search(
                #     [('id', 'in', allowed_warehouse_ids.mapped('lot_stock_id').ids)]
                # )
                # locations = self.env['stock.location'].search([])
                # domain['location_id'] = [('id', '=', location_id.id)]
                # domain['location_dest_id'] = [('id', 'in', locations_dest.ids)]

            # return {'domain': domain}

    # @api.onchange('picking_custom')
    # def _onchange_picking_custom(self):
    #     domain = {}
    #     # warehouse_id = self.env.user.context_default_warehouse_id
    #     # locations = self.env['stock.location'].search([('id', '=', warehouse_id.lot_stock_id.id)]).id
    #     # self.location_dest_id = locations
    #     allowed_warehouse_ids = self.env.user.allowed_warehouse_ids
    #     if allowed_warehouse_ids and self.picking_custom:
    #         locations_dest = self.env['stock.location'].search(
    #             [('id', 'in', allowed_warehouse_ids.mapped('lot_stock_id').ids), ('usage', '=', 'internal')]
    #         )
    #         locations = self.env['stock.location'].search([('usage', '=', 'internal')])
    #         domain['stock_type_id'] = [('name', 'in', ['Warranty','Non-Warranty'])]
    #         domain['location_id'] = [('id', 'in', locations.ids)]
    #         domain['location_dest_id'] = [('id', 'in', locations_dest.ids)]
    #         if not self.location_id:
    #             domain['requisition_to'] = [('id', 'in', [])]
    #     return {'domain': domain}



    @api.model
    def create(self, vals):
        if 'partner_id' not in vals and 'picking_custom' in vals:
            if vals.get('picking_custom', False):
                vals['partner_id'] = self._get_default_partner().id

        res = super(AdvanceItemRequisitionInherit, self).create(vals)
        if vals.get('requisition_no_1', 'New') == 'New':
            if res.picking_type_id.code == 'internal' and res.picking_custom:
                val = self.env['ir.sequence'].next_by_code('advance.item.requisition') or _('New')
                res.name = val
        return res

    def _get_default_partner(self):
        if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
                'default_picking_custom') == True:
            return self.env.user.partner_id
        elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
                'default_picking_user') == True:
            return self.env.user.partner_id
        elif 'default_item_return_custom' in self.env.context.keys() and self.env.context.get(
                'default_item_return_custom') == True:
            return self.env.user.partner_id
        elif 'default_non_serial_custom' in self.env.context.keys() and self.env.context.get(
                'default_non_serial_custom') == True:
            return None
        else:
            None


    # @api.onchange('branch_id', 'item_type')
    # @api.onchange('branch_id', 'stock_type_id')
    # def onchange_branch_id(self):
    #     if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_custom') == True:
    #         for rec in self:
    #             src_location = self.env['warehouse.mapping'].search(
    #                 [('branch_id', '=', rec.branch_id.id), ('stock_type', '=', rec.item_type)]).allowed_location.ids
    #             return {'domain': {
    #                 'location_id': [('id', 'in', src_location), ('id', 'not in', [self.location_dest_id.id])]}}
    #     elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_user') == True:
    #         for rec in self:
    #             src_location = self.env['warehouse.mapping'].search(
    #                 [('branch_id', '=', rec.branch_id.id), ('stock_type', '=', rec.item_type)]).allowed_location.ids
    #             return {'domain': {
    #                 'location_id': [('id', 'in', src_location), ('id', 'not in', [self.location_dest_id.id])]}}
    #     elif 'default_item_return_custom' in self.env.context.keys() and self.env.context.get(
    #             'default_item_return_custom') == True:
    #         for rec in self:
    #             src_location = self.env['warehouse.mapping'].search(
    #                 [('branch_id', '=', rec.branch_id.id), ('stock_type', '=', rec.item_type)]).allowed_location.ids
    #             return {'domain': {
    #                 'location_dest_id': [('id', 'in', src_location), ('id', 'not in', [self.location_id.id])]}}
    #     elif 'default_non_serial_custom' in self.env.context.keys() and self.env.context.get(
    #             'default_non_serial_custom') == True:
    #         for rec in self:
    #             val = self.env['stock.location'].search(
    #                 [('branch_id', '=', rec.branch_id.id), ('is_returnable_damage', '=', 'true')], limit=1)
    #             self.location_dest_id = val
    #     else:
    #         None

    # def _get_default_location_id(self):
    #     if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_custom') == True:
    #         None
    #     elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_user') == True:
    #         None
    #     elif 'default_item_return_custom' in self.env.context.keys() and self.env.context.get(
    #             'default_item_return_custom') == True:
    #         logged_user_warehouse = self.env.user.context_default_warehouse_id.lot_stock_id.id
    #         self.location_id = logged_user_warehouse
    #     elif 'default_picking_delivery' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_delivery') == True:
    #         logged_user_warehouse = self.env.user.context_default_warehouse_id.lot_stock_id.id
    #         self.location_id = logged_user_warehouse
    #     elif 'default_custom_operation_receive' in self.env.context.keys() and self.env.context.get(
    #             'default_custom_operation_receive') == True:
    #         self.location_id = 4
    #     else:
    #         self.location_id = self.env['stock.picking.type'].search(
    #             [('id', '=', self.picking_type_id.id)]).default_location_src_id

    def _set_destination_warehouse(self):
        if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
                'default_picking_custom') == True:
            logged_user_warehouse = self.env.user.context_default_warehouse_id.lot_stock_id.id
            self.location_dest_id = logged_user_warehouse
        elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
                'default_picking_user') == True:
            logged_user_warehouse = self.env.user.property_warehouse_id.lot_stock_id
            self.location_dest_id = logged_user_warehouse
        elif 'default_non_serial_custom' in self.env.context.keys() and self.env.context.get(
                'default_non_serial_custom') == True:
            for rec in self:
                val = self.env['stock.location'].search(
                    [('branch_id', '=', rec.branch_id.id), ('is_returnable_damage', '=', 'true')], limit=1)
                self.location_dest_id = val
        elif 'default_item_return_custom' in self.env.context.keys() and self.env.context.get(
                'default_item_return_custom') == True:
            None
        elif 'default_custom_operation_receive' in self.env.context.keys() and self.env.context.get(
                'default_custom_operation_receive') == True:
            return self.picking_type_id.default_location_dest_id.id
        else:
            self.location_dest_id = self.env['stock.picking.type'].search(
                [('id', '=', self.picking_type_id.id)]).default_location_dest_id

    def _set_operation_type_id(self):
        for rec in self:
            if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
                    'default_picking_custom') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'internal'),('sequence_code','=','INT')]).id
            elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
                    'default_picking_user') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'internal')]).id
            elif 'default_item_return_custom' in self.env.context.keys() and self.env.context.get(
                    'default_item_return_custom') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'internal')]).id
            elif 'default_picking_delivery' in self.env.context.keys() and self.env.context.get(
                    'default_picking_delivery') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'outgoing')]).id
            elif 'default_custom_operation_transfer' in self.env.context.keys() and self.env.context.get(
                    'default_custom_operation_transfer') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'internal')], limit=1).id
            elif 'default_custom_operation_receive' in self.env.context.keys() and self.env.context.get(
                    'default_custom_operation_receive') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'incoming')], limit=1).id
            elif 'default_non_serial_custom' in self.env.context.keys() and self.env.context.get(
                    'default_non_serial_custom') == True:
                return self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'incoming')], limit=1).id
            else:
                None

    @api.depends('state', 'move_ids')
    def _compute_show_submit_for_approval(self):
        for picking in self:
            if not picking.move_ids and not picking.package_level_ids:
                picking.show_submit_for_approval = False
            elif not picking.immediate_transfer and picking.state == 'draft':
                picking.show_submit_for_approval = True
            elif picking.state != 'draft' or not picking.id:
                picking.show_submit_for_approval = False
            else:
                picking.show_submit_for_approval = True

    def action_submit_for_approval(self):
        for rec in self:

            # Only for custom picking
            if rec.picking_custom:

                # Check if there are move lines
                if not rec.move_ids_without_package:
                    raise ValidationError(_("Please add at least one product before submitting."))

                # Validate product and quantity
                for line in rec.move_ids_without_package:
                    if not line.product_id:
                        raise ValidationError(_("Product is missing in one of the lines."))

                    if line.product_uom_qty <= 0:
                        raise ValidationError(_(
                            "Your Demand Quantity must be greater than 0 for product: %s"
                        ) % line.product_id.display_name)

            # If everything is OK → submit
            rec.state = 'submitted_for_approval'

    def action_approved(self):
        for rec in self:
            if rec.is_return_requisition:
                rec.button_validate()
            elif rec.is_nonwarranty_so_to_warranty_part:
                rec.state='confirmed'
                for line in rec.move_ids_without_package:
                    line.state='confirmed'
            else:
                rec.state = 'approved'
                if rec.picking_custom:
                    for line in rec.move_ids:
                        line.state='waiting'

    def action_confirm_ar(self):
        # for rec in self:
        #     if any(line.product_uom_qty > line.available_product_quantity for line in rec.move_ids_without_package):
        #         raise ValidationError("Available Quantity Is Less Than Demand Quantity")
        #     else:
        #         rec.action_confirm()
        for rec in self:
            rec.state = 'allocate'

    def button_validate_ar(self):
        for rec in self:
            # rec.action_set_quantities_to_reservation()
            return rec.button_validate()
            # rec.state = 'approved'

    def action_cancel_ar(self):
        return self.action_cancel()
    def action_cancel_ar2(self):
        return self.action_cancel()

    def reset_to_draft_ar(self):
        for rec in self:
            rec.state = 'draft'


    @api.onchange('item_type')
    def _onchange_item_type(self):
        if 'default_picking_custom' in self.env.context.keys() and self.env.context.get(
                'default_picking_custom') == True:
            self.location_id = None
            dest_location = self.env['warehouse.mapping'].search(
                [('branch_id', '=', self.branch_id.id), ('stock_type', '=', self.item_type)]).is_engineer_warehouse.id
            self.location_dest_id = dest_location
        elif 'default_picking_user' in self.env.context.keys() and self.env.context.get(
                'default_picking_user') == True:
            self.location_id = None
            dest_location = self.env['warehouse.mapping'].search(
                [('branch_id', '=', self.branch_id.id), ('stock_type', '=', self.item_type)]).is_engineer_warehouse.id
            self.location_dest_id = dest_location

    # def write(self,vals):
    #     if 'picking_custom' in vals:
    #         self.action_confirm()
    #     return super(AdvanceItemRequisitionInherit, self).write(vals)


    @api.depends('company_id', 'requisition_to')
    def _compute_modified_contact(self):
        for rec in self:
            user = self.env.user
            if rec.picking_custom:
                if rec.state_for_ar in ('approved','assigned','confirmed','allocate'):
                    if user.branch_id.id == rec.dest_branch_id.id:
                        if user.has_groups('usl_service_erp.group_all_stock_admin'):
                            rec.modified_contact = True
                        else:
                            rec.modified_contact = False
                    else:
                        rec.modified_contact = False
                else:
                    rec.modified_contact = False




class StockMoveInherit(models.Model):
    _inherit = "stock.move"

    show_receipt_button=fields.Boolean(related="picking_id.show_receipt_button")
    available_lot_ids = fields.Many2many('stock.lot', compute='_compute_available_lots', string="Available Lots")

    state = fields.Selection(selection_add=[
            ('approved', "Approved")
        ])

    def _get_transfer_view(self):
        for rec in self:
            if self.picking_custom:
                if rec.picking_code == 'internal' and rec.picking_id.state in ['draft','waiting','assigned','confirmed','approved']: # and not rec.picking_id.is_nonsalealewarehouse_transfar ( Error On is_nonsalealewarehouse_transfar)
                    rec.show_transfer_visibility = True
                else:
                    rec.show_transfer_visibility = False
            else:
                return super(AdvanceItemRequisitionInherit, self)._get_transfer_view()


    # Check Available Stock in Advance Requisition
    @api.onchange('quantity')
    def check_available_stock(self):
        for rec in self:
            if rec.picking_id.picking_custom == True :
                # user = self.env.user
                # if user.has_groups('usl_service_erp.group_edit_done_qty'):
                #     raise ValidationError(_("You have no permission to edit Done Quantity"))
                if rec.product_id:
                    location_id = rec.location_id.id
                    # available_stock_qty = rec.product_id.with_context({'location': location_id}).free_qty
                    available_stock_qty = sum(self.env['stock.quant'].sudo().search(
                        [('product_id', '=', rec.product_id.id), ('location_id', '=', location_id)]).mapped('quantity')) \
                                          - sum(self.env['stock.quant'].sudo().search([('product_id', '=', rec.product_id.id), ('location_id', '=', location_id)]).mapped('reserved_quantity'))

                    if rec.quantity > available_stock_qty:
                        raise ValidationError(_("You don't have enough stock for product '%s'.\n" "Available Quantity: %s") % (rec.product_id.display_name, available_stock_qty))
                    # if rec.product_id.tracking == 'serial':
                    #     raise ValidationError(_("This product '%s' is tracked by serial number.\n""Please Input serial First") % (rec.product_id.display_name))


    @api.depends('product_id', 'location_id', 'company_id')
    def _compute_available_lots(self):
        for rec in self:
            if rec.product_id and rec.product_id.tracking == 'serial' and rec.location_id:
                base_location = rec.picking_id.location_id or rec.location_id
                quants = self.env['stock.quant'].search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id', '=', base_location.id),
                    ('quantity', '>', 0),
                    ('reserved_quantity', '<', 1),
                    ('lot_id', '!=', False),
                ])

                rec.available_lot_ids = quants.mapped('lot_id')
            else:
                rec.available_lot_ids = False