# -*- coding: utf-8 -*-
from collections import defaultdict
from lxml import etree

from odoo import models, fields, api, _
from odoo.api import ValuesType, Self
from odoo.exceptions import UserError, ValidationError
from odoo.tools import float_compare, frozendict



class AccountPaymentWizard(models.TransientModel):
    _name = 'advance.payment.wizard'
    _description = 'Advance Payment wizard'


    amount = fields.Monetary(currency_field='currency_id')
    ref = fields.Char(string="Reference", readonly=False)
    payment_type = fields.Selection([
        ('outbound', 'Send'),
        ('inbound', 'Receive'),
    ], string='Payment Type', default='inbound', required=True,
    compute='_compute_payment_type', store=True)
    payment_date = fields.Date(string="Payment Date", required=True,
        default=fields.Date.context_today)
    effective_date = fields.Date(string="Effective Date",
                               default=fields.Date.context_today)
    # bank_id = fields.Many2one('bank_info.all_bank', string="Bank")
    bank_id = fields.Many2one('res.bank', string="Bank")
    trx = fields.Char(string="Trx")
    show_trx = fields.Boolean(string='Show Transaction', compute='_compute_field_visibility')
    partner_type = fields.Selection([
        ('customer', 'Customer'),
        ('supplier', 'Vendor'),
    ], default='customer', required=True)
    payment_reference = fields.Char(string="Payment Reference",
                                    help="Reference of the document used to issue this payment. Eg. check number, file name, etc.")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    currency_id = fields.Many2one('res.currency', string="Company Currency", readonly=False,
                                          related='company_id.currency_id', store=True)
    partner_id = fields.Many2one(
       'res.partner',
        string="Customer",
        ondelete='restrict',
        domain="['|', ('parent_id','=', False), ('is_company','=', True)]",
        check_company=True
    )

    journal_id = fields.Many2one('account.journal', readonly=False, compute='_compute_journal_id', store=True,
                                 domain="[('company_id', '=', company_id), ('type', 'in', ('bank', 'cash'))]")

    payment_method_line_id = fields.Many2one('account.payment.method.line', string='Payment Method',
                                             readonly=False, store=True, copy=False,
                                             compute='_compute_payment_method_line_id',
                                             domain="[('id', 'in', available_payment_method_line_ids)]",
                                             help="Manual: Pay or Get paid by any method outside of Odoo.\n"
                                                  "Payment Acquirers: Each payment acquirer has its own Payment Method. Request a transaction on/to a card thanks to a payment token saved by the partner when buying or subscribing online.\n"
                                                  "Check: Pay bills by check and print it from Odoo.\n"
                                                  "Batch Deposit: Collect several customer checks at once generating and submitting a batch deposit to your bank. Module account_batch_payment is necessary.\n"
                                                  "SEPA Credit Transfer: Pay in the SEPA zone by submitting a SEPA Credit Transfer file to your bank. Module account_sepa is necessary.\n"
                                                  "SEPA Direct Debit: Get paid in the SEPA zone thanks to a mandate your partner will have granted to you. Module account_sepa is necessary.\n")
    available_payment_method_line_ids = fields.Many2many('account.payment.method.line',
                                                         compute='_compute_payment_method_line_fields')
    hide_payment_method_line = fields.Boolean(
        compute='_compute_payment_method_line_fields',
        help="Technical field used to hide the payment method if the selected journal has only one available which is 'manual'")

    outstanding_account_id = fields.Many2one(
        comodel_name='account.account',
        string="Outstanding Account",
        check_company=True)

    available_partner_bank_ids = fields.Many2many(
        comodel_name='res.partner.bank',
        compute='_compute_available_partner_bank_ids',
    )
    partner_bank_id = fields.Many2one('res.partner.bank', string="Recipient Bank Account",
                                      readonly=False, store=True,
                                      compute='_compute_partner_bank_id',
                                      domain="[('id', 'in', available_partner_bank_ids)]",
                                      check_company=True)
    service_order_ids = fields.Many2many('field.service', string='So Reference')
    service_order_id = fields.Many2one(
        'field.service',
        string='So Reference',
        domain="[('id', 'in', service_order_ids)]"
    )
    bulk_so_id = fields.Many2one('bulk.field.service', string='Bulk So Reference')
    branch_id = fields.Many2one('res.branch', string='Branch')
    is_bulk_so = fields.Boolean('Is Bulk So', default=False)

    collection_for_delivery = fields.Boolean(string='Collection',default=False)
    show_extra = fields.Boolean(default=False)

    @api.onchange('payment_method_line_id')
    def _onchange_payment_method(self):
        if self.payment_method_line_id and self.payment_method_line_id.payment_method_id.code in ['check_in', 'pdc']:
            self.show_extra = True
        else:
            self.show_extra = False

    @api.onchange('journal_id')
    def _onchange_journal_id_show_trx(self):
        if self.journal_id:
            self.show_trx = bool(getattr(self.journal_id, 'is_mobile_banking', False))
            if not self.show_trx:
                self.trx = False
            # Clear PDC/Check if journal is Bank and such method is selected
            if self.payment_method_line_id:
                sel_code = (getattr(self.payment_method_line_id.payment_method_id, 'code', False) or getattr(self.payment_method_line_id, 'code', False) or '').strip().lower()
                if sel_code in ['pdc', 'check_in'] and getattr(self.journal_id, 'type', '') == 'bank':
                    self.payment_method_line_id = False
        else:
            self.show_trx = False
            self.trx = False

    @api.depends('journal_id.is_mobile_banking')
    def _compute_field_visibility(self):
        for rec in self:
            rec.show_trx = bool(rec.journal_id and getattr(rec.journal_id, 'is_mobile_banking', False))

    @api.depends('partner_type')
    def _compute_payment_type(self):
        if self.partner_type == 'customer':
            self.payment_type = 'inbound'
        elif self.partner_type == 'supplier':
            self.payment_type = 'outbound'

    def create(self,val_list):
        print("create")
        return super(AccountPaymentWizard,self).create(val_list)

    def write(self,val_list):
        print("write")
        return super(AccountPaymentWizard,self).write(val_list)

    # @api.depends('payment_type', 'journal_id')
    # def _compute_payment_method_line_fields(self):
    #     for pay in self:
    #         available_lines = pay.journal_id._get_available_payment_method_lines(pay.payment_type) or self.env[
    #             'account.payment.method.line']
    #         to_exclude = [c.lower() for c in pay._get_payment_method_codes_to_exclude() or []]
    #
    #         if to_exclude:
    #             def keep_line(x):
    #                 code = False
    #                 if x.payment_method_id and getattr(x.payment_method_id, 'code', False):
    #                     code = x.payment_method_id.code
    #                 elif getattr(x, 'code', False):
    #                     code = x.code
    #                 code = (code or '')
    #                 return str(code).strip().lower() not in to_exclude
    #
    #             available_lines = available_lines.filtered(keep_line)
    #
    #         pay.available_payment_method_line_ids = available_lines
    #
    #         if pay.payment_method_line_id and pay.payment_method_line_id.id not in available_lines.ids:
    #             pay.hide_payment_method_line = False
    #         else:
    #             if len(available_lines) == 1:
    #                 first = available_lines[0]
    #                 first_code = (first.payment_method_id and getattr(first.payment_method_id, 'code',
    #                                                                   False)) or getattr(first, 'code', False) or ''
    #                 pay.hide_payment_method_line = (str(first_code).strip().lower() == 'manual')
    #             else:
    #                 pay.hide_payment_method_line = False

    @api.depends('payment_type', 'journal_id', 'bank_id')
    def _compute_payment_method_line_fields(self):
        for pay in self:
            pay.available_payment_method_line_ids = pay.journal_id._get_available_payment_method_lines(pay.payment_type)
            to_exclude = [c.strip().lower() for c in (pay._get_payment_method_codes_to_exclude() or [])]
            if to_exclude:
                pay.available_payment_method_line_ids = pay.available_payment_method_line_ids.filtered(
                    lambda x: ((getattr(x.payment_method_id, 'code', False) or getattr(x, 'code', False) or '').strip().lower()) not in to_exclude)
            if pay.payment_method_line_id.id not in pay.available_payment_method_line_ids.ids:
                # In some cases, we could be linked to a payment method line that has been unlinked from the journal.
                # In such cases, we want to show it on the payment.
                pay.hide_payment_method_line = False
            else:
                pay.hide_payment_method_line = len(
                    pay.available_payment_method_line_ids) == 1 and pay.available_payment_method_line_ids.code == 'manual'

    @api.depends('payment_type', 'journal_id', 'bank_id')
    def _compute_payment_method_line_id(self):

        for pay in self:
            available_payment_method_lines = pay.journal_id._get_available_payment_method_lines(pay.payment_type)

            # Apply same exclusions here
            to_exclude = [c.strip().lower() for c in (pay._get_payment_method_codes_to_exclude() or [])]
            if to_exclude:
                def _code(line):
                    return (getattr(line.payment_method_id, 'code', False) or getattr(line, 'code', False) or '').strip().lower()
                available_payment_method_lines = available_payment_method_lines.filtered(lambda x: _code(x) not in to_exclude)

            # Select the first available one by default.
            if pay.payment_method_line_id in available_payment_method_lines:
                pay.payment_method_line_id = pay.payment_method_line_id
            elif available_payment_method_lines:
                pay.payment_method_line_id = available_payment_method_lines[0]._origin
            else:
                pay.payment_method_line_id = False

    def _get_payment_method_codes_to_exclude(self):
        # Hide PDC and Check when a bank is selected or the journal is of type 'bank'
        if self.bank_id or (self.journal_id and getattr(self.journal_id, 'type', '') == 'bank'):
            return ['pdc', 'check_in']
        return []

    @api.onchange('bank_id')
    def _onchange_bank_id_clear_pdc(self):
        # If PDC was selected and a bank is set, clear the selection so it disappears from the dropdown
        if self.bank_id and self.payment_method_line_id:
            sel_code = (getattr(self.payment_method_line_id.payment_method_id, 'code', False) or getattr(self.payment_method_line_id, 'code', False) or '').strip().lower()
            if sel_code in ['pdc', 'check_in']:
                self.payment_method_line_id = False


    @api.depends('partner_id', 'company_id', 'payment_type')
    def _compute_available_partner_bank_ids(self):
        for pay in self:
            if pay.payment_type == 'inbound':
                pay.available_partner_bank_ids = pay.journal_id.bank_account_id
            else:
                pay.available_partner_bank_ids = pay.partner_id.bank_ids \
                    .filtered(lambda x: x.company_id.id in (False, pay.company_id.id))._origin

    @api.depends('available_partner_bank_ids', 'journal_id')
    def _compute_partner_bank_id(self):
        ''' The default partner_bank_id will be the first available on the partner. '''
        for pay in self:
            pay.partner_bank_id = pay.available_partner_bank_ids[:1]._origin

    @api.depends('company_id')
    def _compute_journal_id(self):
        for wizard in self:
            wizard.journal_id = self.env['account.journal'].search([
                ('type', 'in', ('bank', 'cash')),
                ('company_id', '=', wizard.company_id.id),
            ], limit=1)

    def prepare_account_payment(self, vals):
        payment = False
        if self.service_order_id:
            payment = True
        if self.amount < 0.0 or self.amount == 0.0:
            raise ValidationError('Invalid Amount Value!')

        val_list = {
            'partner_type': 'customer' if vals.partner_type == 'customer' else 'supplier',
            'payment_type': 'inbound' if vals.payment_type == 'inbound' else 'outbound',
            'collection_reference_customer': 'advance_collection' if vals.partner_type == 'customer' else False,
            'collection_reference_vendor': 'advance_collection' if vals.partner_type != 'customer' else False,
            'partner_id': self.partner_id.id,
            'amount': self.amount,
            'currency_id': self.currency_id.id,
            'date': self.payment_date,
            'journal_id': self.journal_id.id,
            'branch_id': self.branch_id.id,
            'batch_payment_id': vals.id,
            'partner_bank_id': self.partner_bank_id.id if self.partner_bank_id else False,
            'payment_method_line_id': self.payment_method_line_id.id,
            'service_order_id': self.service_order_id.id,
            'is_from_service_advance_payment': payment,
            'effective_date': self.effective_date,
            'bank_id': self.bank_id.id,
            'cheque_reference': (self.ref if (self.payment_method_line_id and self.payment_method_line_id.payment_method_id.code in ['pdc']) else False)
        }
        if self.trx:
            val_list['payment_reference'] = self.trx
            val_list['trx'] = self.trx
            val_list['mobile_banking_trx_no'] = self.trx
        return val_list

    def action_create_payment(self):
        # create batch collection
        batch_collection_id = self.env['batch.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'operating_unit_id': self.service_order_id.departments.id,
            'partner_id': self.partner_id.id,
            'collected_by': self.env.user.id,
            'payment_date': self.payment_date,
            'branch_id': self.branch_id.id,
            'service_order_id': self.service_order_id.id or False,
            'bulk_service_order_id': self.bulk_so_id.id or False,
            'is_from_field_service': True
        })

        # if batch_collection_id:
        #     for data in batch_collection_id:
        #         # Payment তৈরি
        #         payment_id = self.env['account.payment'].create(self.prepare_account_payment(data))
        #
        #         # Assign cheque reference only for Check/PDC payments
        #         if self.ref and self.payment_method_line_id and self.payment_method_line_id.payment_method_id.code in ['pdc']:
        #             payment_id.cheque_reference = self.ref
        #
        #         # Batch collection line update
        #         data.update({'batch_payment_line': [(4, payment_id.id)]})
        #
        #         # Submit & Approve
        #         data.btn_submit_for_approval()
        #         data.btn_approve()
        #
        #     # Service Order update
        #     payment_ids = self.env['account.payment'].search([('service_order_id', '=', self.service_order_id.id)])
        #     collection_ref_data = ""
        #     for payment_id in payment_ids:
        #         collection_ref_data += f"{payment_id.name}: {payment_id.amount}৳\n"
        #
        #     self.service_order_id.write({
        #         'is_advance_payment_created': True,
        #         'collection_ref': collection_ref_data.strip()
        #     })

    # def action_create_payment(self):
    #
    #     # create batch collection
    #     batch_collection_id = self.env['batch.payment'].create({
    #         'payment_type': 'inbound',
    #         'partner_type': 'customer',
    #         'operating_unit_id': self.service_order_id.departments.id,
    #         'partner_id': self.partner_id.id,
    #         'collected_by': self.env.user.id,
    #         'payment_date': self.payment_date,
    #         'branch_id': self.branch_id.id,
    #         'service_order_id': self.service_order_id.id or False,
    #         'bulk_service_order_id': self.bulk_so_id.id or False,
    #         'is_from_field_service': True
    #
    #     })

        # prepare account.payment
        if batch_collection_id:
            for data in batch_collection_id:
                x = self.prepare_account_payment(data)
                payment_id = self.env['account.payment'].create(self.prepare_account_payment(data))
                if payment_id:
                    data.update({'batch_payment_line': [(4, payment_id.id)]})
                    data.btn_submit_for_approval()
                    data.btn_approve()

            if self.service_order_id:
                payment_ids = self.env['account.payment'].search([('service_order_id', '=', self.service_order_id.id)])

                collection_ref_data = ""
                for payment_id in payment_ids:
                    collection_ref_data += f"{payment_id.name}: {payment_id.amount}৳\n"

                self.service_order_id.write({
                    'is_advance_payment_created': True,
                    'collection_ref': collection_ref_data.strip()
                })

    def action_create_payment_for_collection(self):
        # create batch collection
        batch_collection_id = self.env['batch.payment'].create({
            'payment_type': 'inbound',
            'partner_type': 'customer',
            'partner_id': self.partner_id.id,
            'collected_by': self.env.user.id,
            'payment_date': self.payment_date,
            'branch_id': self.branch_id.id,
            'service_order_id': self.service_order_id.id or False,
            'bulk_service_order_id': self.bulk_so_id.id or False,
            'is_from_field_service': True

        })

        # prepare account.payment
        if batch_collection_id:
            for data in batch_collection_id:
                x = self.prepare_account_payment(data)
                payment_id = self.env['account.payment'].create(self.prepare_account_payment(data))
                invoice = self.env['account.move'].search([('so_number','=',self.service_order_id.id)])
                if payment_id:
                    data.update({'batch_payment_line': [(4, payment_id.id)]})
                    data.btn_submit_for_approval()
                    data.btn_approve()
                payment_lines = payment_id.move_id.line_ids
                payment_lines = payment_lines.search([('move_id','=',payment_id.move_id.id),('account_id.name','=','Account Receivable'),('move_id.state','=','posted'),('reconciled','=',False),('partner_id','=',self.partner_id.id)])
                invoice_lines = invoice.line_ids.search([('move_id.so_number','=',self.service_order_id.id),('account_id.name','=','Account Receivable'),('move_id.state','=','posted'),('reconciled','=',False),('partner_id','=',self.partner_id.id)])

                (payment_lines + invoice_lines).reconcile()
                payment_id.is_reconciled = True




            # payment_ids = self.env['account.payment'].search([('service_order_id', '=', self.service_order_id.id)])
            #
            # collection_ref_data = ""
            # for payment_id in payment_ids:
            #     collection_ref_data += f"{payment_id.name}: {payment_id.amount}৳\n"
            #
            # self.service_order_id.write({
            #     'is_advance_payment_created': True,
            #     'collection_ref': collection_ref_data.strip()
            # })

        log_id = self.env['service.transaction.log'].search([('service_order_id', '=', self.service_order_id.id)])
        if log_id:
            log_id.write({
                'customer_advance_pay_amount': self.amount
            })


