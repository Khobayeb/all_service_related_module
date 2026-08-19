from odoo import api, fields, models
from odoo.exceptions import ValidationError


class CourierReceive(models.Model):
    _name = 'courier.receive'
    _description = 'Courier Receive'
    _rec_name = 'courier_id'


    courier_id = fields.Many2one('courier.service',string="Courier Name", required=True)
    rcn = fields.Char(string="Courier Code", required=True, copy=False, readonly=True, default=lambda self: ('New'))
    priority = fields.Selection([
        ('0', '0'),
        ('1', '1'),
        ('2', '2'),
        ('3', '3'),
        ('4', '4'),
        ('5', '5')
    ])
    receive_date = fields.Datetime(string="Receive Date", default=fields.Datetime.now, required=True)
    receive_by = fields.Char(
        string="Received By",
        readonly=True,
        default=lambda self: self.env.user.name
    )

    booking_date = fields.Date(string="Booking Date", default=fields.Date.context_today)
    booked_by = fields.Char(string="Booked By")
    remarks = fields.Text(string="Remarks")


    contact_person = fields.Char(related='courier_id.contact_person', string="Contact Person")
    courier_address = fields.Char(related='courier_id.address', string="Address")
    courier_mobile = fields.Char(related='courier_id.mobile_no', string="Mobile")
    courier_email = fields.Char(related='courier_id.email', string="Email")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
    ], default='draft', string='Status', required=True)
    courier_receive_lines = fields.One2many('courier.receive.line', 'receive_id', string='Product Lines')

    def action_confirm(self):
        for rec in self:
            rec.state = 'confirmed'

    @api.model
    def create(self, vals):
        if vals.get('rcn', 'New') == 'New':
            vals['rcn'] = self.env['ir.sequence'].next_by_code('courier.service') or 'New'
        return super(CourierReceive, self).create(vals)


class CourierReceiveLine(models.Model):
    _name = 'courier.receive.line'
    _description = 'Courier Receive Line'
    _rec_name = 'cn_number'

    receive_id = fields.Many2one('courier.receive', string='Item Group')
    partner_id = fields.Many2one('res.partner', string="Customer", required=True)
    customer_address = fields.Char(related='partner_id.contact_address', string="Customer Address")
    customer_mobile = fields.Char(related='partner_id.mobile', string="Customer Mobile")
    customer_email = fields.Char(related='partner_id.email', string="Customer Email")

    product = fields.Text(string='Product', required=True)
    lot_qty = fields.Float(string="Packaging Lot Qty", required=True)
    cn_number = fields.Char(string="Courier CN", required=True)
    payment_status = fields.Selection([
        ('paid', 'Paid'),
        ('due', 'Due'),
        ('credit', 'Credit'),
    ], string='Payment Status', required=True)

    booking_date = fields.Date(string="Booking Date", default=fields.Date.context_today, required=True)
    booked_by = fields.Char(string="Booked By", required=True)
    booking_contact = fields.Char(string="Booking Contact Number")
    amount = fields.Float(string="Amount")

#     If **Payment Status = Paid**
#        Amount is automatically set to `0`
#        Amount field is **readonly**
    @api.onchange('payment_status')
    def _payment_status_wise_amount(self):
        for record in self:
            if record.payment_status == 'paid':
                record.amount = 0
    #      If **Payment Status = Due / Credit**
    #        Amount field becomes **editable**
    #        Amount must be **greater than 0**

    @api.constrains('payment_status', 'amount')
    def _check_amount(self):
        for record in self:
            if record.payment_status == 'paid':
                if record.amount != 0:
                    record.amount = 0
                    # raise ValidationError('Amount must be 0 for paid status')
            elif record.payment_status in ('due', 'credit'):
                if record.amount <= 0:
                    raise ValidationError('Amount must be greater than 0')