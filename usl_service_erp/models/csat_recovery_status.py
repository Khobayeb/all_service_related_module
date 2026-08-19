# from custom_module.usl_hrm_restful.common import default
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class CsatRecoveryStatus(models.Model):
    _name = 'csat.recovery.status'
    _rec_name = 'status'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    status = fields.Char("Status", tracking=True)
    is_done_state = fields.Boolean("Is Done State", default=False, tracking=True)