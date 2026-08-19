from odoo import api, fields, models, _
from datetime import date

list1 = list(range(31))
list2 = list(range(31))
tuple = [(str(list1[i]), str(list2[i])) for i in range(0, len(list1))]

class ClaimaManagement(models.Model):
    _name = 'claim.management'
    _description = 'Claim Management'
    _rec_name = "name"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    name=fields.Char(string='Department/Brand',compute='create_name', tracking=True)
    dept = fields.Many2one('field.service.department', string='Department', tracking=True)
    brand = fields.Many2one('product.brand', string='Brand', tracking=True)
    claim_date1 = fields.Selection(tuple, string='Schedule Day of the Month',required=True, tracking=True)
    periods = fields.Selection([
        ('1', '1 month'),
        ('2', '2 months'),
        ('3', '3 months'),
        ('6', '6 months')], default='1', string='Period',required=True,tracking=True)
    unite_price = fields.Integer(string="Unit Price",required=True,tracking=True)
    type = fields.Selection([('splc', 'Serial Product Labour Claim'),
                             ('nsplc', 'Non Serial Product Labour Claim')],string='Claim Type',required=True, tracking=True)
    duration = fields.Integer(string="Claim Date")
    claim_date = fields.Integer(string='Schedule Day of the Month')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    property_account_creditor_price_difference = fields.Many2one(
        'account.account', string="Price Difference Account", company_dependent=True,required=True,tracking=True,
        help="This account is used in automated inventory valuation to " \
             "record the price difference between a purchase order and its related vendor bill when validating this vendor bill.")

    property_account_income_id = fields.Many2one('account.account', company_dependent=True,tracking=True,
                                                 string="Income Account", required=True,

                                                 help="Keep this field empty to use the default value from the product category.")
    property_account_expense_id = fields.Many2one('account.account', company_dependent=True,tracking=True,
                                                  string="Expense Account",required=True,

                                                  help="Keep this field empty to use the default value from the product category. If anglo-saxon accounting with automated valuation method is configured, the expense account on the product category will be used.")

    @api.depends('dept', 'brand')
    def create_name(self):
        for rec in self:
            if rec.type == 'splc':
                rec.name = rec.dept.name
            else:
                rec.name = rec.brand.name

    @api.onchange("claim_date1")
    def _onchange_schedule_time(self):
        self.claim_date = int(self.claim_date1)

    @api.onchange("periods")
    def _onchange_periods(self):
        self.duration = int(self.periods) * 30

    @api.onchange("dept")
    def _onchange_dept_name(self):
        product=self.env['product.product'].search([('name','=',self.dept.name),('type','=','service'),('product_type','=','sp')])
        self.unite_price = product.list_price

