# models/cancel_reason_wizard.py
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime


class CancelReasonWizard(models.TransientModel):
    _name = 'cancel.reason.wizard'
    _description = 'Cancellation Reason Wizard'

    reason = fields.Text(string="Cancellation Reason", required=True)
    service_order_id = fields.Many2one('field.service', string="Service Order", required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        # Get the active_id from context when wizard is opened
        if self._context.get('active_id'):
            active_model = self._context.get('active_model')
            if active_model == 'field.service':
                res['service_order_id'] = self._context['active_id']
        return res

    def action_confirm_cancel(self):
        self.ensure_one()

        # Validate service_order_id exists
        if not self.service_order_id:
            raise UserError(_("No Service Order specified."))

        if not self.service_order_id.exists():
            raise UserError(_("The specified Service Order no longer exists."))

        order = self.service_order_id

        try:
            # Post message to chatter
            message = _("Service Order cancelled. Reason: %s") % (self.reason)
            order.message_post(body=message)

            # Change state to cancelled
            order.write({'state': 'cancel'})

            # Set cancel-type repair status so that reports can detect this as a cancelled SO
            cancel_status = self.env['repair.status'].search(
                [('repair_status', '=ilike', 'Canceled/Delivered%')],
                limit=1
            )
            if cancel_status:
                order.repair_status1 = cancel_status.id

            # Update service transaction log with cancel information
            log_id = self.env['service.transaction.log'].search(
                [('service_order_id', '=', order.id)],
                limit=1
            )
            if log_id:
                log_id.write({
                    'diagnosis_cancel_by': self.env.user.id,
                    'diagnosis_cancel_by_name': self.env.user.partner_id.name,
                    'diagnosis_cancel_date_time': datetime.now(),
                    'diagnosis_cancel_reason': self.reason,
                })

            # Cancel any related onsite engineer board record
            onsite_engr_board = self.env['onsite.engr.board'].sudo().search(
                [('service_order', '=', self.service_order_id.id)],
                limit=1
            )
            if onsite_engr_board:
                onsite_engr_board.state = 'cancelled'

        except Exception as e:
            raise UserError(_("Error cancelling order: %s") % str(e))

        return {'type': 'ir.actions.act_window_close'}