# class AccountPaymentRegister(models.TransientModel):
#     _inherit = 'account.payment.register'
#
#     @api.depends('journal_id', 'payment_type')
#     def _compute_payment_method_line_fields(self):
#         super()._compute_payment_method_line_fields()  # প্রথমে Odoo এর ডিফল্ট কম্পিউট চলবে
#
#         for wizard in self:
#             available_lines = wizard.available_payment_method_line_ids
#             if not available_lines:
#                 continue
#
#             # যদি journal টাইপ Bank হয় → তাহলে 'pdc' কোডের মেথড বাদ দাও
#             if wizard.journal_id and wizard.journal_id.type == 'bank':
#                 filtered_lines = available_lines.filtered(
#                     lambda x: (x.payment_method_id and x.payment_method_id.code != 'pdc')
#                 )
#                 wizard.available_payment_method_line_ids = filtered_lines
#
#                 # যদি আগের সিলেক্ট করা method এখন বাদ পড়ে যায়, তাহলে False করে দাও
#                 if wizard.payment_method_line_id not in filtered_lines:
#                     wizard.payment_method_line_id = False

# models/payment_register_inherit.py
from odoo import models, api

class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    @api.depends('journal_id', 'payment_type')
    def _compute_payment_method_line_fields(self):
        try:
            super(AccountPaymentRegister, self)._compute_payment_method_line_fields()
        except Exception:
            pass

        for wizard in self:

            if not wizard.journal_id:
                wizard.available_payment_method_line_ids = wizard.available_payment_method_line_ids or self.env['account.payment.method.line']
                continue

            try:
                all_lines = wizard.journal_id._get_available_payment_method_lines(wizard.payment_type) or self.env['account.payment.method.line']
            except Exception:
                all_lines = self.env['account.payment.method.line']


            if wizard.journal_id.type == 'bank':
                filtered = all_lines.filtered(
                    lambda x: not (x.payment_method_id and (str(x.payment_method_id.code).strip().lower() == 'pdc'))
                )
                wizard.available_payment_method_line_ids = filtered
                # If current selection is no longer allowed (e.g., PDC), fallback to a valid one.
                if wizard.payment_method_line_id not in filtered:
                    # wizard.payment_method_line_id = False
                    wizard.payment_method_line_id = filtered[:1]._origin if filtered else False

            else:
                # filtered = all_lines.filtered(lambda x: x.payment_method_id and (
                #             str(x.payment_method_id.code).strip().lower() == str(
                #         wizard.journal_id.code).strip().lower()))
                # if filtered:
                #     wizard.available_payment_method_line_ids = filtered
                #     wizard.payment_method_line_id = filtered[0]
                # else:
                #     wizard.available_payment_method_line_ids = all_lines
                #     wizard.payment_method_line_id = False
                # For non-bank journals (e.g. cash), don't compare journal code with payment method code.
                # Keep all available lines and ensure the selected payment method is valid.
                wizard.available_payment_method_line_ids = all_lines
                if wizard.payment_method_line_id not in all_lines:
                    wizard.payment_method_line_id = all_lines[:1]._origin if all_lines else False

    # Add onchange to ensure UI updates immediately when journal is changed in the wizard
    @api.onchange('journal_id', 'payment_type')
    def _onchange_journal_payment_type(self):
        # trigger recompute behaviour explicitly
        # we call the compute function to refresh available options in UI immediately
        try:
            self._compute_payment_method_line_fields()
        except Exception:
            pass
