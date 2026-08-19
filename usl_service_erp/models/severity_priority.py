from odoo import models, fields
class SeverityPriority(models.Model):
    _name = 'severity.priority'
    _description = 'Severity Priority Levels'
    _order = 'priority_value desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Severity Name', required=True, tracking=True)
    priority_value = fields.Integer(string='Priority Value', required=True, help="Higher number = higher priority", tracking=True)

    _sql_constraints = [
        ('name_uniq', 'unique(name)', 'Priority name must be unique!'),
    ]