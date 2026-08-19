from odoo import api, fields, models, _


class TransectionType(models.Model):
    _name = "transection.type"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name=fields.Char(tracking=True)
    group=fields.Char(string="Group", tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
