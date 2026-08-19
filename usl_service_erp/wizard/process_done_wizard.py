from odoo import models, fields


class DoneMessageWizard(models.TransientModel):
    _name = 'done.message'
    _description = "Show Message"

    message = fields.Text('Message', required=True)

    def action_close(self):
        return {'type': 'ir.actions.act_window_close'}
