from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class ProductReceivedWizard(models.TransientModel):
    _name = 'product.received.wizard'
    _description = 'Product Received Wizard'

    ref = fields.Char(string='Reference')
    product_received_lines = fields.One2many('product.received.line', 'received_id', string='Received Lines')
    picking_id = fields.Many2one('stock.picking', string='Picking')
    @api.model
    def default_get(self, fields):
        res = super(ProductReceivedWizard, self).default_get(fields)
        context = self.env.context

        if 'default_items_data' in context:
            items_data = context.get('default_items_data', [])
            product_received_lines = []

            for item in items_data:
                product_received_lines.append((0, 0, {
                    'product_id': item['product_id'],
                    'quantity': item['demand_qty'],
                    'requisition_picking_id': item['requisition_picking_id'],
                }))

            res['product_received_lines'] = product_received_lines

        if 'default_ref' in context:
            res['ref'] = context['default_ref']

        if 'default_picking_id' in context:
            res['picking_id'] = context['default_picking_id']

        return res

    def action_confirm(self):
        requisition = self.env['stock.picking'].search([('is_request_requisition', '=', True),('state', '=', 'assigned'),('requisition_no', '=', self.ref)])
        if not requisition:
            raise ValidationError(_('No requisition found.Please, Allocate First!'))
        for req in requisition:
            if req.state != 'assigned':
                raise ValidationError(_('This Requisition is not allocated yet!'))
            req.button_validate()
            request_items = self.env['stock.request.item'].search([('requisition_picking_id', '=', req.id)])
            for item in request_items:
                item.nspr_picking_state = req.state
                item.requisition_status = 'received'
            nsp_item = self.picking_id
            if nsp_item:
                nsp_item.nsp_item_received = True
                nsp_item.is_requisition = False
                nsp_item.submit_requisition = False
            stock_request = self.env['stock.move'].search([('picking_id', '=', req.id)])
            stock_moves = self.env['stock.move'].search([('picking_id', '=', self.picking_id.id)])
            for mov in stock_request:
                for move in stock_moves:
                    if move.product_id ==mov.product_id:
                        # total_warranty_qty = self._compute_total_warranty_qty_for_move(move)
                        # move.total_warranty_stock_qty += mov.product_uom_qty
                        move.total_received_qty += mov.product_uom_qty

    # def _compute_total_warranty_qty_for_move(self, move):
    #     total_warranty_qty = 0
    #     if move.product_id:
    #         if move.total_warranty_stock_qty <= move.product_uom_qty:
    #             total_warranty_qty = move.product_uom_qty - move.total_warranty_stock_qty
    #     return total_warranty_qty


class ProductReceivedLine(models.TransientModel):
    _name = 'product.received.line'
    _description = 'Product Received Line'

    received_id = fields.Many2one('product.received.wizard', string='Wizard Reference')
    quantity = fields.Float(string='Quantity', digits='Product Unit of Measure')
    product_id = fields.Many2one('product.product', string='Product')
    state = fields.Char(string='Status', compute='_compute_picking_state', store=True)
    requisition_picking_id = fields.Many2one('stock.picking', string='Picking')

    @api.depends('requisition_picking_id')
    def _compute_picking_state(self):
        for line in self:
            line.state = line.requisition_picking_id.state if line.requisition_picking_id else False


