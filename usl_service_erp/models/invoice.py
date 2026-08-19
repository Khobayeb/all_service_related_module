from odoo import api, fields, models, _
from odoo.api import readonly
from odoo.exceptions import ValidationError


class AccountMoveInherit(models.Model):
    _inherit = 'account.move'
    _rec_name = 'so_number'

    today_usd_rate = fields.Float(string='USD Rate')
    service_invoice_flag = fields.Boolean(default=False)
    so_number = fields.Many2one('field.service', string='So Number')
    service_item = fields.Many2one(related='so_number.product_id', string='Service Item')
    service_type = fields.Many2one(related='so_number.service_type', string='Service Type')
    branch_id = fields.Many2one('res.branch', default=lambda self: self._get_default_branch())
    communication_media = fields.Many2one(related='so_number.communication_media', string='Communication Media')
    department = fields.Many2one(related='so_number.departments', string='Department', )
    # partner_id = fields.Many2one('res.partner', string='Customer', readonly=True,
    #                              default=lambda self: self._get_default_so_user())
    order_date = fields.Datetime(related='so_number.order_date', string='Order Date', readonly=True)
    repair_status = fields.Many2one(related='so_number.repair_status1', string='Repair Status', readonly=True)
    remarks = fields.Html(string='Remarks')
    so_remarks = fields.Html(related='so_number.remark', readonly=False,  string='Remarks')
    ing_id = fields.Many2one('res.users', default=lambda self: self.env.user, string="Engineer Name")
    # state = fields.Selection(selection=[
    #     ('draft', 'Draft'),
    #     ('waiting_for_approval', 'Waiting For Approval'),
    #     ('posted', 'Posted'),
    #     ('cancel','Cancelled')
    # ], string='Status', required=True, readonly=True, copy=False, tracking=True,
    #     default='draft')
    service_state = fields.Selection(related='state')
    iv1_approve = fields.Boolean(compute='_iv1_approve', string='approve', default=False)
    # add discount price based on range and percentage
    discount_with_range = fields.Float(string='Discount')
    discount_with_percentage = fields.Float(string='Discount')
    is_credit_note_created = fields.Boolean(string='Is Credit Note Created')
    is_process_state = fields.Boolean() #compute='_compute_state'
    claim_order_id = fields.Many2one('parts.claim.order', string='Claim Order')

    def _stock_account_prepare_anglo_saxon_out_lines_vals(self):
        """
        Labour-claim invoices should not generate COGS / stock output entries.
        They represent a claim settlement, not a stock sale.

        Parts-claim COGS expense account is applied in ``parts.claim.order``
        (see ``_patch_anglo_saxon_vals_for_parts_claim_expense``); this override
        only delegates because anglo-saxon line vals are built on ``account.move``
        during posting, not inside ``parts_claim_order._create_invoice``.
        """
        lines_vals_list = []
        for move in self:
            if move.claim_order_id and getattr(move.claim_order_id, 'is_labour_claim', False):
                continue
            chunk = super(AccountMoveInherit, move)._stock_account_prepare_anglo_saxon_out_lines_vals()
            claim = move.claim_order_id
            if claim and len(claim) == 1 and claim.is_parts_claim:
                chunk = claim._patch_anglo_saxon_vals_for_parts_claim_expense(move, chunk)
            lines_vals_list += chunk
        return lines_vals_list

    # def _check_balanced(self):
    #     ''' Assert the move is fully balanced debit = credit.
    #     An error is raised if it's not the case.
    #     '''
    #     for rec in self:
    #         if rec.ids:
    #             return super()._check_balanced()
    #         else:
    #             return


    @api.onchange('discount_with_range')
    def _onchange_discount_with_range(self):

        total_price = sum(line.price_unit for line in self.invoice_line_ids)

        discount_price = (self.discount_with_range / total_price if total_price else 0.0) * 100
        self.discount_with_percentage = discount_price

        for line in self.invoice_line_ids:
            if self.discount_with_range > line.price_unit:
                raise ValidationError("Your given discount price overwrite the actual price for this '{}' item.".format(line.product_id.name))

            line.write({
                'discount': discount_price,
            })
            # line.discount = self.price_discount
            # line._onchange_price_subtotal()
            line._onchange_credit()
            line._onchange_debit()
        self._onchange_recompute_dynamic_lines()

                # line._move_autocomplete_invoice_lines_write()
    # @api.depends('state_id')
    # def _compute_state(self):
    #     for rec in self:
    #         if rec.state_id.is_initial:
    #             rec.is_process_state = False
    #         elif rec.state_id.is_processing:
    #             rec.is_process_state = True
    #         elif rec.state_id.is_post:
    #             rec.is_process_state = False
    #         elif rec.state_id.is_cancel:
    #             rec.is_process_state = False
    #         else:
    #             rec.is_process_state = False


    @api.onchange('discount_with_percentage')
    def _onchange_discount_with_percentage(self):

        total_price = sum(line.price_unit for line in self.invoice_line_ids)

        discount_range = (self.discount_with_percentage * total_price) / 100
        self.discount_with_range = discount_range
        for line in self.invoice_line_ids:
            if discount_range > line.price_unit:
                raise ValidationError(
                    "Your given discount price overwrite the actual price for this '{}' item.".format(
                        line.product_id.name))

            line.write({
                'discount': self.discount_with_percentage,

            })
            # line.discount = self.price_discount
            # line._onchange_price_subtotal()
            line._onchange_credit()
            line._onchange_debit()
        self._onchange_recompute_dynamic_lines()




    def _iv1_approve(self):
        for rec in self:
            x = self.env['iv1.approval.config'].search([('user_branch', '=', rec.branch_id.id)])
            if self.env.user.id in x.user_name.ids:
                if rec.so_number.departments.id in self.env.user.operating_unit_ids.ids:
                    rec.iv1_approve = True
                else:
                    rec.iv1_approve = False
            else:
                rec.iv1_approve = False

    @api.onchange('so_number')
    def _get_default_so_user(self):
        for rec in self:
            if rec._context.get('default_partner_id'):
                rec.partner_id=rec._context.get('default_partner_id')
            if rec.so_number:
                rec.partner_id = rec.so_number.customer_id
                if rec.so_number.remark and not rec.remarks:
                    rec.remarks = rec.so_number.remark

    @api.onchange('so_number')
    def _get_default_branch(self):
        for rec in self:
            if rec.nspr_labour_claim_flag == True or rec.claim_flag == True:
                rec.branch_id = self.env.user.branch_id.id
            else:
                if rec.so_number:
                    rec.branch_id = rec.so_number.branch_name
                else:
                    rec.branch_id = self.env.user.branch_id.id

    @api.depends('state')
    def _compute_show_reset_to_draft_button(self):
        for move in self:

            move.show_reset_to_draft_button = True if move.state not in ('draft') else False

    def unlink(self):
        if not self.env.user.has_group('usl_accounting_module.group_no_delete_account_move') and self.id:
            raise ValidationError("You don't have permission to Delete records")
        else:
            return super(AccountMoveInherit, self).unlink()

    def button_draft(self):
        res = super(AccountMoveInherit, self).button_draft()
        self.is_credit_note_created = False
        return res


    def action_submit_for_approval(self):
        for rec in self:
            rec.state = 'waiting_for_approval'

    def action_approved(self):
        for rec in self:
            rec.state = 'approved'

    def action_cancel(self):
        for rec in self:
            if rec.state != 'cancel':
                rec.state = 'cancel'
                rec.button_cancel()

    def action_sens_sms(self):
        pass

    def action_sens_email(self):
        pass

    def action_post(self):
        result = super(AccountMoveInherit, self).action_post()
        for move in self:
            # For service invoices, replace the normal direct income / expense
            # accounts with the dedicated service accounts configured in
            # Company Wise Sales Purchase Accounting Setup so that the journal
            # shows exactly those account names.
            if getattr(move, 'service_invoice_flag', False):
                company_accounts = self.env['product.sale.accounting'].search(
                    [('company_id', '=', move.company_id.id)],
                    limit=1,
                )
                if company_accounts:
                    Account = self.env['account.account']

                    def _browse_from_all(all_account_field):
                        if not all_account_field or not all_account_field.account_account_id:
                            return Account.browse()
                        return Account.browse(all_account_field.account_account_id)

                    # Direct (main) accounts.
                    income_direct = _browse_from_all(company_accounts.income_account)
                    expense_direct = _browse_from_all(company_accounts.expense_account)

                    # Service-specific accounts.
                    income_service = company_accounts.income_account_service or income_direct
                    income_service_parts = company_accounts.income_account_service_parts or income_direct
                    expense_service = company_accounts.expense_account_service or expense_direct

                    for line in move.line_ids:
                        # Income side: any line using the direct income account
                        # is re-pointed to the service income account.
                        # if income_direct and line.account_id == income_direct:
                        #     line.account_id = income_service
                        # Income side:
                        # Ensure service/parts always end up in the dedicated
                        # service income heads for service invoices, even if
                        # the draft lines were created with the wrong income
                        # account.
                        income_accounts = income_direct | income_service | income_service_parts
                        if line.product_id and line.account_id and line.account_id in income_accounts:
                            if line.product_id.type == 'service':
                                line.account_id = income_service
                            elif line.product_id.type in ('product', 'consu'):
                                line.account_id = income_service_parts

                        # Expense / COGS side: any line using the direct
                        # expense account is re-pointed to the service expense
                        # account.
                        if expense_direct and line.account_id == expense_direct:
                            line.account_id = expense_service

            if move.so_number:
                payment_id = self.env['account.payment'].search([('service_order_id', '=', move.so_number.id)])
                collection_id = self.env['account.move.line'].search([
                    ('account_id', '=', 6),
                    ('move_id', '=', payment_id.move_id.id),
                    ('partner_id', '=', move.partner_id.id),
                    ('reconciled', '=', False)
                ])

                invoice_id = self.env['account.move.line'].search([
                    ('account_id', '=', 6),
                    ('name', '=', move.name)
                ])

                if collection_id:
                    invoice_id += collection_id
                    invoice_id.reconcile()
        return result

    @api.model_create_multi
    def create(self, vals_list):
        FieldService = self.env['field.service']
        for vals in vals_list:
            if vals.get('so_number') and not vals.get('remarks'):
                so = FieldService.browse(vals['so_number'])
                if so.remark:
                    vals['remarks'] = so.remark
        return super().create(vals_list)


class AccountMoveLineInherit(models.Model):
    _inherit = 'account.move.line'

    claim_order_line_id = fields.Many2one(
        'parts.claim.order.line',
        string='Claim Order Line',
        copy=False,
    )