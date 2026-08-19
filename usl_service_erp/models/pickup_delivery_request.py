from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PickupDeliveryRequest(models.Model):
    _name = "pickup.delivery.req"
    _description = 'Pickup Delivery Request'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'name'
    _order = 'id desc'

    name = fields.Char(readonly=True, default=lambda self: _('New'), string="Reference")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority", default='0')
    job_type = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Job Type", required=True)
    company_id = fields.Many2one('res.company', string="Company", default=lambda self: self.env.company)
    branch_id = fields.Many2one('res.branch', string="Branch", required=True,
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    service_order = fields.Many2one('field.service', "Service Order")
    # product_id = fields.Many2one('product.product', "Service Item")
    product_group_id = fields.Many2one('product.group',string="Product (Group)")
    qty = fields.Float(string="Quantity", required=True)
    customer_id = fields.Many2one('res.partner', string="Customer", required=True)
    assigner_remarks = fields.Text(string="Remarks")
    logistic_user_id = fields.Many2one('res.users', "Delivery Man")
    max_pickup_time = fields.Float(string="Max Time To Pickup (In Hours)")
    assigner_user_id = fields.Many2one('res.users', string="Assign By", default=lambda self: self.env.user.id)
    schedule_date = fields.Date(string='Schedule Date', default=fields.Date.today)
    assign_date = fields.Datetime(string="Assign Date", default=fields.Datetime.now())
    phone = fields.Char(string='Phone')
    mobile = fields.Char(string='Mobile', required=True)
    email = fields.Char(string='Email')
    pickup_street = fields.Char(string="Street", required=True)
    pickup_area = fields.Many2one('customer.area.setup', string="Area", required=True)
    pickup_district = fields.Many2one('customer.area.setup', string="District", required=True,
                                      domain=[('parent_area', '=', False)])
    pickup_country = fields.Many2one('res.country', string="Country", required=True)
    state = fields.Selection(
        [('draft', 'Draft'), ('confirmed', 'Confirmed'), ('handed_over', 'Handed Over'), ('done', 'Job Done')], string='Status',
        default='draft', readonly=True, tracking=True)
    state_a = fields.Selection(related='state', tracking=False)
    state_b = fields.Selection(related='state', tracking=False)
    show_receive = fields.Boolean(default=False)
    show_handover = fields.Boolean(default=False)
    job_count = fields.Integer(compute='compute_job_count')

    @api.onchange('customer_id')
    def _onchange_customer_id(self):
        if self.customer_id:
            self.phone = self.customer_id.phone or ''
            self.mobile = self.customer_id.mobile or ''
            self.email = self.customer_id.email or ''
            address_parts = filter(None, [
                self.customer_id.street,
                self.customer_id.street2,
                self.customer_id.city,
                self.customer_id.state_id.name if self.customer_id.state_id else "",
                self.customer_id.zip,
            ])
            self.pickup_street = ", ".join(address_parts)
            self.pickup_country = self.customer_id.country_id if self.customer_id.country_id else False
        else:
            self.phone = ''
            self.mobile = ''
            self.email = ''
            self.pickup_street = ''
            self.pickup_country = ''

    @api.onchange('pickup_district')
    def _onchange_pickup_district(self):
        self.pickup_area = False
        if self.pickup_district:
            return {
                'domain': {
                    'pickup_area': [
                        ('parent_area.area_name', '=', self.pickup_district.area_name)
                    ]
                }
            }
        else:
            return {'domain': {'pickup_area': [('id', '=', False)]}}

    @api.model
    def create(self, vals):
        res = super(PickupDeliveryRequest, self).create(vals)
        if vals.get('name', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('pickup.delivery.req') or _('New')
            res.name = val
        return res

    def copy(self, default=None):
        default = default or {}
        default['name'] = _('New')
        return super(PickupDeliveryRequest, self).copy(default=default)

    def compute_job_count(self):
        j_count = 0
        for record in self:
            j_count = self.env['pickup.delivery.board'].search_count([('request_id', '=', self.id)])
        record.job_count = j_count

    def action_confirm(self):
        self.ensure_one()
        self.state = 'confirmed'

        job_vals = {
            'request_id': self.id,
            'company_id': self.company_id.id,
            'customer_id': self.customer_id.id,
            'assigner_user_id': self.assigner_user_id.id,
            'schedule_date': self.schedule_date,
            'branch_id': self.branch_id.id,
            'phone': self.phone,
            'mobile': self.mobile,
            'email': self.email,
            'pickup_street': self.pickup_street,
            'pickup_area': self.pickup_area.id,
            'pickup_district': self.pickup_district.id,
            'pickup_country': self.pickup_country.id,
            'job_type': self.job_type,
            'max_pickup_time': self.max_pickup_time,
            # 'product_id': self.product_id.id,
            'product_group_id': self.product_group_id.id,
            'qty': self.qty,
            'assign_date': self.assign_date,
            'priority': self.priority,
            'remarks': self.assigner_remarks,
            'single_request': True,
            'service_order': self.service_order.id,
            'logistic_user_id': self.logistic_user_id.id,
        }

        self.env['pickup.delivery.board'].create(job_vals)

    def action_handover(self):
        job = self.env['pickup.delivery.board'].sudo().search([('request_id', '=', self.id)])
        if job:
            job.state = 'picked'
            self.show_handover = False
            self.state = 'handed_over'

    def action_receive(self):
        job = self.env['pickup.delivery.board'].sudo().search([('request_id', '=', self.id)])
        if job:
            job.state = 'delivered'
        self.state = 'done'
        self.show_receive = False

    def view_requested_job(self):
        tree_id = self.env.ref("usl_service_erp.pickup_delivery_board_tree_view")
        form_id = self.env.ref("usl_service_erp.pickup_delivery_board_form_view")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Pickup & Delivery',
            'res_model': 'pickup.delivery.board',
            'domain': [('request_id', '=', self.id)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {},
            'target': 'current',
        }
