from pyarrow import string

from odoo import api, fields, models, _
from datetime import date
from datetime import datetime

from odoo.addons.test_convert.tests.test_env import field
from odoo.exceptions import ValidationError, UserError


class SoReplacedProductLine(models.Model):
    _name = 'so.replaced.product.line'

    order_id = fields.Many2one('field.service',string='order id')
    picking_id = fields.Many2one('stock.picking', string="Stock Picking", ondelete="cascade")
    product_id = fields.Many2one('product.product',string='Replaced Product')
    # alternative_product_ids = fields.Many2many(
    #         'product.product','so_replace_pp',string="Alternative Products",
    #         compute="_compute_alternative_products",store=True
    #         )
    alternate_product = fields.Many2one('product.product', string="Alternate Product")
    product_uom_qty = fields.Float(string="Demand")
    quantity_done = fields.Float(string="Done")
    product_uom = fields.Many2one('uom.uom', string='Unit of Measure')
    product_flag = fields.Selection([('so_product', 'SO Product'), ('consumed_product', 'Consumed Product')],
                                    track_visibility='onchange', string='Product Type')
    location_id = fields.Many2one('stock.location', 'Source Location')
    location_dest_id = fields.Many2one('stock.location', 'Destination Location')

    # @api.depends('product_id')
    # def _compute_alternative_products(self):
    #     for record in self:
    #         if record.product_id:
    #             # Get alternative products from product template and convert them to product variants
    #             record.alternative_product_ids = record.product_id.product_tmpl_id.alternative_product_ids.mapped(
    #                 'product_variant_ids')
    #         else:
    #             record.alternative_product_ids = False
