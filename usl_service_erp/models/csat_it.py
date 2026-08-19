from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class OperatingUnitInherit(models.Model):
    _inherit = 'operating.unit'

    is_sony = fields.Boolean(string="Sony?",default=False)
    is_samsung = fields.Boolean(string="Samsung?",default=False)
    is_honor = fields.Boolean(string="Honor?",default=False)
    is_huawei = fields.Boolean(string="Huawei?",default=False)


class CsatIt(models.Model):
    _name = "csat.it"
    _description = 'Customer Satisfaction Score for IT'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'sl'

    sl = fields.Char(string="Serial", default=lambda self: _('New'))
    month = fields.Selection([
        ('jan', 'January'),
        ('feb', 'February'),
        ('mar', 'March'),
        ('apr', 'April'),
        ('may', 'May'),
        ('jun', 'June'),
        ('jul', 'July'),
        ('aug', 'August'),
        ('sep', 'September'),
        ('oct', 'October'),
        ('nov', 'November'),
        ('dec', 'December'),
    ], string="Month", default=lambda self: self._default_month())
    csat_state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('done', 'Done')], string='Status',
        default='draft', readonly=True, tracking=True)
    so_id = fields.Many2one('field.service', "Service Order", readonly=True)
    so_branch = fields.Many2one('res.branch', string="Branch", related='so_id.branch_name')
    product_id = fields.Many2one('product.product', string="Product", related='so_id.product_id')
    product_brand_id = fields.Many2one('product.brand', string="Brand", related='product_id.brand_id')
    order_date = fields.Datetime(string="Order Date", related='so_id.order_date')
    serial = fields.Char(string="IMEI/Serial Number", related='so_id.imei_no')
    warranty_status_id = fields.Many2one('warranty.status', string="Warranty Status", related='so_id.warranty_status')
    department_id = fields.Many2one('operating.unit', string="Department", related='so_id.departments')
    dealer_id = fields.Many2one('res.partner', string="Dealer", related='so_id.retail')
    customer_id = fields.Many2one('res.partner', string="Customer", readonly=True)
    customer_mobile = fields.Char(string="Mobile Number", related='customer_id.mobile')
    customer_phone = fields.Char(string="Phone Number", related='customer_id.phone')
    customer_email = fields.Char(string="Email", related='customer_id.email')
    item_receiver_id = fields.Many2one('res.users', string="Received By", related='so_id.user_id', readonly=True)
    complaint_desc = fields.Text(string="Complaint Description", readonly=True)
    state = fields.Many2one('repair.status', string="Repair Status", related='so_id.repair_status1', readonly=True)
    delivery_date = fields.Datetime(string="Delivery Date", related='so_id.delivery_date')
    delivered_by = fields.Many2one('res.users', related='so_id.delivery_by')
    service_type_id = fields.Many2one('service.type', string="Service Type", related='so_id.service_type', readonly=True)
    call_date = fields.Datetime(string="Calling Date", default = fields.Date.context_today)
    qms_branch = fields.Many2one('res.branch', string="QMS Token Mentioned Branch?")
    paid_amount = fields.Float(string="Paid Amount")
    remarks = fields.Text(string="Remarks")
    attempts = fields.Integer(string="Attempt(s)")
    times_visited = fields.Integer(string="How many times visit for repair?")
    call_status_id = fields.Many2one('call.status', string="Calling Status")
    return_reason_id = fields.Many2one('return.reason', string="Return Reason for Cancel Call")
    low_rating_reason_id = fields.Many2one('low.rating.reason', string="Why marked bellow 4?")
    waiting_time = fields.Char(string="Waiting Time")
    serving_time = fields.Char(string="Customer Serving Time at Branch")
    center_feedback = fields.Char(string="Service Center Infrastructure Feedback")
    got_token = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('not_sure', 'Not Sure'),
    ], string="Did the Customer get QMS Token?")
    front_desk_informed_token = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('not_sure', 'Not Sure'),
    ], string="Did the Front Desk Inform to Get the Token?")
    environment = fields.Selection([
        ('great', 'Excellent'),
        ('yes', 'Satisfactory'),
        ('no', 'Not Satisfactory'),
    ], string="Service Center Environment?")
    was_informed = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('not_sure', 'Not Sure'),
    ], string="Was the Customer Informed Before Product Return To Customer")
    is_paid = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('not_sure', 'Not Sure'),
    ], string="Paid the Bill?")
    got_rec_paper = fields.Selection([
        ('yes', 'Yes'),
        ('no', 'No'),
        ('not_sure', 'Not Sure'),
    ], string="Got Money Receipt?")
    is_satisfied = fields.Selection([
        ('yes', 'Satisfied'),
        ('no', 'Dissatisfied'),
        ('neutral', 'Neutral'),
    ], string=" Satisfied/Dissatisfied")
    engineer_behavior = fields.Selection([
        ('yes', 'Satisfied'),
        ('no', 'Dissatisfied'),
        ('neutral', 'Neutral'),
    ], string="Engineer Behavior")
    front_desk_exec = fields.Selection([
        ('1', 'Very Poor'),
        ('2', 'Poor'),
        ('3', 'Average'),
        ('4', 'Satisfactory'),
        ('5', 'Excellent'),
    ], string="Front Desk Executive Behavior Mark (1-5)")
    satisfaction_mark = fields.Selection([
        ('1', 'Very Poor'),
        ('2', 'Poor'),
        ('3', 'Average'),
        ('4', 'Satisfactory'),
        ('5', 'Excellent'),
    ], string="Satisfaction Mark (1-5)")

    is_sony = fields.Boolean(string="Sony?", related='department_id.is_sony')
    is_samsung = fields.Boolean(string="Samsung?", related='department_id.is_samsung')
    is_honor = fields.Boolean(string="Honor?", related='department_id.is_honor')
    is_huawei = fields.Boolean(string="Huawei?", related='department_id.is_huawei')

    csat_line_ids = fields.One2many('csat.line', 'csat_id')

    def btn_init_csat(self):
        self.csat_state = 'in_progress'

    def btn_mark_done(self):
        self.csat_state = 'done'

    @api.model
    def _default_month(self):
        so_id = self.env.context.get('default_so_id')
        so = self.env['field.service'].search([('id', '=', so_id)])
        if so.order_date:
            month_code = fields.Date.to_date(so.order_date).strftime('%b').lower()
            return month_code
        return False

    @api.model
    def create(self, vals):
        res = super(CsatIt, self).create(vals)
        if vals.get('sl', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('csat.it') or _('New')
            res.sl = val
        return res

    def copy(self, default=None):
        default = default or {}
        default['sl'] = _('New')
        return super(CsatIt, self).copy(default=default)

class CsatLine(models.Model):
    _name = 'csat.line'

    csat_id = fields.Many2one('csat.it')
    # query_id = fields.Many2one('csat.queries', string="Query")
    response_text = fields.Text()
    # response_selection = fields.Many2one('csat.selection', string="Response")
    # response_selection_ids = fields.Many2many('csat.selection', string="Response", compute='get_response_domain')

    # @api.depends('query_id')
    # def get_response_domain(self):
    #     for rec in self:
    #         return []
            # if rec.query_id:
            #     response_id = self.env['csat.responses'].search([('query_id', '=', rec.query_id.id)],limit=1)
            #     rec.response_selection_ids = response_id.selection_ids




class CallStatus(models.Model):
    _name = 'call.status'

    name = fields.Char()


class ReturnReason(models.Model):
    _name = 'return.reason'

    name = fields.Char()


class LowRatingReason(models.Model):
    _name = 'low.rating.reason'

    name = fields.Char()


