from email.policy import default

from odoo import models, fields, api, _
# from odoo.addons.test_impex.models import field
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, frozendict
# from odoo.tools.populate import compute


class ReopenSOWizard(models.TransientModel):
    _name = 'reopen.so.wizard'
    _description = 'Reopen SO wizard'

    service_order_id = fields.Many2one('field.service', string='Service Order')
    reason = fields.Text(string='Reason')
    visible_invoice = fields.Boolean(compute='_compute_visible_invoice')
    is_cancel_invoice = fields.Boolean('You want to cancel Invoice?',default=False)
    roleback_repair_status = fields.Selection([('under_diagnosis', 'Under Diagnosis'), ('ready_to_delivery', "Ready To Delivery")], default='under_diagnosis')
    @api.depends('service_order_id')
    def _compute_visible_invoice(self):
        self.visible_invoice = False
        if self.service_order_id.warranty_status.is_warranty == True:
            self.visible_invoice = True
        else:
            self.visible_invoice = False

    def action_confirm_reopen(self):
        if not self.reason:
            raise ValidationError("Without given any reason you can't reopen Service Order!")

        if self.service_order_id.repair_status1.repair_status in ('Closed/Delivered', 'Canceled/Delivered','Sales Return(STBL)'):
            val_list = {}
            if not val_list:
                val_list.update({
                    'so_reopen': True,
                    'so_reopen_reason': self.reason,
                    'reopen_state': 'waiting_for_reopen',
                    'roleback_repair_status': self.roleback_repair_status
                })
            if self.is_cancel_invoice:
                val_list.update({
                    'cancel_invoice': True
                })
            self.service_order_id.write(val_list)

