from odoo import models, fields, api, _
from odoo.exceptions import AccessError, UserError, ValidationError
import datetime
from datetime import date


class PriceQuery(models.Model):
    _name = 'price.query'

    requisition_id=fields.Many2one('usl.purchase.requisition',string="Purchase Req.")
    competitive_statement_id=fields.Many2one('competitive.statement', string="Competitive Statement")
    quotation_name=fields.Char(string="Quotation")
    vendor_id=fields.Many2one('res.partner',string="Vendor")
    product_id=fields.Many2one('product.product',string="Part")
    purchase_type=fields.Selection([('local','Local Purchase'),('foreign','Foreign Purchase')],string="Purchase Type")
    quantity=fields.Float(string="Quantity")
    unit_price=fields.Float(string="Unit Price")
    lead_time=fields.Integer(string="Lead Time(Days)")
    part_line_id=fields.Many2one('add.part')
    diagnosis_id=fields.Many2one("diagnosis.repair")
    state_id=fields.Many2one('approval.configuration.line',related="competitive_statement_id.state_id")
    show_approve_id=fields.Boolean(compute="_set_show_approval_btn")
    company_id=fields.Many2one('res.company',default=lambda self:self.env.company.id)
    sales_price = fields.Float(related='product_id.lst_price', string='Sales Price')


    @api.depends('company_id')
    def _set_show_approval_btn(self):
        for rec in self:
            rec.show_approve_id = False
            if rec.state_id.is_department_approve==True:
                rec.show_approve_id=True


    def approve_price_query(self):
        for rec in self:
            rec.competitive_statement_id.approve_button()
