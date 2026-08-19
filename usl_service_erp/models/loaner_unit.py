from odoo import models,fields,api,_

class LoanerUnit(models.Model):
    _inherit = 'loaner.unit'

    service_order_id = fields.Many2one('field.service', string="Service Order")
