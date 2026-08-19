from odoo import api, fields, models, _
from datetime import date


class EngineerObservation(models.Model):
    _name = 'engineer.observation'
    _description = 'Engineer Observation'
    _rec_name = "engineer_observation"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    engineer_observation = fields.Char(string="Engineer Observation", tracking=True)
    active = fields.Boolean(string='Active', default=True, tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
