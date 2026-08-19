from odoo import api, fields, models, _


class FieldServiceDepartment(models.Model):
    _name = "field.service.priority.level"
    _description = "Field Service Priority Level"
    _rec_name = 'priority_level'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    priority_level = fields.Char(string="Priority Level", required=True, tracking=True)
    active = fields.Boolean(string="Active",  default=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)


