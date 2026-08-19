
from odoo import api, fields, models, _
from datetime import date


class CommunicationMedia(models.Model):
    _name = 'communication.media'
    _description = 'Communication Media'
    _rec_name = "communication_media"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    communication_media = fields.Char(string='Communication Media', tracking=True)
    active = fields.Boolean(string="Active", default=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)