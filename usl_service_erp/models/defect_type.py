from odoo import fields,models,api


class DefectType(models.Model):
    _name = 'defect.type'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="name", tracking=True)
    code = fields.Char(string="Code", tracking=True)