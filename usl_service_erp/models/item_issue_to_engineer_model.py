from lxml.objectify import deannotate

from odoo import api, fields, models, _
# from odoo.addons.base.models.qweb import frozendict
from odoo.exceptions import ValidationError


class ItemIssueToEngineer(models.Model):
    _name = 'item.issue.to.engineer'
    _description = 'ItemIssueToEngineer'
    state = fields.Selection(
        [('draft', 'Draft'), ('submit_for_approval', 'Submit For Approval'), ('approved', 'Approved'),
         ('done', 'Done'), ('declined', 'Declined')], default='draft')

    def action_draft(self):
        return self.write({'state': 'draft'})

    def action_declined(self):
        return self.write({'state': 'declined'})

    def action_approved(self):
        # for rec in self.product_line_ids:
        #     existing_quant_line = self.env['stock.quant'].search(
        #         [('product_id', '=', rec.product_id.id), ('location_id', '=', self.location_id.id)])
        #     if existing_quant_line:
        #         existing_quant_line.write({
        #             'reserved_quantity': existing_quant_line.reserved_quantity - rec.product_qty,
        #             'quantity': existing_quant_line.quantity - rec.product_qty,
        #         })
        return self.write({'state': 'approved'})

    def action_waiting_for_approval(self):
        # for result in self:
        #     for rec in result.product_line_ids:
        #         rec.assigned_engineer = result.user.id
        #         if rec.product_id.tracking == 'none':
        #             existing_quant_line = result.env['stock.quant'].search(
        #                 [('product_id', '=', rec.product_id.id), ('location_id', '=', result.location_id.id)])
        #             if existing_quant_line:
        #                 if existing_quant_line.quantity >= rec.product_qty:
        #                     existing_quant_line.write({
        #                         'reserved_quantity': existing_quant_line.reserved_quantity + rec.product_qty,
        #                     })
        #                 else:
        #                     raise ValidationError("Reserve Quantity is greater than Product Quantity")
        #             else:
        #                 raise ValidationError("There is No Product like" + rec.product_id.name + "In This Location")
        #         else:
        #             total_count = result.env['stock.quant'].search_count([
        #                 ('product_id', '=', rec.product_id.id), ('location_id', '=', result.location_id.id),
        #                 ('reserved_quantity', '=', 0), ('quantity', '>', 0)
        #             ])
        #             if total_count >= rec.product_qty:
        #                 result.env['stock.quant'].search_count([
        #                     ('product_id', '=', rec.product_id.id), ('location_id', '=', result.location_id.id),
        #                     ('reserved_quantity', '=', 0), ('quantity', '>', 0)],limit=rec.product_qty).write({
        #
        #                 })
        #             else:
        #                 raise ValidationError("Reserve Quantity is greater than Product Quantity")

            return self.write({'state': 'submit_for_approval'})

    def action_reserve(self):

        return self.write({'state': 'done'})

    def action_return(self):
        return