from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError
from odoo.tools.float_utils import float_compare


class NonSerialProductDeliveryInherit(models.Model):
    _inherit = "stock.picking"
    _order = 'name desc'

    non_serial_delivery = fields.Boolean(default=False)
    delivery_sl = fields.Char(readonly=True, default=lambda self: _('New'), string="Delivery Serial No.")
    receive_date = fields.Date(default=fields.Datetime.now, string="Receive Date", tracking=True)
    branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    currency = fields.Many2one('res.currency', string="Currency")
    delivery_count = fields.Integer(string='Delivery Count')
    remark = fields.Text(string="Remark")

    cn = fields.Many2one('courier.receive.line', string="Courier CN")

    @api.onchange('company_id')
    def _onchange_company_id(self):
        if self.non_serial_delivery:
            stock_type = self.env['stock.type.config'].search([('name', '=', 'Warranty')], limit=1)
            self.stock_type_id = stock_type
            warehouses = self.env['stock.warehouse'].search([
                ('is_warranty_warehouse', '=', True), ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.env.company.id)
            ])
            picking_types = self.env['stock.picking.type'].search([
                ('warehouse_id', 'in', warehouses.ids),
                ('warehouse_id.company_id', '=', self.env.user.company_id.id),
                ('code', '=', 'outgoing')
            ])
            return {
                'domain': {'picking_type_id': [('id', 'in', picking_types.ids)]}
            }

    @api.model
    def create(self, values):
        # stock_type = self.env['stock.type.config'].search([('name', '=', 'Warranty')], limit=1)
        # values['stock_type_id'] = stock_type
        if 'move_ids_without_package' in values.keys():
            for val in values['move_ids_without_package']:
                # val[2]['location_dest_id'] = values['location_dest_id'] if values['location_dest_id'] else None
                # val[2]['location_id'] = values['location_id'] if values['location_id'] else None
                if len(val) > 2 and isinstance(val[2], dict):  # Ensure we have values dict
                    # Use get() with default None to avoid KeyError
                    location_dest_id = values.get('location_dest_id')
                    location_id = values.get('location_id')

                    if location_dest_id is not None:
                        val[2]['location_dest_id'] = location_dest_id
                    if location_id is not None:
                        val[2]['location_id'] = location_id
        res = super(NonSerialProductDeliveryInherit, self).create(values)
        if values.get('delivery_sl', _('New')) == _('New'):
            if res.picking_type_id.code == 'outgoing' \
                    and res.non_serial_delivery == True:
                val = self.env['ir.sequence'].next_by_code('non.serial.product.delivery') or _('New')
                res.name = val
        return res

    def action_cancel(self):
        res = super(NonSerialProductDeliveryInherit,self).action_cancel()
        for record in self:
            if record.non_serial_delivery:
                picking = self.env['stock.picking'].search([('name', 'ilike', record.origin)], limit=1)
                if picking:
                    picking.nspr_delivery_tag = False
            if self.origin:
                original_name = self.origin.replace("Return of ", "").strip()
                picking_customer_return = self.env['stock.picking'].search([('name', 'ilike', original_name)], limit=1)
                if picking_customer_return.nspr_return_tag:
                    picking_customer_return.nspr_return_tag = False
        return res

    class StockBackorderConfirmationInherit(models.TransientModel):
        _inherit = 'stock.backorder.confirmation'

        def process(self):
            pickings_to_do = self.env['stock.picking']
            pickings_not_to_do = self.env['stock.picking']
            for line in self.backorder_confirmation_line_ids:
                if "default_move_ids_without_package" in self._context.keys():
                    ctx = dict(self.env.context)
                    ctx.pop('default_move_ids_without_package', None)
                    self = self.with_context(ctx)

                if line.to_backorder is True:
                    pickings_to_do |= line.picking_id
                else:
                    pickings_not_to_do |= line.picking_id

            for pick_id in pickings_not_to_do:
                moves_to_log = {}
                for move in pick_id.move_ids:
                    if float_compare(move.product_uom_qty,
                                     move.quantity,
                                     precision_rounding=move.product_uom.rounding) > 0:
                        moves_to_log[move] = (move.quantity, move.product_uom_qty)
                pick_id._log_less_quantities_than_expected(moves_to_log)

            pickings_to_validate = self.env.context.get('button_validate_picking_ids')
            if pickings_to_validate:
                pickings_to_validate = self.env['stock.picking'].browse(pickings_to_validate).with_context(
                    skip_backorder=True)
                if pickings_not_to_do:
                    pickings_to_validate = pickings_to_validate.with_context(
                        picking_ids_not_to_backorder=pickings_not_to_do.ids)
                return pickings_to_validate.button_validate()
            return True

class StockMoveInheritNSPD(models.Model):
    _inherit = 'stock.move'

    received_product_id = fields.Many2one('product.product', string='Received Product')
    received_product_qty = fields.Float(string='Received Qty')

    @api.constrains('quantity', 'product_uom_qty')
    def _check_quantity_limit(self):
        for rec in self:
            if not rec.picking_id.custom_operation_receive and rec.quantity > rec.product_uom_qty:
                raise ValidationError(_(
                    "Quantity cannot be greater than Demand Quantity.Product: %s\n" "Demand Quantity: %s\n""Done Quantity: %s\n""Origin: %s") % (rec.product_id.display_name or '',rec.product_uom_qty, rec.quantity,rec.picking_id.name or ''))