from fs.wrap import read_only
from pyarrow import string

from odoo import api, fields, models, _
from datetime import datetime
from odoo.exceptions import ValidationError


class PartsClaimOrderLine(models.Model):
    _name = "parts.claim.order.line"
    _description = "Parts Claim Order Line"

    parts_claim_order_id = fields.Many2one('parts.claim.order', string="Parts Claim Order" )
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(string="Quantity")
    location_id = fields.Many2one('stock.location', string="Source Location")
    location_dest_id = fields.Many2one('stock.location', string="Destination Location")
    date = fields.Datetime(string="Date")
    brand_id = fields.Many2one('product.brand',string="brand")
    origin = fields.Char(string="Order No.")
    branch_id = fields.Many2one('res.branch',String="Origin Branch")
    unit_price = fields.Float(string="Unit Price", digits='Product Price', help="Unit price of the product.")
    def_unit_price = fields.Float(string="DEF Unit Price", digits='Product Price', help="Unit price of the product.")
    last_purchase_price = fields.Float(string="Last Purchase Price", digits='Product Price',
                                       help="Last purchase price of the product.")
    serial_no = fields.Char(string="Serial No.")
    total_price = fields.Float(string="Subtotal",compute='_compute_total_price')
    purchase_taxes = fields.Many2one('account.tax', string="Taxes", domain="[('type_tax_use','=','sale')]")
    move_id = fields.Many2one('stock.move', string="Stock Move")
    claim_id = fields.Many2one('so.item.consumption', string="Claim Id")
    claimed_quantity = fields.Float(string="Claimed Quantity", required=True, default=0.0)
    unit_price_changed = fields.Boolean(string="Price Changed", default=False)
    service_type = fields.Many2one('service.type', string='Service Type')

    engineer = fields.Many2one('res.users',string="Engineer")
    fixed_amt = fields.Integer(string="Fixed Labour Amount", store=True)
    # distance_amount = fields.Integer(String="Labour Amt Distance Wise")
    distance_amount = fields.Integer(String="Labour Amt Distance Wise")
    total_labour_amt = fields.Integer(String="Total Labour Amt",compute='_compute_total_labour_amt')
    so_id= fields.Many2one('field.service',string="So ID")

    # def create(self, vals_list):
    #     res = super().create(vals_list)
    #     return res


    @api.onchange('unit_price')
    def onchange_unit_price(self):
        if self.unit_price and self._origin.unit_price != self.unit_price:
            self.unit_price_changed = True
            # print(self.unit_price_changed)


    @api.depends('fixed_amt', 'distance_amount')
    def _compute_total_labour_amt(self):
        for record in self:
            fixed_amount = record.fixed_amt if record.fixed_amt else 0
            distance_amount = record.distance_amount if record.distance_amount else 0
            record.total_labour_amt = fixed_amount + distance_amount

    @api.depends('quantity', 'unit_price')
    def _compute_total_price(self):
        for rec in self:
            rec.total_price = rec.quantity * rec.unit_price if rec.quantity and rec.unit_price else 0.0

    # def unlink(self):
    #     """Custom unlink method for claim order lines"""
    #     for line in self:
    #         # Add any custom logic before deletion here
    #         # Example: Prevent deleting if the state is not draft
    #         if line.claim_order_id.state != 'draft':
    #             raise UserError("You can only delete lines in draft state.")
    #     # Call super to actually delete the record
    #     return super(PartsClaimOrderLine, self).unlink()


