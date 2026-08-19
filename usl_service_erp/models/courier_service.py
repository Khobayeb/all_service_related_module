from odoo import api, fields, models


class CourierService(models.Model):
    _name = 'courier.service'
    _description = 'Courier Service'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Courier Name", tracking=True)
    cn = fields.Char(string="Courier Code", required=True, copy=False, readonly=True, default=lambda self: ('New'))
    address = fields.Char(string="Address")
    contact_person = fields.Char(string="Contact Person")
    mobile_no = fields.Char(string="Mobile No")
    email = fields.Char(string="Email")

    @api.model
    def create(self, vals):
        if vals.get('cn', 'New') == 'New':
            vals['cn'] = self.env['ir.sequence'].next_by_code('courier.service') or 'New'
        return super(CourierService, self).create(vals)