# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def write(self, vals):
        # Check if tracking is being modified
        if 'tracking' in vals:
            for product in self:
                if product.tracking != vals['tracking']:
                    # Get all variant IDs
                    variant_ids = product.product_variant_ids.ids

                    # Check for existing stock moves in one query
                    has_stock_moves = self.env['stock.move'].search_count([
                        ('product_id', 'in', variant_ids)
                    ], limit=1) > 0
                    if not has_stock_moves:
                        has_stock_moves = self.env['stock.move'].search_count(
                            [('product_id.product_tmpl_id', '=', product.id)], limit=1) > 0
                    # Check for existing stock move lines
                    has_move_lines = self.env['stock.move.line'].search_count([('product_id', 'in', variant_ids)],
                                                                              limit=1) > 0
                    if not has_move_lines:
                        has_move_lines = self.env['stock.move.line'].search_count(
                            [('product_id.product_tmpl_id', '=', product.id)], limit=1) > 0

                    if has_stock_moves or has_move_lines:
                        raise ValidationError(
                            _("Cannot change tracking method for product '%s'. This product already has transactions. Tracking can only be set on products without inventory history.") % product.name)

        return super(ProductTemplate, self).write(vals)
