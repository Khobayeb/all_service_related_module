from odoo import fields,models,api


class DiagnosisRepairReason(models.Model):
    _name = 'reason.type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Diagnosis Repair Reason'
    _rec_name = 'name'

    name = fields.Char(string="name", tracking=True)
    active = fields.Boolean(default=True)

