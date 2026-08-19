# -*- coding: utf-8 -*-
from odoo import models, fields, api,_
from datetime import datetime
from odoo.exceptions import UserError,ValidationError

class NsprInvoiceWizard(models.TransientModel):
    _name = "nspr.invoice.wizard"
    _description = "NSPR Invoice Wizard"

    picking_id = fields.Many2one('stock.picking', string='Invoice Origin')
    wizard_line_ids = fields.One2many('nspr.invoice.wizard.line', 'wizard_id')

    def action_invoice(self):
        invoice_lines = []
        for line in self.wizard_line_ids:
            if line.price_diff <= 0:
                raise ValidationError( _("Price Difference must be greater than zero"))
        for rec in self:
            # find existing invoices for this picking
            existing_invoices = self.env['account.move'].search([('ref', '=', rec.picking_id.name), ('move_type', '=', 'out_invoice'),('state', '!=', 'cancel')])
            existing_invoice_lines = existing_invoices.mapped('invoice_line_ids')

            for line_rec in rec.wizard_line_ids:
                if line_rec.product_qty <= 0:
                    continue

                delivered_qty = line_rec.product_qty
                # already invoiced qty for this product
                invoiced_qty = sum(existing_invoice_lines.filtered( lambda l: l.product_id == line_rec.alternative_product_id).mapped('quantity'))
                remaining_qty = delivered_qty - invoiced_qty
                if remaining_qty > 0:
                    invoice_lines.append((0, 0, {
                        'product_id': line_rec.alternative_product_id.id,
                        'account_id': self.env['account.account'].search([('name', '=ilike', 'Product Sales%')],limit=1).id,
                        'quantity': remaining_qty,  # ✅ Only remaining qty
                        'price_unit': line_rec.price_diff,
                        'discount': 0.0,
                    }))

        if not invoice_lines:
            raise UserError(_("No new quantities to invoice. All delivered products are already invoiced."))

        # Fetch payment approval configuration
        state_id = self.env['payment.approval.configuration.line'].sudo().search([
            ('branch_id', '=', self.env.user.branch_id.id),
            ('model_id.model', '=', 'account.move'),
            ('company_id', '=', self.env.company.id),
            ('parent_state', '=', 'locked'),
            ('type', '=', 'out_invoice'),
            ('is_initial', '=', True)
        ])

        move_create = self.env['account.move'].with_context(check_move_validity=False).create({
            'move_type': 'out_invoice',
            'invoice_date': fields.Date.today(),
            'partner_id': rec.picking_id.partner_id.id if rec.picking_id.partner_id else False,
            'branch_id': rec.picking_id.branch_id.id if rec.picking_id.branch_id else False,
            'state_id': state_id.id if state_id else False,
            'ref': self.picking_id.name,
            'invoice_line_ids': invoice_lines,
            'operating_unit_id': rec.picking_id.user_id.default_operating_unit_id.id if rec.picking_id.user_id else False,
            'journal_id': self.env['account.journal'].search([('code', '=', 'INV')], limit=1).id,
        })

        return {
            'name': _('NSPR Invoice'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': move_create.id,
            'target': 'current',
            'context': {
                'default_move_type': 'out_invoice',
            },
        }




class NsprInvoiceWizardLine(models.TransientModel):
    _name = "nspr.invoice.wizard.line"
    _description = "NSPR Invoice Wizard Line"

    wizard_id = fields.Many2one('nspr.invoice.wizard', string="Wizard")
    product_id = fields.Many2one('product.product',string="Main Product")
    alternative_product_id = fields.Many2one('product.product', string="Alternative Product")
    main_product_unit_price = fields.Float(related='product_id.product_tmpl_id.list_price',string="Main product Price")
    alternative_product_unit_price = fields.Float(related='alternative_product_id.product_tmpl_id.list_price',string="Alternative product Price")
    product_qty = fields.Float(string="Quantity")
    required_alternative_qty = fields.Float(string="Required Alternative Qty")
    is_alternative = fields.Boolean(string="Is Alternative")
    price_diff = fields.Float(string="Price Difference", compute="_compute_price_difference", store=True)

    @api.depends('product_id', 'alternative_product_id')
    def _compute_price_difference(self):
        for rec in self:
            main_price = rec.main_product_unit_price or 0.0
            alt_price = rec.alternative_product_unit_price or 0.0
            rec.price_diff = alt_price - main_price


