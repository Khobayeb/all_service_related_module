from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ConveyanceClaimMulti(models.Model):
    _name = 'conveyance.claim.multi'
    _description = 'Conveyance Claim Multi'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    _order = 'claim_date desc, id desc'

    name = fields.Char(string='Claim Number', readonly=True, default=lambda self: _('New'), copy=False)
    claim_date = fields.Date(
        string='Claim Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )
    claim_by = fields.Many2one(
        'res.users',
        string='By',
        default=lambda self: self.env.user,
        required=True,
        tracking=True,
    )
    remarks = fields.Text(string='Remark')
    fair_amount = fields.Float(
        string='Claim Amount',
        compute='_compute_fair_amount',
        store=True,
        digits='Product Price',
    )
    approved_amount = fields.Float(
        string='Approve Amount',
        compute='_compute_approved_amount',
        store=True,
        digits='Product Price',
    )
    line_ids = fields.One2many(
        'conveyance.claim.multi.line',
        'multi_claim_id',
        string='Claim Lines',
        copy=True,
    )
    active_line_ids = fields.One2many(
        'conveyance.claim.multi.line',
        'multi_claim_id',
        string='Active Claim Lines',
        domain=[('is_excluded', '=', False)],
    )
    excluded_line_ids = fields.One2many(
        'conveyance.claim.multi.line',
        'multi_claim_id',
        string='Excluded Claim Lines',
        domain=[('is_excluded', '=', True)],
    )
    excluded_line_count = fields.Integer(
        string='Excluded Lines',
        compute='_compute_excluded_line_count',
    )
    claim_ids = fields.One2many(
        'conveyance.claim',
        'multi_claim_id',
        string='Linked Claims',
        readonly=True,
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Draft'),
            ('pending_approval', 'Pending Approval'),
            ('approved', 'Approved'),
            ('paid', 'Paid'),
            ('cancel', 'Cancelled'),
        ],
        string='Status',
        required=True,
        readonly=True,
        copy=False,
        tracking=True,
        default='draft',
    )
    approval_privilege = fields.Boolean(
        compute='_compute_approval_privilege',
        string='Approve',
        default=False,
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
    conveyance_attachment_ids = fields.Many2many(
        'ir.attachment',
        'conveyance_multi_attachment_rel',
        string='Attachments',
    )

    @api.model
    def create(self, vals):
        res = super().create(vals)
        if res.name == _('New'):
            res.name = self.env['ir.sequence'].next_by_code('conveyance.claim.multi') or _('New')
        return res

    @api.depends('line_ids.amount', 'line_ids.is_excluded')
    def _compute_fair_amount(self):
        for rec in self:
            rec.fair_amount = sum(
                rec.line_ids.filtered(lambda line: not line.is_excluded).mapped('amount')
            )

    @api.depends('line_ids.approve_amount', 'line_ids.is_excluded')
    def _compute_approved_amount(self):
        for rec in self:
            rec.approved_amount = sum(
                rec.line_ids.filtered(lambda line: not line.is_excluded).mapped('approve_amount')
            )

    @api.depends('line_ids.is_excluded')
    def _compute_excluded_line_count(self):
        for rec in self:
            rec.excluded_line_count = len(rec.line_ids.filtered('is_excluded'))

    def _active_lines(self):
        self.ensure_one()
        return self.line_ids.filtered(lambda line: not line.is_excluded)

    def _default_line_approve_amounts(self):
        for line in self._active_lines():
            if not line.approve_amount:
                line.approve_amount = line.amount

    def _validate_approve_amounts(self):
        self.ensure_one()
        active_lines = self._active_lines()
        if not active_lines:
            raise UserError(_('At least one claim line must remain for approval.'))
        for line in active_lines:
            if line.approve_amount <= 0:
                raise UserError(_('Each active line must have a positive approve amount.'))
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

    def _validate_lines(self):
        self.ensure_one()
        active_lines = self._active_lines()
        if not active_lines:
            raise UserError(_('Add at least one claim line.'))
        for line in active_lines:
            if not line.service_order_id:
                raise UserError(_('Each line must have a service order.'))
            if not line.from_loc:
                raise UserError(_('Each line must have a from location.'))
            if line.amount <= 0:
                raise UserError(_('Each line must have a positive amount.'))

    def _prepare_child_claim_vals(self, line):
        self.ensure_one()
        payable_amount = line.approve_amount if line.approve_amount else line.amount
        return {
            'multi_claim_id': self.id,
            'service_order_id': line.service_order_id.id,
            'onsite_job_id': line.onsite_job_id.id if line.onsite_job_id else False,
            'ref': line.service_order_id.order_no,
            'from_loc': line.from_loc.id,
            'to_loc': line.to_loc.id if line.to_loc else False,
            'distance': line.distance,
            'claim_amount': line.amount,
            'fair_amount': payable_amount,
            'remarks': line.remarks or self.remarks,
            'claim_by': self.claim_by.id,
            'branch_id': line.from_loc.id,
            'company_id': self.company_id.id,
            'operating_unit_id': self.operating_unit_id.id if self.operating_unit_id else False,
            'conveyance_attachment_ids': [(6, 0, self.conveyance_attachment_ids.ids)],
        }

    def _sync_child_claims(self, target_state):
        self.ensure_one()
        child_ctx = {'skip_multi_state_update': True}
        for line in self.line_ids:
            if line.is_excluded:
                if line.conveyance_claim_id:
                    line.conveyance_claim_id.with_context(**child_ctx).write({'state': 'cancel'})
                continue
            vals = self._prepare_child_claim_vals(line)
            vals['state'] = target_state
            if line.conveyance_claim_id:
                line.conveyance_claim_id.with_context(**child_ctx).write(vals)
            else:
                claim = self.env['conveyance.claim'].with_context(**child_ctx).create(vals)
                line.conveyance_claim_id = claim.id

    def _update_state_from_children(self):
        for rec in self:
            claims = rec.claim_ids.filtered(lambda claim: claim.state != 'cancel')
            if not claims:
                continue
            new_state = False
            if all(claim.state == 'paid' for claim in claims):
                new_state = 'paid'
            elif all(claim.state in ('approved', 'paid') for claim in claims) and rec.state != 'paid':
                new_state = 'approved'
            if new_state and rec.state != new_state:
                rec.with_context(skip_child_sync=True).write({'state': new_state})

    def write(self, vals):
        res = super().write(vals)
        if self.env.context.get('skip_child_sync'):
            return res
        if 'state' in vals:
            state_map = {
                'pending_approval': 'pending_approval',
                'approved': 'approved',
                'paid': 'paid',
                'cancel': 'cancel',
            }
            target_state = state_map.get(vals['state'])
            if target_state:
                for rec in self.filtered(lambda claim: claim.state == vals['state']):
                    rec._sync_child_claims(target_state)
        return res

    def action_submit_claim(self):
        self.ensure_one()
        if self.state != 'draft':
            raise UserError(_('Only draft claims can be submitted.'))
        self._validate_lines()
        self._default_line_approve_amounts()
        self._sync_child_claims('pending_approval')
        self.write({'state': 'pending_approval'})
        return True

    def action_approve_claim(self):
        self.ensure_one()
        if self.state != 'pending_approval':
            raise UserError(_('Only claims pending approval can be approved.'))
        if not self.approval_privilege:
            raise UserError(_('You are not allowed to approve this claim.'))
        self._validate_approve_amounts()
        self._sync_child_claims('approved')
        self.write({'state': 'approved'})
        return True

    def action_cancel_claim(self):
        self.ensure_one()
        if self.state not in ('draft', 'pending_approval'):
            raise UserError(_('Only draft or pending claims can be cancelled.'))
        if self.state == 'pending_approval' and not self.approval_privilege:
            raise UserError(_('You are not allowed to cancel this claim.'))
        if self.claim_ids:
            self.claim_ids.write({'state': 'cancel'})
        self.write({'state': 'cancel'})
        return True

    @api.model
    def _find_draft_claim_for_user(self, user):
        if not user:
            return self.browse()
        return self.search([
            ('claim_by', '=', user.id),
            ('state', '=', 'draft'),
        ], order='write_date desc, id desc', limit=1)

    @api.model
    def _many2one_id(self, value):
        if not value:
            return False
        return value.id if hasattr(value, 'id') else value

    @api.model
    def add_line_from_wizard_vals(self, vals):
        claim_by = self.env['res.users'].browse(vals['claim_by'])
        if not claim_by:
            raise UserError(_('Claim person is required.'))

        multi = self._find_draft_claim_for_user(claim_by)
        if not multi:
            operating_unit_id = self._many2one_id(
                vals.get('operating_unit_id') or getattr(claim_by, 'default_operating_unit_id', False)
            )
            multi = self.create({
                'claim_by': claim_by.id,
                'branch_id': self._many2one_id(vals.get('branch_id')) or claim_by.branch_id.id,
                'company_id': self._many2one_id(vals.get('company_id')) or self.env.company.id,
                'operating_unit_id': operating_unit_id,
            })

        service_order = self.env['field.service'].browse(vals['service_order_id'])
        line_vals = {
            'multi_claim_id': multi.id,
            'service_order_id': service_order.id,
            'onsite_job_id': vals.get('onsite_job_id'),
            'from_loc': vals.get('from_loc'),
            'distance': vals.get('distance') or 0.0,
            'amount': vals.get('amount') or 0.0,
            'remarks': vals.get('remarks'),
        }
        if service_order.customer_id:
            line_vals['customer'] = service_order.customer_id.display_name

        visit_date = self.env['conveyance.claim.multi.line']._get_visit_datetime_from_service_order(
            service_order,
        )
        if visit_date:
            line_vals['visit_date'] = visit_date

        self.env['conveyance.claim.multi.line'].create(line_vals)

        attachment_ids = vals.get('attachment_ids') or []
        if attachment_ids:
            merged_ids = list(set(multi.conveyance_attachment_ids.ids + attachment_ids))
            multi.write({'conveyance_attachment_ids': [(6, 0, merged_ids)]})

        return multi


class ConveyanceClaimMultiLine(models.Model):
    _name = 'conveyance.claim.multi.line'
    _description = 'Conveyance Claim Multi Line'
    _order = 'id'

    multi_claim_id = fields.Many2one(
        'conveyance.claim.multi',
        string='Multi Claim',
        required=True,
        ondelete='cascade',
        index=True,
    )
    service_order_id = fields.Many2one(
        'field.service',
        string='Service Order',
        required=True,
    )
    service_order_status = fields.Char(
        string='SO Status',
        related='service_order_id.repair_status1.repair_status',
        readonly=True,
    )
    visit_date = fields.Datetime(string='Visit Date & Time')
    customer = fields.Char(string='Customer')
    from_loc = fields.Many2one(
        'res.branch',
        string='From',
        default=lambda self: self.env.user.branch_id,
    )
    to_loc = fields.Many2one(
        'customer.area.setup',
        string='To Area',
        compute='_compute_to_location_fields',
        store=True,
        readonly=True,
    )
    to_location = fields.Char(
        string='To',
        compute='_compute_to_location_fields',
        store=True,
        readonly=True,
    )
    distance = fields.Float(string='Km')
    transport_name = fields.Char(string='Transport Name', required=True)
    purpose = fields.Char(string='Purpose',required=True)
    special_approval_note = fields.Text(string='Special Approval Note')
    amount = fields.Float(string='Claim Amount', digits='Product Price')
    approve_amount = fields.Float(string='Approve Amount', digits='Product Price')
    remarks = fields.Text(string='Remarks')
    onsite_job_id = fields.Many2one('onsite.engr.board', string='Onsite Job')
    conveyance_claim_id = fields.Many2one(
        'conveyance.claim',
        string='Linked Claim',
        readonly=True,
        copy=False,
    )
    is_excluded = fields.Boolean(string='Excluded', default=False, copy=False)
    excluded_by = fields.Many2one('res.users', string='Excluded By', readonly=True, copy=False)
    excluded_date = fields.Datetime(string='Excluded On', readonly=True, copy=False)

    def action_exclude_line(self):
        for line in self:
            claim = line.multi_claim_id
            if claim.state != 'pending_approval':
                raise UserError(_('Lines can only be excluded while the claim is pending approval.'))
            if line.is_excluded:
                continue
            if len(claim._active_lines()) <= 1:
                raise UserError(_('At least one claim line must remain.'))
            line.write({
                'is_excluded': True,
                'excluded_by': self.env.user.id,
                'excluded_date': fields.Datetime.now(),
                'approve_amount': 0.0,
            })
            if line.conveyance_claim_id:
                line.conveyance_claim_id.with_context(skip_multi_state_update=True).write({
                    'state': 'cancel',
                })
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    def action_restore_line(self):
        for line in self:
            claim = line.multi_claim_id
            if claim.state != 'pending_approval':
                raise UserError(_('Lines can only be restored while the claim is pending approval.'))
            if not line.is_excluded:
                continue
            line.write({
                'is_excluded': False,
                'excluded_by': False,
                'excluded_date': False,
                'approve_amount': line.amount,
            })
            claim._sync_child_claims('pending_approval')
        return {'type': 'ir.actions.client', 'tag': 'reload'}

    @api.model
    def _clean_pickup_street(self, street, district_name='', area_name=''):
        """Keep Onsite Address; drop trailing city/state/zip duplicated in district/area."""
        if not street:
            return ''
        parts = [part.strip() for part in street.split(',') if part.strip()]
        if not parts:
            return street.strip()
        district_name = (district_name or '').strip()
        area_name = (area_name or '').strip()
        district_lower = district_name.lower()

        while len(parts) > 1:
            last = parts[-1].strip()
            last_lower = last.lower()
            if last.isdigit():
                parts.pop()
                continue
            if district_name and last_lower == district_lower:
                parts.pop()
                continue
            if district_name and last_lower.startswith(district_lower + ' '):
                parts.pop()
                continue
            if area_name and last_lower == area_name.lower() and len(parts) > 2:
                parts.pop()
                continue
            break
        return ', '.join(parts)

    @api.model
    def _format_to_location_from_so(self, service_order):
        if not service_order:
            return False, False
        district_name = service_order.pickup_district.area_name if service_order.pickup_district else ''
        area_name = service_order.pickup_area.area_name if service_order.pickup_area else ''
        address = self._clean_pickup_street(
            service_order.pickup_street or '',
            district_name,
            area_name,
        )
        parts = []
        if address:
            parts.append(address)
        if district_name:
            parts.append(district_name)
        if area_name:
            parts.append(area_name)
        return ', '.join(parts) if parts else False, service_order.pickup_area

    @api.depends(
        'service_order_id',
        'service_order_id.pickup_street',
        'service_order_id.pickup_district',
        'service_order_id.pickup_area',
    )
    def _compute_to_location_fields(self):
        for line in self:
            to_location, to_area = line._format_to_location_from_so(line.service_order_id)
            line.to_location = to_location
            line.to_loc = to_area

    @api.model
    def _get_visit_datetime_from_service_order(self, service_order):
        if not service_order:
            return False
        otp_log = self.env['otp.log.onsite'].search(
            [('service_order_id', '=', service_order.id)],
            order='time desc, id desc',
            limit=1,
        )
        if not otp_log:
            return False
        return otp_log.time or otp_log.create_date

    @api.onchange('service_order_id')
    def _onchange_service_order_id(self):
        for line in self:
            so = line.service_order_id
            if not so:
                continue
            line.from_loc = (
                line.multi_claim_id.branch_id
                or line.env.user.branch_id
            )
            to_location, to_area = line._format_to_location_from_so(so)
            line.to_location = to_location
            line.to_loc = to_area
            onsite = line.env['onsite.engr.board'].search(
                [('service_order', '=', so.id)],
                limit=1,
            )
            if onsite:
                line.onsite_job_id = onsite.id
                line.distance = onsite.distance
            if so.customer_id:
                line.customer = so.customer_id.display_name
            else:
                line.customer = False
            line.visit_date = line._get_visit_datetime_from_service_order(so)
