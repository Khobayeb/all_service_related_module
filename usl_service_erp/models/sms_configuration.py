from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SmsConfiguration(models.Model):
    _name = 'sms.conf'
    _description = 'SMS Configuration'
    _rec_name = 'company_id'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    type = fields.Selection([
        ('sms', 'SMS'),
        ('email', 'Email')
    ], required=True)
    event = fields.Selection([
        ('receive', 'Item Receive'),
        ('ready_for_delivery', 'Ready for Delivery'),
        ('service_invoice', 'Service Invoice'),
        ('sales_invoice', 'Sales Invoice'),
        ('collection', 'Collection'),
        ('delivery', 'Item Delivery'),
        ('item_pickup', 'Pickup (Logistic)'),
        ('pickup_delivery', 'Delivery (Logistic)'),
        ('onsite', 'Onsite (Logistic)'),
        ('price_query', 'Price Query Quotation'),
    ], required=True)
    state = fields.Selection(selection=[
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('cancel', 'Cancelled')
    ], string='Status', required=True, readonly=True, copy=False, tracking=True, default='draft')

    sms_api_url = fields.Char(string='SMS API URL')
    message_box_sms = fields.Text(string='Message', placeholder='Write a message for the customer...')
    email_sub = fields.Char(string='Subject')
    email_body = fields.Text(string='Body', placeholder='Write the body of email for the customer...')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company.id)

    def action_active_config(self):
        self.ensure_one()
        self.write({
            'state': 'active',
        })

    def action_inactive_config(self):
        self.ensure_one()
        self.write({
            'state': 'inactive',
        })

    def action_cancel(self):
        self.ensure_one()
        self.write({
            'state': 'cancel',
        })