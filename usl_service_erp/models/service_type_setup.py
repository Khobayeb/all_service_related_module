from odoo import api, fields, models, _


class ServiceTypeSetup(models.Model):
    _name = "service.type.setup"
    _description = "Service Type Setup"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    so_service_type = fields.Many2one('service.type', string="SO Service Type", tracking=True)
    service_item = fields.Many2many('product.product',domain="[('type', '=', 'service')]", string="Service Item", tracking=True)



