from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class EtaActionWizard(models.TransientModel):
    _name = 'eta.action.onsite.wizard'
    _description = 'ETA Action Onsite Wizard'

    eta = fields.Datetime(string="ETA")
    reason = fields.Text(string="Reason")
    eta_exists = fields.Boolean()

    def action_submit(self):
        pickup_delivery_id = self.env.context.get('pickup_delivery_board_id')
        pickup_delivery_object = self.env['onsite.engr.board'].search([('id', '=', pickup_delivery_id)])
        pickup_delivery_object.eta = self.eta
        if self.reason:
            pickup_delivery_object.reschedule_reason = self.reason