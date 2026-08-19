from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime


class ItemConsumption(models.Model):
    _name = "item.consumption.log"
    _description = "Item Consumption Log"

    stock_picking_id = fields.Many2one('stock.picking')
    order_id = fields.Many2one('field.service', string="Service Order Number")
    part = fields.Many2one('product.product', string="Part", tracking=True, required=True)
    qty = fields.Integer(string="Quantity", default=1)
    bad_ct_serial_no = fields.Char(string="Bad CT/Serial No")
    good_ct_serial_no = fields.Many2one('stock.lot', string="Good CT/Serial No", domain="[('id','in',good_ct)]")
    so_item_consumption_id = fields.Many2one('so.item.consumption',string='Item Consumption')
    stock_type = fields.Many2one('stock.type.config', string="Stock Type", domain=[('is_active', '=', True)],compute='_compute_stock_type',store=True)
    picking_type_id = fields.Many2one('stock.picking.type',string="Operation Type")



    # @api.depends('order_id')
    # def _compute_stock_type(self):
    #     for rec in self:
    #         if rec.order_id:
    #             rec.stock_type = self.env['stock.type.config'].search(
    #                 # [('name', '=', rec.order_id.warranty_status.name)]).id // write below
    #                 [('name', '=', rec.so_item_consumption_id.stock_type)]).id
    #         else:
    #             rec.stock_type = False

    @api.depends('order_id')
    def _compute_stock_type(self):
        for rec in self:
            if rec.order_id and rec.so_item_consumption_id:
                # Get label from selection
                label = dict(rec.so_item_consumption_id._fields['stock_type'].selection).get(
                    rec.so_item_consumption_id.stock_type
                )
                rec.stock_type = self.env['stock.type.config'].search(
                    [('name', '=', label)], limit=1
                ).id
            else:
                rec.stock_type = False




