from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from odoo.tests.common import Form
from odoo.exceptions import ValidationError
from datetime import datetime

import time



class NspClaim(models.Model):
    _inherit = 'sale.order'
    p_type=fields.Selection([('sp', 'Serial Product'),
                                   ('nsp', 'Non Serial Product')], string='Product Type')
    dept = fields.Many2one('field.service.department', string='Department')


    def _action_confirm(self):
        if self.part_claim == True and self.p_type == 'sp':
            for i in self.order_line:
                x = i.consu_id
                consu = self.env['item.consumption.lines'].search([('id', '=', x.id)])
                consu.spr_claim_tag = True
            self.order_line._action_launch_stock_rule()
        return super(NspClaim, self)._action_confirm()

    def _claim_approve(self):
        for rec in self:
            x = self.env['claim.approval.config'].search([('user_branch', '=', rec.branch_id.id)])
            if self.env.user.id in x.user_name.ids:
                rec.claim_approve = True
            else:
                rec.claim_approve = False


    @api.model
    def create(self, vals):
        res = super(NspClaim, self).create(vals)
        if vals.get('claim_no', ('New')) == ('New'):
            if res.part_claim == True and res.p_type == 'sp':
                val = self.env['ir.sequence'].next_by_code('serial.product.claim') or _('New')
                res.name = val
        return res

    @api.onchange('dept', 'partner_id', 'from_date', 'to_date')
    def _onchange_dept(self):
        if self.dept and self.partner_id and self.from_date and self.to_date:
            for rec in self:
                service_orders = self.env['field.service'].search([
                    ('order_date', '>=', self.from_date),
                    ('order_date', '<=', self.to_date),
                    ('branch_name', '=', self.env.user.branch_id.id),
                    ('departments', '=', rec.dept.id),
                ])
                item_consu=[]
                for j in service_orders:
                    x=self.env['item.consumption'].search([('order_id','=',j.id)])
                    if x.id != False:
                        item_consu.append(x)
                rec.order_line = [(5, 0, 0)]
                rec.sale_order_option_ids = [(5, 0, 0)]
                line = [(5, 0, 0)]
                line1 = [(5, 0, 0)]
                x = 0
                for i in item_consu:
                    for service in i.item_consumption_line_ids:
                        if service.spr_claim_tag == False:
                            x = x + service.part.list_price
                            line.append((0, 0, {
                                'product_id': service.part.id,
                                'product_uom': service.part.product_tmpl_id.uom_id.id,
                                'brand': service.part.brand.id,
                                'branch_id': self.env.user.branch_id.id,
                                'price_unit': service.part.list_price,
                                'name': service.part.product_tmpl_id.name,
                                'consu_id':service.id,
                                'service_order_id': service.item_consumption_id.order_id.id,
                                'price_subtotal': service.part.list_price,
                                'bad_ct':service.bad_ct_serial_no
                            }))
                            if self.partner_id:
                                line1.append((0, 0, {
                                    'product_id': service.part.id,
                                    'price_unit': service.part.list_price,
                                    'name': service.part.product_tmpl_id.uom_id.name,
                                    'uom_id': service.part.product_tmpl_id.uom_id.id,
                                }))
                                rec.sale_order_option_ids = line1
                            rec.order_line = line

    def action_view_invoice(self):
        res=super(NspClaim, self).action_view_invoice()
        if 'default_part_claim' in self.env.context.keys() and self.env.context.get(
                'default_part_claim') == True:
                res['context'].update({
                    'default_part_claim_flag': True,

                })
        return  res






class NspServiceChargeMoveline(models.Model):
    _inherit = 'sale.order.line'
    bad_ct= fields.Char(string="Defective Serial")
    service_order_id = fields.Many2one('field.service', string="Service Order")



