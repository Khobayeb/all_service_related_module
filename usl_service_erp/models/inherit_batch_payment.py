from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, frozendict


class InheritAccountBatchPayment(models.Model):
    _inherit = 'batch.payment'

    service_order_id = fields.Many2one('field.service', string='SO Reference')
    bulk_service_order_id = fields.Many2one('bulk.field.service', string='Bulk SO Reference')
    is_from_field_service = fields.Boolean(string='Is From field Service')
