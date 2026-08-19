from charset_normalizer import from_path

from odoo import api, fields, models, _


class ReturnFromEngineer(models.Model):
    _name = 'return.engineer'
    _description = 'Return from Engineer'

    name = fields.Char(string='Name', default=lambda self: _('New'))
    user_id = fields.Many2one('res.users', string='User', default=lambda self: self.env.user)
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse',
                                   default=lambda self: self.env.user.context_default_warehose_id.id)
    return_item_ids = fields.One2many('item.return.line', 'return_id', string="Return Items")
    state = fields.Selection(
        [('draft', 'Draft'), ('approval', 'Waiting For Approval'), ('approved', 'Approved'), ('cancel', 'Cancel')],
        default='draft')

    @api.model
    def create(self, vals):
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('item.return.engineer') or _('New')
        res = super(ReturnFromEngineer, self).create(vals)

        return res

    def action_draft(self):
        return self.write({'state': 'draft'})

    def action_approval(self):
        return self.write({'state': 'approval'})

    def action_approved(self):
        source_location_id = self.env['stock.location'].search([('location_id', '=', self.warehouse_id.id)])
        for rec in self.return_item_ids:
            if rec.product_id:
                if not rec.is_serial:
                    existing_quant = self.env['stock.quant'].search(
                        [('location_id', '=', source_location_id.id), ('product_id', '=', rec.product_id.id)])
                    existing_quant.write({
                        'reserved_quantity': existing_quant.reserved_quantity - rec.return_qty,
                    })
                else:
                    existing_quant = self.env['stock.quant'].search(
                        [('location_id', '=', source_location_id.id), ('product_id', '=', rec.product_id.id),
                         ('lot_id', 'in', rec.serial_number.ids)])
                    existing_quant.write({
                        'reserved_quantity': 0,
                    })

        return self.write({'state': 'approved'})

    def action_cancel(self):
        return self.write({'state': 'cancel'})


class ReturnFromEngineerLine(models.Model):
    _name = 'item.return.line'
    _description = 'Return from Engineer Item Lines'

    return_id = fields.Many2one('return.engineer', string='Return from Engineer')
    product_id = fields.Many2one('product.product', string='Product', domain="[('id','in',default_product_ids)]")
    default_product_ids = fields.Many2many('product.product', string='Default Product',
                                           compute='_compute_default_product_ids')
    location_id = fields.Many2one('location.location', string='Location', )
    picking_id = fields.Many2one('stock.picking', string='Picking', domain="[('id','in',default_picking_ids)]")
    default_picking_ids = fields.Many2many('stock.picking', string='Default Picking',
                                           compute='_compute_default_picking_ids')
    serial_number = fields.Many2many('stock.lot', string='Product Serial Number',
                                     domain="[('id','in',default_serial_numbers)]")
    default_serial_numbers = fields.Many2many('stock.lot', string='Default Serial Numbers',
                                              compute='_compute_default_serial_numbers')
    is_serial = fields.Boolean(string='Serial Number', compute='_compute_is_serial', default=False, store=True)
    return_qty = fields.Integer(string='Return Quantity')
    total_reserved_quantity = fields.Integer(string='Total Reserved Quantity',
                                             compute='_compute_total_reserved_quantity')

    @api.onchange('product_id')
    def _compute_total_reserved_quantity(self):
        if self.product_id:
            result1 = self.env['product.product'].search([('id', '=', self.product_id.id)])
            if result1:
                res = self.env['product.template'].search([('id', '=', result1.product_tmpl_id.id)])
                if res.tracking != 'none':
                    result = self.env['stock.move'].search(
                        [('product_id', '=', self.product_id.id), ('engineer_id', '=', self.env.user.id)])
                    move_ids = result.mapped('id')
                    line_res = self.env['stock.move.line'].search([('move_id', 'in', move_ids)])
                    lot_ids = line_res.mapped('lot_id').ids
                    existing_quant = self.env['stock.quant'].search([('lot_id', 'in', lot_ids),('reserved_quantity','>',0)])
                    self.total_reserved_quantity = sum([data.reserved_quantity for data in existing_quant])


    @api.onchange('product_id')
    def _compute_is_serial(self):
        for rec in self:
            if rec.product_id:
                result = rec.env['product.product'].search([('id', '=', rec.product_id.id)])
                if result:
                    res = rec.env['product.template'].search([('id', '=', result.product_tmpl_id.id)])
                    if res.tracking == 'none':
                        rec.is_serial = False
                    else:
                        rec.is_serial = True
                else:
                    rec.is_serial = False
            else:
                rec.is_serial = False

    @api.onchange('product_id')
    def _compute_default_product_ids(self):
        for rec in self:
            user = self.env.user
            stock_moves = self.env['stock.move'].search([('engineer_id', '=', user.id)])
            product_ids = stock_moves.mapped('product_id').ids
            rec.default_product_ids = product_ids

    @api.onchange('product_id')
    def _compute_default_picking_ids(self):
        for rec in self:
            user = rec.env.user
            if rec.product_id:
                stock_moves = rec.env['stock.move'].search(
                    [('engineer_id', '=', user.id), ('product_id', '=', rec.product_id.id)])
                rec.default_picking_ids = stock_moves.mapped('picking_id').ids
            else:
                stock_moves = rec.env['stock.move'].search([('engineer_id', '=', user.id)])
                rec.default_picking_ids = stock_moves.mapped('picking_id').ids

    @api.onchange('product_id', 'picking_id')
    def _compute_default_serial_numbers(self):
        if self.product_id and self.picking_id:
            result = self.env['stock.move'].search(
                [('product_id', '=', self.product_id.id), ('engineer_id', '=', self.env.user.id),('picking_id','in',self.picking_id.ids)])
            move_ids = result.mapped('id')
            line_res = self.env['stock.move.line'].search([('move_id', 'in', move_ids)])
            self.default_serial_numbers = line_res.mapped('lot_id').ids
        elif self.product_id and not self.picking_id:
            result = self.env['stock.move'].search(
                [('product_id', '=', self.product_id.id), ('engineer_id', '=', self.env.user.id),])
            move_ids = result.mapped('id')
            line_res = self.env['stock.move.line'].search([('move_id', 'in', move_ids)])
            self.default_serial_numbers = line_res.mapped('lot_id').ids
        else:
            result = self.env['stock.move'].search([('engineer_id', '=', self.env.user.id)])
            move_ids = result.mapped('id')
            line_res = self.env['stock.move.line'].search([('move_id', 'in', move_ids)])
            # line_res.mapped('lot_id').ids
            self.default_serial_numbers = []
