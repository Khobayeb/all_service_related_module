from odoo import api, fields, models, _


class WarrantyVoidReason(models.Model):
    _name = "warranty.void.reason"
    _description = "Warranty Void Reason"
    _rec_name = "name"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    name = fields.Char(string='Name', tracking=True)
    active = fields.Boolean(string='Active', default=True, copy=False, tracking=True)


