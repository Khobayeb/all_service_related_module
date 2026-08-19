from odoo import api, fields, models, _
from datetime import date


class ServiceOrderDeliveryApproval(models.Model):
    _name = 'service.delivery.config'
    _description = 'Service Order Delivery Approval'
    _rec_name = "user_branch"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    user_branch = fields.Many2one('res.branch', string="Branch", tracking=True)
    user_name = fields.Many2many('res.users', string="Approve Admin", tracking=True)
    active = fields.Boolean(default=True, string='Active', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)