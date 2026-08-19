from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError

class ServiceCommunication(models.Model):
    _name = 'service.communication'
    _description = 'Service Communication'


    user_id = fields.Many2one('res.partner', string='User', default=lambda x:x.env.user.id)
    date = fields.Datetime(string='Date')
    remarks = fields.Text(string='Remarks')
    order_id = fields.Many2one('field.service', string='Order Id', ondelete='cascade')