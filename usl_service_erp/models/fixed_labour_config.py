from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class FixedLabourConfig(models.Model):
    _name = "fixed.labour.config"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'service_type'

    service_type = fields.Many2one('service.type', string='Service Type', tracking=True)
    customer_category = fields.Many2one('res.partner.category', string='Customer Category', tracking=True)
    customer = fields.Many2one('res.partner', string="Customer", tracking=True)
    item_category = fields.Many2one('product.category', string="Item Category", tracking=True)
    item_brand= fields.Many2one('product.brand', string="Item Brand", tracking=True)
    fixed_amount = fields.Integer(string="Amount (Taka)", tracking=True)
    company_id = fields.Many2one('res.company', string="Company",default=lambda self: self.env.company )
    is_non_serial = fields.Boolean(string="Is Non Serial", tracking=True)



