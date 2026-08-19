from collections import defaultdict
from email.policy import default
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
# from odoo.fields import Default
from odoo.tools import float_is_zero, float_compare, OrderedSet
# from odoo.tools.populate import compute


class StockMoveInherit(models.Model):
    _inherit = 'stock.move'

    so_reference = fields.Many2one('field.service', string='Service Order', domain=lambda self: self._get_so_reference_domain())
    total_warranty_stock_qty = fields.Float(string='Total Warranty Stock Quantity',compute='_compute_total_warranty_stock_qty')
    partner_id = fields.Many2one('res.partner', string="Customer", related='picking_id.partner_id')
    repair_status = fields.Many2one('repair.status', string='Repair Status',related='so_reference.repair_status1')
    imei_no = fields.Char(string='IMEI/Serial No')
    is_parts_consumed = fields.Boolean(string='Is Parts Consumed')
    is_billed = fields.Boolean(string='Is Billed')
    show_reset_stock = fields.Boolean(string='Show Reset Stock',compute='_compute_show_reset_stock', store=True)
    ref = fields.Char( string='Reference')
    hide_so_reference = fields.Boolean(string="Hide SO Reference", default=False)
    is_submitted_requisition =fields.Boolean(string='Is Submitted Requisition', compute='_compute_submitted_requisition',Default=False)
    hide_view_button = fields.Boolean(string="Hide View Button", default=False)
    delivery_location = fields.Many2one('stock.location', string='Delivery From', related='picking_id.delivery_location')
    total_required_qty = fields.Float(string='Required Qty', compute='_compute_total_required_stock_qty')

    # total_request_qty = fields.Float(string='Request Qty', compute='_compute_total_request_qty', store=True)
    # total_cancel_qty = fields.Float(string='Cancel Qty', compute='_compute_total_cancel_qty', store=True)
    # total_add_request_qty = fields.Float(string='Add Qty', compute='_compute_total_add_request_qty', store=True)
    # pro_qty = fields.Float(string='Product Qty', compute='_compute_total_product_qty', store=True)

    total_request_qty = fields.Float(string='Request Qty', compute='_compute_total_request_qty')
    total_cancel_qty = fields.Float(string='Cancel Qty', compute='_compute_total_cancel_qty')
    total_add_request_qty = fields.Float(string='Add Qty', compute='_compute_total_add_request_qty')
    pro_qty = fields.Float(string='Product Qty', compute='_compute_total_product_qty')

    total_received_qty = fields.Float(string='Received Qty', store=True)
    # stock_onhand = fields.Float(string='Stock On Hand')
    # stock_onhand_qty = fields.Float(string='Stock On Hand', compute='_compute_total_stock_onhand_qty')
    parts_claim_order_id = fields.Many2one('parts.claim.order', string="Parts Claim Order")
    required_qty = fields.Float(string='Total Required')
    unit_price = fields.Float(string="Unit Price", digits='Product Price', help="Unit price of the product.")
    last_purchase_price = fields.Float(string="Last Purchase Price", digits='Product Price',
                                       help="Last purchase price of the product.")
    is_parts_claimed = fields.Boolean(string="Is Parts Claimed", default=False)
    is_labour_claimed = fields.Boolean(string="Is Labour Claimed", default=False)
    # show_stock = fields.Boolean(string="Show Stock For Alternative Product",compute='_compute_alternative_show_stock', store=True)
    show_stock = fields.Boolean(string="Show Stock For Alternative Product",compute='_compute_alternative_show_stock')
    remaining_qty = fields.Float(string="Remaining Quantity", compute="_compute_remaining_qty")

    #stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type", required=1, compute='_get_s')
    stock_type = fields.Many2one('stock.type.config', string="Stock Type", domain=[('is_active', '=', True)],compute='_compute_stock_type',store=True)
    consumed_lot_ids = fields.Many2many('stock.lot','consumed_lot_ids_rel')
    # currency_id = fields.Many2one('res.currency', related='company_id.currency_id', store=True)
    delivery_qty = fields.Float('Delivery Qty', compute="_compute_remaining_qty")
    return_qty = fields.Float('Return Qty', compute="_compute_remaining_qty")
    return_to_customer_qty = fields.Float('Sales Return Qty',compute="_compute_remaining_qty")
    # return_to_customer = fields.Monetary('Sales Qty',currency_field='currency_id',compute="_compute_remaining_qty", store=True)









    @api.depends('so_reference')
    def _compute_stock_type(self):
        for rec in self:
            if rec.so_reference:
                rec.stock_type=self.env['stock.type.config'].search([('name','=',rec.so_reference.warranty_status.name)]).id
            else:
                rec.stock_type=False



    # @api.onchange('product_id')
    # def _onchange_product_id(self):
    #     for move in self:
    #         if move.product_id:
    #             # Set the unit price from the product
    #             move.unit_price = move.product_id.list_price
    #
    #             # Fetch the last purchase price
    #             last_purchase_line = self.env['purchase.order.line'].search([
    #                 ('product_id', '=', move.product_id.id),
    #                 ('order_id.state', 'in', ['purchase', 'done']),
    #             ], limit=1, order='order_id.date_planned desc')
    #
    #             if last_purchase_line:
    #                 move.last_purchase_price = last_purchase_line.price_unit
    #             else:
    #                 move.last_purchase_price = 0.0

    @api.depends('picking_id.stock_request_item_ids')
    def _compute_show_reset_stock(self):
            for record in self:
                if record.picking_id.stock_request_item_ids.filtered(lambda r: r.product_id == record.product_id):
                    record.show_reset_stock = True
                else:
                    record.show_reset_stock = False

    def _action_done(self, cancel_backorder=False):
        for rec in self:
            if rec.picking_id.is_receive_from_so_page or rec.picking_id.non_serial_custom or rec.picking_id.nspr_return_from_parent or rec.picking_id.picking_delivery==True or rec.picking_id.is_defective_serial_pick==True:
                valued_moves = {valued_type: self.env['stock.move'] for valued_type in self._get_valued_types()}
                for move in self:
                    if float_is_zero(move.quantity, precision_rounding=move.product_uom.rounding):
                        continue
                    for valued_type in self._get_valued_types():
                        if getattr(move, '_is_%s' % valued_type)():
                            valued_moves[valued_type] |= move

                # AVCO application
                # valued_moves['in'].product_price_update_before_done()

                # res = super(StockMoveInherit, self)._action_done(cancel_backorder=cancel_backorder)
                self.filtered(lambda move: move.state == 'draft')._action_confirm()  # MRP allows scrapping draft moves
                moves = self.exists().filtered(lambda x: x.state not in ('done', 'cancel'))
                # moves_ids_todo = OrderedSet()
                #
                # # Cancel moves where necessary ; we should do it before creating the extra moves because
                # # this operation could trigger a merge of moves.
                # for move in moves:
                #     if move.quantity <= 0 and not move.is_inventory:
                #         if float_compare(move.product_uom_qty, 0.0,
                #                          precision_rounding=move.product_uom.rounding) == 0 or cancel_backorder:
                #             move._action_cancel()
                #
                # # Create extra moves where necessary
                # for move in moves:
                #     if move.state == 'cancel' or (move.quantity <= 0 and not move.is_inventory):
                #         continue
                #
                #     moves_ids_todo |= move._create_extra_move().ids
                ml_ids_to_unlink = OrderedSet()
                for move in moves:
                    if move.picked:
                        # in theory, we should only have a mix of picked and non-picked mls in the barcode use case
                        # where non-scanned mls = not picked => we definitely don't want to validate them
                        ml_ids_to_unlink |= move.move_line_ids.filtered(lambda ml: not ml.picked).ids
                    if (move.quantity <= 0 or not move.picked) and not move.is_inventory:
                        if float_compare(move.product_uom_qty, 0.0, precision_rounding=move.product_uom.rounding) == 0 or cancel_backorder:
                            move._action_cancel()
                self.env['stock.move.line'].browse(ml_ids_to_unlink).unlink()
                # moves_todo = moves.filtered(lambda m: not (m.state == 'cancel' or (m.quantity <= 0 and not m.is_inventory) or not m.picked))
                moves_todo=moves
                # moves_todo = self.browse(moves_ids_todo)
                moves_todo._check_company()
                # Split moves where necessary and move quants
                backorder_moves_vals = []
                for move in moves_todo:
                    # To know whether we need to create a backorder or not, round to the general product's
                    # decimal precision and not the product's UOM.
                    rounding = self.env['decimal.precision'].precision_get('Product Unit of Measure')
                    if float_compare(move.quantity, move.product_uom_qty, precision_digits=rounding) < 0:
                        # Need to do some kind of conversion here
                        qty_split = move.product_uom._compute_quantity(move.product_uom_qty - move.quantity,
                                                                       move.product_id.uom_id,
                                                                       rounding_method='HALF-UP')
                        new_move_vals = move._split(qty_split)
                        backorder_moves_vals += new_move_vals
                backorder_moves = self.env['stock.move'].create(backorder_moves_vals)
                # The backorder moves are not yet in their own picking. We do not want to check entire packs for those
                # ones as it could messed up the result_package_id of the moves being currently validated
                backorder_moves.with_context(bypass_entire_pack=True)._action_confirm(merge=False)
                if cancel_backorder:
                    backorder_moves.with_context(moves_todo=moves_todo)._action_cancel()
                moves_todo.mapped('move_line_ids').sorted()._action_done()
                # Check the consistency of the result packages; there should be an unique location across
                # the contained quants.
                for result_package in moves_todo \
                        .mapped('move_line_ids.result_package_id') \
                        .filtered(lambda p: p.quant_ids and len(p.quant_ids) > 1):
                    if len(result_package.quant_ids.filtered(
                            lambda q: not float_is_zero(abs(q.quantity) + abs(q.reserved_quantity),
                                                        precision_rounding=q.product_uom_id.rounding)).mapped(
                        'location_id')) > 1:
                        raise UserError(
                            _('You cannot move the same package content more than once in the same transfer or split the same package into two location.'))
                picking = moves_todo.mapped('picking_id')
                moves_todo.write({'state': 'done', 'date': fields.Datetime.now()})

                new_push_moves = moves_todo.filtered(lambda m: m.picking_id.immediate_transfer)._push_apply()
                if new_push_moves:
                    new_push_moves._action_confirm()
                move_dests_per_company = defaultdict(lambda: self.env['stock.move'])
                for move_dest in moves_todo.move_dest_ids:
                    move_dests_per_company[move_dest.company_id.id] |= move_dest
                for company_id, move_dests in move_dests_per_company.items():
                    move_dests.sudo().with_company(company_id)._action_assign()

                # We don't want to create back order for scrap moves
                # Replace by a kwarg in master
                # if self.env.context.get('is_scrap'):
                #     return moves_todo
                if picking and not cancel_backorder:
                    backorder = picking._create_backorder()
                    if any([m.state == 'assigned' for m in backorder.move_ids]):
                        backorder._check_entire_pack()
                for move in moves_todo - self:
                    for valued_type in self._get_valued_types():
                        if getattr(move, '_is_%s' % valued_type)():
                            valued_moves[valued_type] |= move

                products_to_vacuum = valued_moves['in'].mapped('product_id')
                company = valued_moves['in'].mapped('company_id') and valued_moves['in'].mapped('company_id')[
                    0] or self.env.company
                for product_to_vacuum in products_to_vacuum:
                    product_to_vacuum._run_fifo_vacuum(company)

                return moves_todo

            else:
                return super(StockMoveInherit, self)._action_done(cancel_backorder)

    def _account_entry_move(self, qty, description, svl_id, cost):
        for rec in self:
            amls = super(StockMoveInherit, self)._account_entry_move(qty, description, svl_id, cost)
            # if self.picking_id.is_defective_serial_pick:
            #     return False
            if amls and len(amls) > 0:
                amls[0]['branch_id'] = rec.picking_id.branch_id.id

        return amls

    @api.depends('product_id','hide_view_button','total_add_request_qty','total_required_qty','is_submitted_requisition','delivery_location','picking_id.move_ids_without_package')
    def _compute_total_warranty_stock_qty(self):
        for move in self:
            if move.product_id:
                # Search for stock quant records only in these locations
                quants = self.env['stock.quant'].sudo().search([
                    ('product_id', '=', move.product_id.id),
                    ('location_id', '=', move.delivery_location.id)
                ])

                # Calculate available quantity
                total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
                move.total_warranty_stock_qty = total_available_qty
                # move.stock_onhand = move.total_warranty_stock_qty
            else:
                move.total_warranty_stock_qty = 0
                # move.stock_onhand = move.total_warranty_stock_qty

    @api.onchange('product_id')
    def _onchange_last_purchase_price_qty(self):
        for move in self:
            if move.product_id:
                move.unit_price = move.product_id.standard_price

                # Fetch the last purchase price
                last_purchase_line = self.env['purchase.order.line'].search([
                    ('product_id', '=', move.product_id.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                ], limit=1, order='date_planned desc')

                if last_purchase_line:
                    move.last_purchase_price = last_purchase_line.price_unit
                else:
                    move.last_purchase_price = 0.0


    def _set_domain(self):
        get_approved_so = self.env['field.service'].sudo().search([('state', '=', 'approval')])
        get_domain_so = self.env['stock.picking'].sudo().search([('state', '!=', 'draft')])
        get_final_so = get_approved_so - get_domain_so.reference
        return [('id', 'in', get_final_so.ids)]

    def action_view_product_stock(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Product Stock by Location',
            'view_mode': 'form',
            'res_model': 'product.stock.report.wizard',
            'target': 'new',
            'context': {
                'default_product_id': self.product_id.id,
                'default_required_qty': self.pro_qty,
                'default_delivery_location': self.delivery_location.id,
                'default_picking_id': self.picking_id.id,
                'default_is_alternative': True,
                'default_required_alternative_qty': self.product_uom_qty - self.pro_qty,
            }
        }
    def action_reset_product_stock(self):
        self.ensure_one()
        request_line = self.picking_id.stock_request_item_ids.filtered(lambda r: r.product_id == self.product_id and  r.nspr_picking_state not in ['confirmed', 'assigned', 'done','cancel'] and r.requisition_status in ['pending'])
        if request_line:
            request_line.unlink()
            self.show_reset_stock = False
            if not self.picking_id.stock_request_item_ids:
                self.picking_id.write({
                    'stock_request_item_ids': [(5, 0, 0)],
                })

    @api.onchange('so_reference')
    def _check_partner_selected(self):
        if self.picking_id.partner_id:
            ref = self.env['field.service'].search([('customer_id', '=', self.picking_id.partner_id.id)])
            if not ref:
                raise ValidationError(_("No service order found for the selected customer."))
        else:
            raise ValidationError(_("Please Select Customer"))

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.partner_id:
            ref = self.env['field.service'].search([('customer_id', '=', self.partner_id.id)])
            return {'domain': {'so_reference': [('id', 'in', ref.ids)]}}
        else:
            return {'domain': {'so_reference': []}}

    @api.onchange('so_reference')
    def _onchange_so_reference(self):
        user = self.env['res.users'].browse(self._context.get('uid'))
        for rec in self:
            if rec.so_reference:
                value = self.env['field.service'].sudo().search([('order_no', '=', self.so_reference.display_name)])
                if value:
                     self.so_reference = value.ids[0]
                     self.repair_status = value.repair_status1.id
                     self.product_id= value.product_id.id
                     self.description_picking = value.product_id.product_tmpl_id.name
                     self.name = value.product_id.product_tmpl_id.name
                     self.product_uom =value.product_id.product_tmpl_id.uom_id.id
                     self.location_id=self.location_id.id
                     self.location_dest_id= self.location_dest_id.id
                     self.imei_no = value.imei_no
                     self.is_parts_consumed=value.is_parts_consumed
                     self.is_billed=value.is_billed
                     self.branch_id = user.branch_id.id
                     self.product_uom_qty = 1

    @api.model
    def _get_so_reference_domain(self):
        delivery_ready_statuses = self.env['repair.status'].search([('is_delivery', '=', True)])
        return [('repair_status1', 'in', delivery_ready_statuses.ids)]


    @api.depends('product_uom_qty', 'total_warranty_stock_qty','total_cancel_qty','remaining_qty','total_add_request_qty','total_required_qty')
    def _compute_total_required_stock_qty(self):
        for rec in self:
            if rec.total_warranty_stock_qty+rec.remaining_qty == rec.product_uom_qty:
                rec.total_required_qty = 0
                rec.required_qty =  rec.total_required_qty
                rec.hide_view_button = True
            elif rec.product_uom_qty > rec.total_warranty_stock_qty+rec.remaining_qty:
                rec.total_required_qty = rec.product_uom_qty - (rec.total_warranty_stock_qty+rec.remaining_qty)
                rec.required_qty = rec.total_required_qty
                rec.hide_view_button = False
            elif rec.product_uom_qty < rec.total_warranty_stock_qty + rec.remaining_qty:
                rec.total_required_qty = 0
                rec.required_qty = rec.total_required_qty
                rec.hide_view_button = True
            else:
                rec.hide_view_button = True


    @api.depends('product_uom_qty', 'total_warranty_stock_qty', 'remaining_qty','total_cancel_qty','total_add_request_qty','total_required_qty')
    def _compute_total_product_qty(self):
        for rec in self:
            rec.pro_qty=0
            if rec.picking_id.non_serial_custom:
                if rec.total_cancel_qty > 0:
                    rec.pro_qty = rec.total_required_qty-rec.total_add_request_qty
                elif rec.total_warranty_stock_qty + rec.remaining_qty == rec.product_uom_qty:
                    rec.hide_view_button = True
                elif rec.product_uom_qty > rec.total_warranty_stock_qty + rec.remaining_qty:
                    rec.pro_qty = rec.product_uom_qty - (rec.total_warranty_stock_qty + rec.remaining_qty)
                    rec.hide_view_button = False
                elif rec.total_warranty_stock_qty + rec.remaining_qty > rec.product_uom_qty:
                    rec.pro_qty = 0
                    rec.hide_view_button = True
                else:
                    rec.hide_view_button = True

    @api.depends('picking_id.stock_request_item_ids.nspr_picking_state','picking_id.alternative_request_item_ids.nspr_picking_state')
    def _compute_total_request_qty(self):
        for record in self:
            record.total_request_qty = 0
            if record.picking_id.non_serial_custom:
                confirmed_items = record.picking_id.stock_request_item_ids.filtered(lambda r: r.nspr_picking_state in ['confirmed', 'assigned', 'done'] and r.product_id == record.product_id)
                alternative_items = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.nspr_picking_state in ['confirmed', 'assigned', 'done']  and r.is_alternative_product == True)
                if confirmed_items:
                    record.total_request_qty = sum(item.demand_qty for item in confirmed_items)
                elif alternative_items:
                    record.total_request_qty = sum(item.demand_qty for item in alternative_items)
                else:
                    record.total_request_qty = 0

    @api.depends('picking_id.stock_request_item_ids.nspr_picking_state','total_request_qty','total_add_request_qty','total_required_qty','picking_id.alternative_request_item_ids.nspr_picking_state', 'picking_id.alternative_request_item_ids.requisition_status','picking_id.alternative_request_item_ids.is_alternative_product','picking_id.alternative_request_item_ids.main_product_id')
    def _compute_total_cancel_qty(self):
        for record in self:
            record.total_cancel_qty = 0
            if record.picking_id.non_serial_custom:
                cancel_items = record.picking_id.stock_request_item_ids.filtered(lambda r: r.nspr_picking_state in ['cancel'] and r.product_id == record.product_id)
                request_items = record.picking_id.stock_request_item_ids.filtered(lambda r: r.requisition_status == 'pending' and (r.nspr_picking_state is None or r.nspr_picking_state == False) and r.product_id == record.product_id)
                alternative_cancel = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.nspr_picking_state in ['cancel'] and r.is_alternative_product == True)
                alternative_items = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.requisition_status == 'pending' and (
                                r.nspr_picking_state is None or r.nspr_picking_state == False) and r.is_alternative_product == True)

                if record.total_request_qty == record.total_required_qty:
                    record.total_cancel_qty = 0
                elif cancel_items:
                    record.total_cancel_qty = (sum(item.demand_qty for item in cancel_items))
                    record.hide_view_button = False
                elif request_items:
                    record.total_cancel_qty = (sum(item.demand_qty for item in request_items))
                    record.hide_view_button = False
                elif alternative_cancel:
                    record.total_cancel_qty = (sum(item.demand_qty for item in alternative_cancel))
                elif alternative_items:
                    record.total_cancel_qty = (sum(item.demand_qty for item in alternative_items))
                else:
                    record.total_cancel_qty = 0


    @api.depends('picking_id.stock_request_item_ids.nspr_picking_state','picking_id.stock_request_item_ids.requisition_status','picking_id.alternative_request_item_ids.nspr_picking_state', 'picking_id.alternative_request_item_ids.requisition_status','picking_id.alternative_request_item_ids.is_alternative_product')
    def _compute_total_add_request_qty(self):
        for record in self:
            record.total_add_request_qty=0
            if record.picking_id.non_serial_custom:
                items = record.picking_id.stock_request_item_ids.filtered(lambda r: r.product_id == record.product_id and r.nspr_picking_state not in ['confirm', 'assigned','done','cancel'] and r.requisition_status in ['pending'])
                record.total_add_request_qty = (sum(item.demand_qty for item in items))
                alternative_items = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.requisition_status in ['pending'] and r.nspr_picking_state not in ['confirm', 'assigned','done','cancel'] and r.is_alternative_product == True)
                if record.total_add_request_qty < record.total_required_qty:
                    record.show_reset_stock = False
                if alternative_items:
                    record.total_add_request_qty = sum(item.demand_qty for item in alternative_items)

    @api.depends('picking_id.alternative_request_item_ids.nspr_picking_state','picking_id.available_alternative_item_ids', 'picking_id.alternative_request_item_ids.requisition_status','picking_id.alternative_request_item_ids.is_alternative_product','total_cancel_qty','total_add_request_qty')
    def _compute_alternative_show_stock(self):
        for record in self:
            record.show_stock=False
            if record.picking_id.non_serial_custom:
                alternative_request_items = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id==record.product_id and r.requisition_status == 'pending' and (r.nspr_picking_state is None or r.nspr_picking_state == False) and r.is_alternative_product == True)
                alternative_items = record.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.nspr_picking_state in ['confirmed', 'assigned', 'done']  and r.is_alternative_product == True)
                available_alter_product = record.picking_id.available_alternative_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == record.product_id and r.available_alternative_product == True)
                unique_alt_products = {item.product_id.id for item in alternative_request_items}
                uni_alt_products = {item.product_id.id for item in alternative_items}
                total_uni_alt_qty = 0
                total_alt_available_qty =0
                if unique_alt_products and uni_alt_products:
                    total_alt_available_qty = sum( sum(quant.quantity - quant.reserved_quantity for quant in self.env['stock.quant'].sudo().search([('product_id', '=', alt_item),('location_id', '=', record.delivery_location.id)])) for alt_item in unique_alt_products)
                elif unique_alt_products:
                    total_alt_available_qty = sum( sum(quant.quantity - quant.reserved_quantity for quant in self.env['stock.quant'].sudo().search([('product_id', '=', alt_item),('location_id', '=', record.delivery_location.id)])) for alt_item in unique_alt_products)
                elif uni_alt_products:
                    total_uni_alt_qty = sum( sum(quant.quantity - quant.reserved_quantity for quant in self.env['stock.quant'].sudo().search([('product_id', '=', alt_item), ('location_id', '=', record.delivery_location.id)])) for alt_item in uni_alt_products)
                else:
                    total_alt_available_qty =0
                    total_uni_alt_qty = 0
                total_demand_qty = sum(item.demand_qty for item in alternative_request_items)+sum(item.demand_qty for item in alternative_items) + total_alt_available_qty + total_uni_alt_qty
                if total_demand_qty==record.total_required_qty:
                    record.show_stock = True
                elif available_alter_product:
                    record.show_stock = True
                else:
                    record.show_stock = False


    @api.depends('total_request_qty','total_required_qty')
    def _compute_submitted_requisition(self):
        for record in self:
            if record.total_request_qty == record.total_required_qty:
                record.is_submitted_requisition = True
            else:
                record.is_submitted_requisition = False

    # @api.depends('product_id', 'location_id','hide_view_button','is_submitted_requisition','delivery_location','picking_id.move_ids_without_package')
    # def _compute_total_stock_onhand_qty(self):
    #     for move in self:
    #         if move.product_id:
    #             quants = self.env['stock.quant'].sudo().search([
    #                 ('product_id', '=', move.product_id.id),
    #                 ('location_id', '=', move.delivery_location.id)
    #             ])
    #             total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
    #             move.stock_onhand_qty = total_available_qty
    #             move.stock_onhand = move.stock_onhand_qty
    #         else:
    #             move.stock_onhand_qty = 0
    #             move.stock_onhand = move.stock_onhand_qty


    @api.onchange('product_id')
    def _onchange_move_product_id(self):
        for record in self:
            if record.product_id:
                record.product_uom =  record.product_id.product_tmpl_id.uom_id.id
    # @api.depends('total_required_qty','pro_qty','total_warranty_stock_qty','product_id', 'location_id','hide_view_button','is_submitted_requisition','delivery_location')
    # def _compute_remaining_qty(self):
    #     for move in self:
    #         # Search all related returns and deliveries
    #         all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(move.origin))])
    #         all_deliveries = self.env['stock.picking'].search([('origin', '=', move.origin)])
    #         all_sales_return = self.env['nsp.sales.return'].search([ ('nsp_id', '=', move.picking_id.id)])
    #         # original_qty_done = move.quantity
    #         # Get related quantities
    #         total_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == move.product_id).mapped('done'))
    #         alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id), ('is_alternative_product', '=', True),('nspr_picking_state', '=', 'done'),('request_picking_id', '=', move.picking_id.id)], limit=1)
    #         available_alter_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id), ('available_alternative_product', '=', True),('request_picking_id', '=', move.picking_id.id)], limit=1)
    #         if alternative_product:
    #             product_id = alternative_product.product_id
    #             total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product_id).mapped('quantity'))
    #         elif available_alter_product:
    #             available_product = available_alter_product.product_id
    #             total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == available_product).mapped('quantity'))
    #         else:
    #             total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))
    #         # total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))
    #         total_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))
    #
    #         # Calculate remaining quantity for this product line
    #         move.remaining_qty =( total_sales_return_qty + total_delivered_qty + total_return_qty)
    #         # move.remaining_qty = total_delivered_qty
    #         move.delivery_qty = total_delivered_qty
    #         move.return_qty = total_delivered_qty
    #         move.return_to_customer_qty = total_sales_return_qty

    @api.depends('product_id', 'picking_id')
    def _compute_remaining_qty(self):
        for move in self:
            if not move.product_id or not move.origin:
                move.remaining_qty = 0
                move.delivery_qty = 0
                move.return_qty = 0
                move.return_to_customer_qty = 0
                continue
            all_deliveries = self.env['stock.picking'].search([('origin', '=', move.origin)])
            total_delivered_qty = 0
            for rec in all_deliveries.move_ids_without_package:
                if rec.received_product_id == move.product_id:
                    product = rec.received_product_id
                else:
                    product = move.product_id
                total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))

            # Returns
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(move.origin))])
            total_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))

            # Sales Return
            sales_returns = self.env['nsp.sales.return'].search([ ('nsp_id', '=', move.picking_id.id)])
            total_sales_return_qty = sum( sales_returns.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == move.product_id).mapped('done'))

            move.remaining_qty = total_sales_return_qty + total_delivered_qty + total_return_qty
            move.delivery_qty = total_delivered_qty
            move.return_qty = total_return_qty
            move.return_to_customer_qty = total_sales_return_qty
            # move.return_to_customer = total_sales_return_qty
