from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class PickupDeliveryCancelWizard(models.TransientModel):
    _name = 'pickup.delivery.cancel'
    _description = 'Pickup Delivery Cancel Wizard'

    reason = fields.Text(string="Reason")

    def action_submit(self):
        pickup_delivery_id = self.env.context.get('pickup_delivery_board_id')
        pickup_delivery_object = self.env['pickup.delivery.board'].search([('id', '=', pickup_delivery_id)])
        if self.reason:
            pickup_delivery_object.cancel_reason = self.reason
            pickup_delivery_object.state = 'cancelled'
        if not self.reason:
            raise ValidationError("You must enter a reason to cancel a job!")