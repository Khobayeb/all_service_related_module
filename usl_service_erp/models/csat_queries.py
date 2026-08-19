from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class CsatQueries(models.Model):
    _name = "csat.queries"
    _description = 'Csat Queries'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'query'

    query = fields.Char("Query")
    department_ids = fields.Many2many('operating.unit', string="Department(s)")


class CsatResponses(models.Model):
    _name = "csat.responses"
    _description = 'Csat Responses'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'query_id'

    query_id = fields.Many2one('csat.queries', "Query")
    type = fields.Selection([
        ('text', 'Text'),
        ('selection', 'Selection'),
    ], string="Response Type")
    selection_ids = fields.Many2many('csat.selection', string="Add Responses")


class CsatSelection(models.Model):
    _name = "csat.selection"
    _rec_name = 'name'

    name = fields.Char()
