from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError
from odoo.fields import first


class TatFailedReasonWizard(models.TransientModel):
    _name = "diagnosis.cancel.reason"
    _description = 'Diagnosis cancel reason wizard'


    order_id = fields.Many2one('field.service')
    diagnosis_id = fields.Many2one('diagnosis.repair')
    reason = fields.Text()


    def action_confirm(self):
        if self.reason:
            self.diagnosis_id.write({
                'diagnosis_cancel_reason': self.reason,
                'state': 'approved'
            })
            log_ids = self.env['service.transaction.log'].search([('service_order_id', '=', self.order_id.id)])
            if log_ids:
                log_ids.write({
                    'product_return_reason': self.reason,
                })
        else:
            raise ValidationError('Give a valid reason')

