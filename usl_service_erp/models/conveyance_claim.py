from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

class ConveyanceClaim(models.Model):
    _name = "conveyance.claim"
    _description = 'Conveyance Claims'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'name'

    name = fields.Char(readonly=True, default=lambda self: _('New'))
    ref = fields.Char(string="Reference")
    service_order_id = fields.Many2one('field.service', string="Service Order")
    onsite_job_id = fields.Many2one('onsite.engr.board')
    from_loc = fields.Many2one('res.branch', string="From Location (CSC)")
    to_loc = fields.Many2one('customer.area.setup', string="To Location (Customer Area)")
    distance = fields.Float(string="Distance in Km")
    claim_amount = fields.Float(string="Claim Amount", digits='Product Price')
    fair_amount = fields.Float(string="Approve Amount", digits='Product Price')
    remarks = fields.Text(string="Remarks")
    state = fields.Selection(selection=[
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('paid', 'Paid'),
        ('cancel', 'Cancelled'),
    ], string='Status', required=True, readonly=True, copy=False, tracking=True,
        default='pending_approval')
    journal_id = fields.Many2one('account.journal', string="Journal")
    bank_id = fields.Many2one('account.account', string="Bank Account")
    account_id = fields.Many2one('account.account', string="Expense Account")
    conveyance_attachment_ids = fields.Many2many('ir.attachment', 'conveyance_attachment_rels', string="Upload Attachment")
    approval_privilege = fields.Boolean(compute='_compute_approval_privilege', string='approve', default=False)
    journal_count = fields.Integer(compute='compute_journal_count')
    claim_by = fields.Many2one('res.users', string="Claim By")
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        index=True,
    )
    branch_id = fields.Many2one(
        'res.branch',
        string='Branch',
        default=lambda self: self.env.user.branch_id,
    )
    operating_unit_id = fields.Many2one(
        'operating.unit',
        string='Operating Unit',
        default=lambda self: getattr(self.env.user, 'default_operating_unit_id', False),
    )
    posted_by = fields.Many2one(
        'res.users',
        string='Posted By',
        copy=False,
    )
    multi_claim_id = fields.Many2one(
        'conveyance.claim.multi',
        string='Multi Claim',
        ondelete='set null',
        index=True,
        copy=False,
    )

    def name_get(self):
        result = []
        for rec in self:
            if rec.multi_claim_id:
                label = rec.multi_claim_id.name
                if rec.service_order_id:
                    so_name = rec.service_order_id.order_no or rec.service_order_id.display_name
                    label = '%s (%s)' % (label, so_name)
            else:
                label = rec.name or _('New')
                if rec.service_order_id:
                    so_name = rec.service_order_id.order_no or rec.service_order_id.display_name
                    label = '%s (%s)' % (label, so_name)
            result.append((rec.id, label))
        return result

    def write(self, vals):
        res = super().write(vals)
        if 'state' in vals and not self.env.context.get('skip_multi_state_update'):
            multi_claims = self.mapped('multi_claim_id')
            if multi_claims:
                multi_claims._update_state_from_children()
        return res

    @api.depends('name')
    def compute_journal_count(self):
        for record in self:
            record.journal_count = record.env['account.move'].search_count([
                ('move_type', '=', 'entry'),
                ('ref', '=', record.name),
            ])

    @api.onchange('journal_id')
    def _onchange_journal_id(self):
        if self.journal_id:
            self.bank_id = self.journal_id.default_account_id
            if self.journal_id.company_id:
                self.company_id = self.journal_id.company_id
        else:
            self.bank_id = False

    @api.onchange('from_loc')
    def _onchange_from_loc_set_branch(self):
        for rec in self:
            if rec.from_loc and not rec.branch_id:
                rec.branch_id = rec.from_loc

    @api.model
    def create(self, vals):
        if vals.get('from_loc') and not vals.get('branch_id'):
            vals['branch_id'] = vals['from_loc']
        res = super(ConveyanceClaim, self).create(vals)
        if vals.get('name', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('conveyance.claim') or _('New')
            res.name = val
        return res

    def _compute_approval_privilege(self):
        for rec in self:
            rec.approval_privilege = False
            if rec.state != 'pending_approval':
                continue
            all_settings = rec.env['conveyance.claim.approval.config'].search(
                [('company_id', '=', rec.env.company.id)]
            )
            if not all_settings:
                continue
            user = rec.env.user
            branch_ids = user.branch_ids.ids

            for cfg in all_settings.filtered(
                lambda x: x.user_branch and x.user_branch.id in branch_ids
            ):
                if cfg.active and user.id in cfg.user_name.ids:
                    rec.approval_privilege = True
                    break

            if not rec.approval_privilege:
                for cfg in all_settings.filtered(lambda x: not x.user_branch):
                    if cfg.active and user.id in cfg.user_name.ids:
                        rec.approval_privilege = True
                        break

        # def _compute_approval_privilege(self):
        #     for rec in self:
        #         rec.approval_privilege = False
        #         all_settings = rec.env['conveyance.claim.approval.config'].search(
        #             [('company_id', '=', rec.env.company.id)])
        #         if all_settings and rec.state == 'pending_approval':
        #             have_branch_id = all_settings.filtered(lambda x: x.user_branch.id in rec.env.user.branch_ids.ids)
        #             have_not_branch_id = all_settings.filtered(lambda x: not x.user_branch)
        #
        #             if have_branch_id and have_branch_id.active:
        #                 if rec.env.user.id in have_branch_id.user_name.ids:
        #                     rec.approval_privilege = True
        #
        #             if have_not_branch_id and have_not_branch_id.active:
        #                 if rec.env.user.id in have_not_branch_id.user_name.ids:
        #                     rec.approval_privilege = True

    def action_approve_claim(self):
        """Field service: pending → approved (no journal)."""
        self.ensure_one()
        if self.state != 'pending_approval':
            raise UserError(_('Only claims pending approval can be approved.'))
        if not self.approval_privilege:
            raise UserError(_('You are not allowed to approve this claim.'))
        self.write({'state': 'approved'})

    def action_cancel_claim(self):
        self.ensure_one()
        if self.state != 'pending_approval':
            raise UserError(_('Only claims pending approval can be cancelled.'))
        if not self.approval_privilege:
            raise UserError(_('You are not allowed to cancel this claim.'))
        self.write({'state': 'cancel'})

    def action_view_journal_entry(self):
        tree_id = self.env.ref("account.view_move_tree")
        form_id = self.env.ref("account.view_move_form")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'res_model': 'account.move',
            'domain': [('move_type', '=', 'entry'),('ref', '=', self.name)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {},
            'target': 'current',
        }


class ConveyanceClaimAccounting(models.Model):
    _name = 'conveyance.claim.accounting'
    _description = 'Accounting Conveyance Claim'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'name'

    name = fields.Char(readonly=True, default=lambda self: _('New'))
    state = fields.Selection(selection=[
        ('draft', 'Draft'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('paid', 'Paid'),
        ('cancel', 'Cancelled'),
    ], string='Status', required=True, readonly=True, copy=False, tracking=True,
        default='draft')
    transaction_date = fields.Date(
        string='Transaction Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        index=True,
    )
    branch_id = fields.Many2one(
        'res.branch',
        string='Branch',
        default=lambda self: self.env.user.branch_id,
    )
    operating_unit_id = fields.Many2one(
        'operating.unit',
        string='Operating Unit',
        default=lambda self: getattr(self.env.user, 'default_operating_unit_id', False),
    )
    posted_by = fields.Many2one(
        'res.users',
        string='Posted By',
        readonly=True,
        copy=False,
    )
    line_ids = fields.One2many('conveyance.claim.accounting.line', 'claim_id', string='Claim Lines')
    fair_amount = fields.Float(
        string='Total Amount',
        compute='_compute_fair_amount',
        store=True,
        digits='Product Price',
    )
    linked_claim_attachment_ids = fields.Many2many(
        'ir.attachment',
        compute='_compute_linked_claim_documents',
        string='Attachments from selected claims',
    )
    linked_claim_remarks = fields.Text(
        compute='_compute_linked_claim_documents',
        string='Remarks from selected claims',
    )
    linked_multi_claim_display = fields.Char(
        compute='_compute_linked_multi_claim_display',
        string='Multi Claims',
    )
    has_linked_attachments = fields.Boolean(compute='_compute_linked_claim_documents')
    approval_privilege = fields.Boolean(compute='_compute_approval_privilege', string='Approve')
    journal_count = fields.Integer(compute='compute_journal_count')

    @api.model
    def create(self, vals):
        res = super().create(vals)
        if vals.get('name', 'New') == 'New':
            res.name = self.env['ir.sequence'].next_by_code('conveyance.claim.accounting') or _('New')
        return res

    @api.depends('name')
    def compute_journal_count(self):
        for record in self:
            record.journal_count = record.env['account.move'].search_count([
                ('move_type', '=', 'entry'),
                ('ref', '=', record.name),
            ])

    @api.depends('line_ids.amount')
    def _compute_fair_amount(self):
        for rec in self:
            rec.fair_amount = sum(rec.line_ids.mapped('amount'))

    @api.depends(
        'line_ids.approved_claim_ids',
        'line_ids.approved_claim_ids.conveyance_attachment_ids',
        'line_ids.approved_claim_ids.remarks',
    )
    def _compute_linked_claim_documents(self):
        for claim in self:
            approved_claims = claim.line_ids.mapped('approved_claim_ids')
            claim.linked_claim_attachment_ids = approved_claims.mapped('conveyance_attachment_ids')
            claim.has_linked_attachments = bool(claim.linked_claim_attachment_ids)
            remark_blocks = []
            seen = set()
            for approved_claim in approved_claims:
                if approved_claim.id in seen:
                    continue
                seen.add(approved_claim.id)
                if approved_claim.remarks:
                    remark_blocks.append('%s\n%s' % (approved_claim.display_name, approved_claim.remarks))
            claim.linked_claim_remarks = '\n\n'.join(remark_blocks) if remark_blocks else False

    @api.depends(
        'line_ids.approved_multi_claim_ids',
        'line_ids.approved_multi_claim_ids.name',
    )
    def _compute_linked_multi_claim_display(self):
        for claim in self:
            names = claim.line_ids.mapped('approved_multi_claim_ids.name')
            claim.linked_multi_claim_display = ', '.join(sorted(set(filter(None, names))))

    def _compute_approval_privilege(self):
        for rec in self:
            rec.approval_privilege = False
            if rec.state == 'pending_approval':
                rec.approval_privilege = rec._has_accounting_approve_permission()

    def _accounting_permission_configs(self):
        self.ensure_one()
        company = self.company_id or self.env.company
        domain = [
            ('company_id', '=', company.id),
            ('active', '=', True),
        ]
        if self.branch_id:
            domain.extend(['|', ('branch_id', '=', False), ('branch_id', '=', self.branch_id.id)])
        else:
            domain.append(('branch_id', '=', False))
        return self.env['conveyance.claim.accounting.permission.config'].search(domain)

    def _has_accounting_approve_permission(self):
        self.ensure_one()
        user = self.env.user
        configs = self._accounting_permission_configs()
        return any(user in config.approve_user_ids for config in configs)

    def _account_move_create_env(self):
        return self.env['account.move'].with_context(default_state=False)

    def _prepare_account_move_vals(self):
        self.ensure_one()
        vals = {'company_id': self.company_id.id if self.company_id else self.env.company.id}
        Move = self.env['account.move']
        if self.branch_id and 'branch_id' in Move._fields:
            vals['branch_id'] = self.branch_id.id
        if self.operating_unit_id and 'operating_unit_id' in Move._fields:
            vals['operating_unit_id'] = self.operating_unit_id.id
        return vals

    def _prepare_move_line_extra_vals(self):
        self.ensure_one()
        vals = {}
        Line = self.env['account.move.line']
        if self.branch_id and 'branch_id' in Line._fields:
            vals['branch_id'] = self.branch_id.id
        if self.operating_unit_id and 'operating_unit_id' in Line._fields:
            vals['operating_unit_id'] = self.operating_unit_id.id
        return vals

    def _partner_id_for_claim_line(self, claim_line):
        if claim_line.claim_person_id and claim_line.claim_person_id.partner_id:
            return claim_line.claim_person_id.partner_id.id
        return False

    def _move_line_name_for_claim_line(self, claim_line):
        name = claim_line.remarks or self.name
        if claim_line.show_mobile_banking_trx and claim_line.mobile_banking_trx_no:
            name = '%s - Trx ID: %s' % (name, claim_line.mobile_banking_trx_no)
        return name

    def _move_line_mobile_banking_vals(self, claim_line):
        Line = self.env['account.move.line']
        if 'mobile_banking_trx_no' not in Line._fields:
            return {}
        return {'mobile_banking_trx_no': claim_line.mobile_banking_trx_no or False}

    def _partner_id_for_credit_line(self):
        self.ensure_one()
        for line in self.line_ids:
            if line.claim_person_id and line.claim_person_id.partner_id:
                return line.claim_person_id.partner_id.id
        return False

    def _linked_approved_claims(self):
        self.ensure_one()
        return self.line_ids.mapped('approved_claim_ids')

    def _claim_branch(self, claim):
        return claim.branch_id or claim.from_loc

    def _is_previous_claim_allowed(self, claim):
        self.ensure_one()
        if claim.state != 'approved':
            return False
        return True

    def _validate_lines_for_payment(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError(_('Add at least one claim line before approving.'))
        payment_journal = False
        selected_claim_ids = []
        for line in self.line_ids:
            if line.amount <= 0:
                raise UserError(_('Each claim line must have a positive amount.'))
            if not line.claim_person_id or not line.account_id:
                raise UserError(_('Each claim line needs a claim person and an expense account.'))
            if not line.journal_id:
                raise UserError(_('Each claim line must have a journal.'))
            if line.show_mobile_banking_trx and not line.mobile_banking_trx_no:
                raise UserError(_('Please enter Trx ID for mobile banking journal "%s".') % line.journal_id.display_name)
            if not line.approved_claim_ids:
                raise UserError(_('Each claim line must select at least one approved claim (CNVM).'))
            if not payment_journal:
                payment_journal = line.journal_id
            elif line.journal_id != payment_journal:
                raise UserError(_('All claim lines must use the same journal (%s).') % payment_journal.display_name)
            for approved_claim in line.approved_claim_ids:
                if approved_claim.state != 'approved':
                    raise UserError(_('Only approved conveyance claims can be paid from accounting.'))
                if approved_claim.claim_by != line.claim_person_id:
                    raise UserError(_('Each approved claim must belong to the same claim person.'))
                if not self._is_previous_claim_allowed(approved_claim):
                    raise UserError(_('You are not allowed to pay claim %s.') % approved_claim.display_name)
                selected_claim_ids.append(approved_claim.id)
        if len(selected_claim_ids) != len(set(selected_claim_ids)):
            raise UserError(_('The same approved claim cannot be selected more than once.'))
        return payment_journal

    def _post_accounting_journal_payment(self):
        self.ensure_one()
        if self.state != 'approved':
            raise UserError(_('Only approved accounting claims can post the journal entry.'))
        if not self.branch_id:
            raise UserError(_('Please set Branch before posting.'))
        if not self.operating_unit_id:
            raise UserError(_('Please set Operating Unit before posting.'))

        payment_journal = self._validate_lines_for_payment()
        bank_account = payment_journal.default_account_id
        if not bank_account:
            raise UserError(
                _('Journal "%s" has no default account set for the bank/credit line.') % payment_journal.display_name
            )
        total = sum(line.amount for line in self.line_ids)
        if total <= 0:
            raise UserError(_('Total amount must be greater than zero.'))

        line_extra = self._prepare_move_line_extra_vals()
        move_lines = []
        for line in self.line_ids:
            move_lines.append((0, 0, {
                'account_id': line.account_id.id,
                'name': self._move_line_name_for_claim_line(line),
                'partner_id': self._partner_id_for_claim_line(line),
                'debit': line.amount,
                'credit': 0.0,
                **line_extra,
                **self._move_line_mobile_banking_vals(line),
            }))
        move_lines.append((0, 0, {
            'account_id': bank_account.id,
            'name': _('Bank'),
            'partner_id': self._partner_id_for_credit_line(),
            'debit': 0.0,
            'credit': total,
            **line_extra,
        }))

        # If a draft move already exists for this batch, reuse it to avoid duplicates.
        journal_entry = self._accounting_journal_moves().filtered(lambda m: m.state == 'draft')[:1]
        if journal_entry:
            journal_entry.write({
                'date': self.transaction_date,
                'journal_id': payment_journal.id,
            })
            journal_entry.action_post()
        else:
            move_vals = {
                'move_type': 'entry',
                'date': self.transaction_date,
                'ref': self.name,
                'journal_id': payment_journal.id,
                'line_ids': move_lines,
                'state': 'draft',
            }
            move_vals.update(self._prepare_account_move_vals())
            journal_entry = self._account_move_create_env().create(move_vals)
            journal_entry.action_post()
        self.write({'state': 'paid', 'posted_by': self.env.user.id})
        self._mark_previous_claims_paid()
        return journal_entry

    def _mark_previous_claims_paid(self):
        self.ensure_one()
        claims = self._linked_approved_claims().filtered(lambda claim: claim.state == 'approved')
        if claims:
            claims.write({
                'state': 'paid',
                'posted_by': self.env.user.id,
            })

    def _accounting_journal_moves(self):
        self.ensure_one()
        return self.env['account.move'].search([
            ('move_type', '=', 'entry'),
            ('ref', '=', self.name),
            ('state', '!=', 'cancel'),
        ])

    def _journal_ready_for_accounting_reset(self):
        self.ensure_one()
        journal_moves = self._accounting_journal_moves()
        if not journal_moves:
            return True
        return all(move.state == 'draft' for move in journal_moves)

    def _action_reset_journal_required_wizard(self):
        self.ensure_one()
        journal_moves = self._accounting_journal_moves()
        move_names = '\n'.join(journal_moves.mapped('display_name')) or self.name
        message = _(
            'The journal entry must be reset to draft manually before you can reset this batch payment.\n\n'
            # 'Steps:\n'
            # '1. Open the journal entry.\n'
            # '2. Click Reset to Draft on the journal.\n'
            # '3. Complete approve/confirm on the journal if required.\n'
            # '4. When the journal is in Draft, come back here and click Reset to Draft again.\n\n'
            'Journal entry:\n%s'
        ) % move_names
        wizard = self.env['conveyance.claim.accounting.reset.wizard'].create({
            'claim_id': self.id,
            'message': message,
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Reset Journal First'),
            'res_model': 'conveyance.claim.accounting.reset.wizard',
            'res_id': wizard.id,
            'view_mode': 'form',
            'target': 'new',
        }

    def _revert_previous_claims_from_paid(self):
        self.ensure_one()
        claims = self._linked_approved_claims().filtered(lambda claim: claim.state == 'paid')
        if claims:
            claims.write({'state': 'approved', 'posted_by': False})

    def action_reset_to_draft(self):
        self.ensure_one()
        if self.state != 'paid':
            raise UserError(_('Only paid accounting conveyance claims can be reset.'))
        if not self._journal_ready_for_accounting_reset():
            return self._action_reset_journal_required_wizard()
        self._revert_previous_claims_from_paid()
        self.write({'state': 'draft', 'posted_by': False})
        return True

    def action_submit_conveyance_accounting(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft accounting claims can be submitted.'))
        self._validate_lines_for_payment()
        self.write({'state': 'approved'})
        return True

    def action_approve_conveyance_accounting(self):
        """Kept for compatibility; approval step is no longer used."""
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft accounting claims can be submitted.'))
        return self.action_submit_conveyance_accounting()

    def action_pay_conveyance_accounting(self):
        self.ensure_one()
        if self.state != 'approved':
            raise UserError(_('Only approved accounting claims can be paid.'))
        self._post_accounting_journal_payment()
        return True

    def action_cancel_claim(self):
        self.ensure_one()
        if self.state not in ('draft', 'approved'):
            raise UserError(_('Only draft or approved accounting claims can be cancelled.'))
        self.write({'state': 'cancel'})

    def action_view_journal_entry(self):
        tree_id = self.env.ref("account.view_move_tree")
        form_id = self.env.ref("account.view_move_form")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Journal Entries',
            'res_model': 'account.move',
            'domain': [('move_type', '=', 'entry'), ('ref', '=', self.name)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {},
            'target': 'current',
        }


class ConveyanceClaimAccountingLine(models.Model):
    _name = 'conveyance.claim.accounting.line'
    _description = 'Accounting Conveyance Claim Line'
    _order = 'id'

    claim_id = fields.Many2one(
        'conveyance.claim.accounting',
        string='Accounting Claim',
        required=True,
        ondelete='cascade',
        index=True,
    )
    claim_person_id = fields.Many2one('res.users', string='Claim Person', required=True)
    approved_multi_claim_ids = fields.Many2many(
        'conveyance.claim.multi',
        'conveyance_accounting_line_multi_rel',
        'accounting_line_id',
        'multi_claim_id',
        string='Approved Claims (CNVM)',
        help='Select approved multi conveyance claims (CNVM); line amount is the sum of their approve amounts.',
        domain="[('id', 'in', allowed_multi_claim_ids)]",
    )
    allowed_multi_claim_ids = fields.Many2many(
        'conveyance.claim.multi',
        compute='_compute_allowed_multi_claim_ids',
        string='Allowed Multi Claims',
    )
    approved_claim_ids = fields.Many2many(
        'conveyance.claim',
        'conveyance_accounting_line_claim_rel',
        'accounting_line_id',
        'claim_id',
        string='Approved claims',
        help='Select one or more approved conveyance claims; line amount is the sum of their approve amounts.',
        domain="[('id', 'in', allowed_claim_ids)]",
    )
    allowed_claim_ids = fields.Many2many(
        'conveyance.claim',
        compute='_compute_allowed_claim_ids',
        string='Allowed Approved Claims',
    )
    journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
        domain="[('type', 'in', ('bank', 'cash', 'mobile_banking'))]",
    )
    show_mobile_banking_trx = fields.Boolean(
        string='Show Mobile Banking Trx',
        compute='_compute_show_mobile_banking_trx',
    )
    mobile_banking_trx_no = fields.Char(string='Trx ID')
    account_id = fields.Many2one(
        'account.account',
        string='Expense Account',
        required=True,
    )
    amount = fields.Float(
        string='Amount',
        digits='Product Price',
        compute='_compute_amount',
        store=True,
        readonly=True,
    )
    remarks = fields.Text(string='Remarks')

    @api.depends('approved_claim_ids', 'approved_claim_ids.fair_amount')
    def _compute_amount(self):
        for line in self:
            line.amount = sum(line.approved_claim_ids.mapped('fair_amount'))

    def _journal_is_mobile_banking(self, journal):
        if not journal:
            return False
        if getattr(journal, 'is_mobile_banking', False):
            return True
        return journal.type == 'mobile_banking'

    @api.depends('journal_id')
    def _compute_show_mobile_banking_trx(self):
        for line in self:
            line.show_mobile_banking_trx = line._journal_is_mobile_banking(line.journal_id)

    @api.onchange('journal_id')
    def _onchange_journal_id_clear_mobile_trx(self):
        for line in self:
            line.show_mobile_banking_trx = line._journal_is_mobile_banking(line.journal_id)
            if not line.show_mobile_banking_trx:
                line.mobile_banking_trx_no = False
        for claim in self.mapped('claim_id'):
            if hasattr(claim, 'show_mobile_banking_trx_column'):
                claim.show_mobile_banking_trx_column = claim._has_mobile_banking_journal_line()

    def write(self, vals):
        if 'journal_id' in vals:
            journal = self.env['account.journal'].browse(vals['journal_id'])
            if not self._journal_is_mobile_banking(journal):
                vals['mobile_banking_trx_no'] = False
        res = super().write(vals)
        if 'approved_multi_claim_ids' in vals:
            self._apply_multi_claim_selection()
        return res

    @api.depends('claim_person_id', 'claim_id.branch_id')
    def _compute_allowed_claim_ids(self):
        Claim = self.env['conveyance.claim']
        for line in self:
            if not line.claim_person_id:
                line.allowed_claim_ids = Claim.browse()
                continue
            line.allowed_claim_ids = Claim.search(line._approved_claim_domain())

    @api.depends('claim_person_id')
    def _compute_allowed_multi_claim_ids(self):
        Multi = self.env['conveyance.claim.multi']
        for line in self:
            if not line.claim_person_id:
                line.allowed_multi_claim_ids = Multi.browse()
                continue
            line.allowed_multi_claim_ids = Multi.search(line._approved_multi_claim_domain())

    def _claim_person_branch_ids(self):
        self.ensure_one()
        person = self.claim_person_id
        branch_ids = set(person.branch_ids.ids)
        if person.branch_id:
            branch_ids.add(person.branch_id.id)
        return list(branch_ids)

    def _approved_multi_claim_domain(self):
        self.ensure_one()
        if not self.claim_person_id:
            return [('id', '=', False)]
        return [
            ('state', '=', 'approved'),
            ('claim_by', '=', self.claim_person_id.id),
        ]

    def _approved_claim_domain(self):
        self.ensure_one()
        if not self.claim_person_id:
            return [('id', '=', False)]
        domain = [
            ('state', '=', 'approved'),
            ('claim_by', '=', self.claim_person_id.id),
        ]
        branch_ids = self._claim_person_branch_ids()
        if branch_ids:
            domain.extend([
                '|',
                ('multi_claim_id', '!=', False),
                '|',
                ('branch_id', 'in', branch_ids),
                '&',
                ('branch_id', '=', False),
                ('from_loc', 'in', branch_ids),
            ])
        return domain

    def _apply_multi_claim_selection(self):
        Claim = self.env['conveyance.claim']
        for line in self:
            claims = Claim.browse()
            for multi in line.approved_multi_claim_ids:
                if multi.state in ('approved', 'paid'):
                    multi._sync_child_claims('approved')
                claims |= multi.claim_ids.filtered(
                    lambda claim: (
                        claim.state == 'approved'
                        and claim.claim_by == line.claim_person_id
                    )
                )
            claim_ids = claims.ids
            if set(line.approved_claim_ids.ids) != set(claim_ids):
                super(ConveyanceClaimAccountingLine, line).write({
                    'approved_claim_ids': [(6, 0, claim_ids)],
                })

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        if any(vals.get('approved_multi_claim_ids') for vals in vals_list):
            records.filtered('approved_multi_claim_ids')._apply_multi_claim_selection()
        return records

    @api.constrains('approved_multi_claim_ids', 'claim_person_id')
    def _check_approved_multi_claims(self):
        for line in self:
            for multi_claim in line.approved_multi_claim_ids:
                if multi_claim.state != 'approved':
                    raise ValidationError(_('Only approved multi claims (CNVM) can be selected.'))
                if line.claim_person_id and multi_claim.claim_by != line.claim_person_id:
                    raise ValidationError(_('Each selected CNVM must belong to the same claim person.'))

    @api.constrains('approved_claim_ids', 'claim_id', 'claim_person_id')
    def _check_approved_claims(self):
        for line in self:
            for approved_claim in line.approved_claim_ids:
                if approved_claim.state != 'approved':
                    raise ValidationError(_('Only approved claims can be linked on a claim line.'))
                if line.claim_person_id and approved_claim.claim_by != line.claim_person_id:
                    raise ValidationError(_('Each approved claim must belong to the same claim person.'))
                if line.claim_id and not line.claim_id._is_previous_claim_allowed(approved_claim):
                    raise ValidationError(_('You are not allowed to select claim %s.') % approved_claim.display_name)

    @api.onchange('approved_multi_claim_ids')
    def _onchange_approved_multi_claim_ids(self):
        self._apply_multi_claim_selection()

    @api.onchange('claim_person_id', 'claim_id')
    def _onchange_claim_person_clear_claims(self):
        for line in self:
            line.approved_multi_claim_ids = line.approved_multi_claim_ids.filtered(
                lambda multi: (
                    multi.state == 'approved'
                    and multi.claim_by == line.claim_person_id
                )
            )
            line._apply_multi_claim_selection()
        if len(self) == 1:
            return {
                'domain': {
                    'approved_claim_ids': self._approved_claim_domain(),
                    'approved_multi_claim_ids': self._approved_multi_claim_domain(),
                }
            }


class ConveyanceClaimAccountingPermissionConfig(models.Model):
    _name = 'conveyance.claim.accounting.permission.config'
    _description = 'Accounting Conveyance Claim Permission Config'
    _rec_name = 'branch_id'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    approve_user_ids = fields.Many2many(
        'res.users',
        'conveyance_accounting_approve_user_rel',
        'config_id',
        'user_id',
        string='Approve Users',
        tracking=True,
    )
    active = fields.Boolean(default=True, string='Active', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        for record in self:
            if record.branch_id:
                allowed_users = record.env['res.users'].search([
                    ('branch_ids', 'in', record.branch_id.id),
                ])
                record.approve_user_ids = record.approve_user_ids & allowed_users
                return {
                    'domain': {
                        'approve_user_ids': [('branch_ids', 'in', record.branch_id.id)],
                    }
                }
            return {
                'domain': {
                    'approve_user_ids': [],
                }
            }


class ConveyanceAccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    mobile_banking_trx_no = fields.Char(string='Trx ID')


class ConveyanceClaimApproval(models.Model):
    _name = 'conveyance.claim.approval.config'
    _description = 'Conveyance Claim Approval Config'
    _rec_name = "user_branch"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    user_branch = fields.Many2one('res.branch', string="Branch", tracking=True)
    user_name = fields.Many2many('res.users', string="Approve Admin", domain="[('branch_ids', 'in', user_branch)]", tracking=True)
    active = fields.Boolean(default=True, string='Active', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)

    @api.onchange('user_branch')
    def _onchange_user_branch(self):
        for record in self:
            if record.user_branch:
                return {
                    'domain': {
                        'user_name': [('branch_ids', 'in', record.user_branch.id)]
                    }
                }
            else:
                return {
                    'domain': {
                        'user_name': []
                    }
                }