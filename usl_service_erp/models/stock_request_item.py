from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
# from odoo.tools.populate import compute


class StockRequestItem(models.Model):
    _name = 'stock.request.item'

    request_picking_id = fields.Many2one('stock.picking')
    product_id = fields.Many2one('product.product', string="Part", tracking=True, required=True)
    demand_qty = fields.Float(string="Demand Quantity")
    location_id = fields.Many2one('stock.location', string="Source Location")
    location_dest_id = fields.Many2one('stock.location', string='Destination Location')
    reference = fields.Char(string='Reference')
    request_diagnosis_id= fields.Many2one('diagnosis.repair')
    part_line_id=fields.Many2one('add.part')
    state=fields.Selection([('new','New'),('old','Old')],string="State")
    receive_status=fields.Selection([('pending','Pending'),('received','Received'),('return','Return')],string="Receive Status")
    dr_picking_id=fields.Many2one('stock.picking',string="Transaction")
    received_picking_id=fields.Many2one('stock.picking',string="Transaction")
    dr_picking_state=fields.Selection([('assigned','Assigned'),('confirmed','Confirm'),('done','Done')],related="dr_picking_id.state", string="Transaction Status")
    receive_qty=fields.Float(string="Received Quantity")
    return_qty=fields.Float(string="Return Quantity")
    allocated_lot=fields.Many2many('stock.lot',compute="set_allocated_lot")
    # receive_all=fields.Boolean()
    lot_id=fields.Many2many('stock.lot',string="Return Lots",domain="[('id','in',allocated_lot)]")

    company_id=fields.Many2one('res.company',default=lambda self:self.env.company.id)
    get_product_tracking=fields.Selection([('serial','By Unique Serial Number'),('none','No Tracking')],related="product_id.tracking")
    # compute_qty=fields.Float(compute="_demo_compute")
    requisition_status=fields.Selection([('pending','Pending'),('confirm','Confirm'),('allocated','Allocated'),('received','Received'),('cancel','Cancel')],string="Requisition Status")


    modify_demand_qty=fields.Float(string="Modify Demand Quantity")
    show_prepare_stock_remove_button=fields.Boolean(compute="_set_show_prepare_stock_remove_button")
    initial_return_qty=fields.Float(string="Initial Return Qty")
    stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type")

    @api.depends('modify_demand_qty')
    def _set_show_prepare_stock_remove_button(self):
        for rec in self:
            rec.show_prepare_stock_remove_button=False
            if rec.modify_demand_qty>0:
                rec.show_prepare_stock_remove_button = True

    def remove_prepare_request(self):
        for rec in self:
            rec.part_line_id.request_qty-=rec.modify_demand_qty
            rec.demand_qty-=rec.modify_demand_qty
            if rec.demand_qty==0:
                rec.unlink()
            else:
                rec.modify_demand_qty=0

    def remove_processed_request(self):
        for rec in self:
            if rec.product_id.tracking=='serial':
                if rec.dr_picking_id.move_ids_without_package.filtered(lambda x:x.product_id.id==rec.product_id.id).move_line_ids:
                    raise ValidationError("Product Lot already assigned you can not remove it.")
                else:
                    if rec.initial_return_qty==0:
                        return ValidationError("Noting to be return")
                    else:
                        get_move=rec.dr_picking_id.move_ids_without_package.filtered(lambda x:x.product_id.id==rec.product_id.id)
                        get_move.product_uom_qty=rec.demand_qty-rec.initial_return_qty

                        rec.demand_qty-=rec.initial_return_qty
                        rec.receive_qty-=rec.initial_return_qty
                        rec.part_line_id.request_qty -= rec.initial_return_qty
                        rec.initial_return_qty=0
                        if get_move.product_uom_qty==0:
                            get_move.state='draft'
                            rec.unlink()
                            get_move.unlink()

            elif rec.product_id.tracking=='none':
                if rec.dr_picking_id.move_ids_without_package.filtered(
                        lambda x: x.product_id.id == rec.product_id.id).move_line_ids:
                    raise ValidationError("Product already assigned you can not remove it.")
                else:
                    if rec.initial_return_qty == 0:
                        return ValidationError("Noting to be return")
                    else:
                        get_move = rec.dr_picking_id.move_ids_without_package.filtered(
                            lambda x: x.product_id.id == rec.product_id.id)
                        get_move.product_uom_qty = rec.demand_qty - rec.initial_return_qty

                        rec.demand_qty -= rec.initial_return_qty
                        rec.receive_qty -= rec.initial_return_qty
                        rec.part_line_id.request_qty -= rec.initial_return_qty
                        rec.initial_return_qty = 0
                        if get_move.product_uom_qty == 0:
                            get_move.state = 'draft'
                            rec.unlink()
                            get_move.unlink()


    @api.onchange('lot_id')
    def set_serial_product_qty(self):
        for rec in self:
            if rec.product_id.tracking=='serial':
                rec.return_qty=len(rec.lot_id)

    # @api.onchange('receive_all')
    # def set_all_as_receive(self):
    #     for rec in self:
    #         if rec.receive_all==True:
    #             rec.lot_id=rec.allocated_lot
    #         else:
    #             rec.lot_id=None

    # @api.depends('company_id')
    # def set_allocated_lot(self):
    #     for rec in self:
    #         get_lots=rec.dr_picking_id.move_ids_without_package.move_line_ids.lot_id
    #         rec.allocated_lot=get_lots

    @api.depends('company_id', 'dr_picking_id')
    def set_allocated_lot(self):
        for rec in self:
            if rec.dr_picking_id and rec.product_id:
                move_lines = rec.dr_picking_id.move_ids_without_package.filtered(
                    lambda m: m.product_id.id == rec.product_id.id
                ).mapped('move_line_ids')

                rec.allocated_lot = move_lines.mapped('lot_id')
            else:
                rec.allocated_lot = False

    def receive_requisition(self):
        for rec in self:
            rec.dr_picking_id.button_validate()
            rec.receive_status = 'received'
    #     return rec
            # get_all_line_for_same_picking=rec.request_diagnosis_id.pending_stock_request_item_ids.filtered(lambda x:x.dr_picking_id.id == rec.dr_picking_id.id)
            # for line in get_all_line_for_same_picking:
            #     line.receive_status='received'

    requisition_picking_id = fields.Many2one('stock.picking')
    nspr_picking_state = fields.Char(string='Picking Status')
    cancel_request_line = fields.Boolean(string='Cancel Requisition', default=False)
    button_hide = fields.Boolean(string='Cancel Requisition Button Hide', default=False)
    is_alternative_product = fields.Boolean(string='Is Alternative Products', default=False)
    remove_button_hide1 = fields.Boolean(string='Remove Button Hide', compute='_compute_alternative_remove_button', store=True)
    remove_button_hide2 = fields.Boolean(string='Remove Button Hide', compute='_compute_alternative_remove_button', store=True)
    remove_button_hide3 = fields.Boolean(string='Remove Button Hide', compute='_compute_alternative_remove_button', store=True)
    main_product_id = fields.Many2one('product.product', string='Actual Product')
    available_alternative_product = fields.Boolean(string='Available Alternative Products', default=False)

    def action_cancel_requisition(self):
        self.ensure_one()
        requisition_picking = self.env['stock.picking'].search([('is_request_requisition', '=', True), ('id', '=', self.requisition_picking_id.id)])

        if requisition_picking:
            if requisition_picking.state == 'confirmed':
                move_line = requisition_picking.move_ids_without_package.filtered(lambda move: move.product_id.id == self.product_id.id)
                other_move_lines = requisition_picking.move_ids_without_package.filtered(lambda move: move.product_id.id != self.product_id.id)

                if move_line and other_move_lines:
                    move_line.unlink()
                    requisition_picking.state = 'confirmed'
                    self.nspr_picking_state = 'cancel'
                    self.requisition_status = 'cancel'
                    self.cancel_request_line = True
                else:
                    self.nspr_picking_state = requisition_picking.state = 'cancel'
                    self.requisition_status = 'cancel'
                    self.cancel_request_line = True
            else:
                raise ValidationError(_('This Requisition is not possible to cancel yet!'))
        else:
            raise ValidationError(_('Requisition not found or not related to the current item!'))


    def alternative_remove_line(self):
        for rec in self:
            if rec.is_alternative_product:
                rec.unlink()
            else:
                rec.unlink()


    @api.depends('nspr_picking_state','available_alternative_product')
    def _compute_alternative_remove_button(self):
        for rec in self:
            if rec.is_alternative_product:
                if rec.is_alternative_product and (rec.nspr_picking_state is None or rec.nspr_picking_state == False):
                    rec.remove_button_hide2 = True
                else:
                    rec.remove_button_hide2 = False
            elif rec.available_alternative_product:
                    rec.remove_button_hide3 = True
            else:
                if rec.nspr_picking_state is None or rec.nspr_picking_state == False:
                    rec.remove_button_hide1 = True
                else:
                    rec.remove_button_hide1 = False

    def available_alternative_remove_line(self):
        for rec in self:
            if rec.available_alternative_product:
                rec.unlink()
            else:
                rec.unlink()



