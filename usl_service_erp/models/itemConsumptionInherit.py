from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ItemConsumptionInherit(models.Model):
    _inherit = 'stock.picking'
    _order = 'name DESC'

    is_consume_approve = fields.Boolean(compute='_is_consume_approve', string='approve', default=False)
    is_nonwarranty_so_to_warranty_part = fields.Boolean(default=False, string="IS Non-Warranty So to Warranty Part")

    def _is_consume_approve(self):
        for rec in self:
            if rec.is_return_requisition:
                if self.env.user.partner_id.id == rec.partner_id.id:
                    rec.is_consume_approve = True
                else:
                    rec.is_consume_approve = False
            else:
                x = self.env['item.consumption.approval'].search([('user_branch', '=', rec.branch_id.id)])
                if self.env.user.id in x.user_name.ids:
                    if self.env.user.service_department_id.id == rec.reference.departments.id:
                        rec.is_consume_approve = True
                    else:
                        rec.is_consume_approve = False
                else:
                    rec.is_consume_approve = False

    def action_consume_approved(self):
        for rec in self:
            if rec.is_return_requisition:
                rec.button_validate()
            elif rec.is_nonwarranty_so_to_warranty_part:
                rec.state='confirmed'
                for line in rec.move_ids_without_package:
                    line.state='confirmed'
            else:
                rec.state = 'approved'