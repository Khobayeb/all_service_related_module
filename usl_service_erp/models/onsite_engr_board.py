from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.exceptions import UserError


class PickupDeliveryBoard(models.Model):
    _name = 'onsite.engr.board'
    _description = 'Onsite Support'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char(readonly=True, default=lambda self: _('New'), string="Reference")
    onsite_engineer = fields.Many2one('res.users', string="Onsite Engineer", required=True)
    logistic_user_id = fields.Many2one('res.users', "Assign Delivery Man")
    service_order = fields.Many2one('field.service', "Service Order")

    repair_status1 = fields.Many2one(related='service_order.repair_status1', string='Repair Status', store=True)
    distance = fields.Integer(stirng="Distance")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    customer_id = fields.Many2one(related='service_order.customer_id', string='Name', store=True)
    phone = fields.Char(related='service_order.customer_id.phone', string='Phone', store=True)
    mobile = fields.Char(related='service_order.customer_id.mobile', string='Mobile', store=True)
    email = fields.Char(related='service_order.customer_id.email', string='Email', store=True)
    assigner_user_id = fields.Many2one('res.users', "Assigned By")

    branch_id = fields.Many2one('res.branch', string="Branch",
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    pickup_street = fields.Char(related='service_order.pickup_street', string="Street")
    pickup_area = fields.Many2one('customer.area.setup', string="Area",
                                  related='service_order.pickup_area')
    pickup_district = fields.Many2one('customer.area.setup', string="District",
                                      related='service_order.pickup_district')
    pickup_country = fields.Many2one('res.country', string="Country",
                                     related='service_order.pickup_country')
    max_reach_time = fields.Float(string="Max Time To Reach (In Hours)")
    formatted_max_reach_time = fields.Char(string="Max Time To Reach (Formatted)", compute="_compute_formatted_max_reach_time", store=False)
    remarks = fields.Char(string="Assigner Remarks")
    product_id = fields.Many2one('product.product', "Service Item")
    assign_date = fields.Datetime(string="Assign Date")
    eta = fields.Datetime(string="ETA")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority")
    state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('job_start', 'Job Start'),
         ('delivered', 'Job Complete'),('cancelled', 'Cancelled')], string='Status', default='draft', readonly=True, tracking=True)
    diagnosis_repair_count = fields.Integer(string="Total Number of Diagnosis & Repair",compute="get_diagnosis_repair_count")
    invoice_count = fields.Integer(string='Invoice Count', compute='_compute_invoice_count', tracking=True)
    hide_invoice = fields.Boolean(compute="_hide_button_invoice", string="", )

    reschedule_reason = fields.Text(string="Reschedule Reason")
    cancel_reason = fields.Text(string="Cancel Reason")
    show_invoice_button = fields.Boolean(compute="_compute_show_invoice_button", string="Show Invoice Button")
    is_authorized = fields.Boolean(string="Is Authorized", default=False)
    retail = fields.Many2one('res.partner', string='Dealer/Retail', related='service_order.retail', required=True,
                             domain=['|', ('category_id', '=', 'Dealer'), ('category_id', '=', 'Retailer')], tracking=True)
    customer_id = fields.Many2one('res.partner', string="Customer")
    # branch_name = fields.Many2one('res.branch', string="Branch")
    branch_name = fields.Many2one('res.branch', required=True, tracking=True,
                                  default=lambda self: self._get_user_branch())
    service_type = fields.Many2one('service.type.setup', string="Service Type")
    # departments = fields.Many2one('operating.unit', string='Department', tracking=True, )
    departments = fields.Many2one(related='service_order.departments', string='Department', store=True)
    origin_department = fields.Many2one('operating.unit', string='Department', tracking=True, )
    scheduled_date = fields.Datetime(string="Scheduled Date")
    all_readonly = fields.Boolean(string="All Readonly", compute="_compute_all_readonly")
    collection_count = fields.Integer(string='Invoice Count', compute='_compute_collection_count')
    advance_payment_amount = fields.Float(string='Advance Payment Amount', default=0.0)  # Assuming you have an amount stored
    onsite_attachment_ids = fields.Many2many('ir.attachment', 'onsite_attachment_rels', string="Attachment")
    onsite_eng_remarks = fields.Char(string="Engineer Remarks")
    conveyance_count = fields.Integer(compute='compute_conveyance_count')
    assign_line_id = fields.Many2one('onsite.engr.assign.line')

    # @api.model
    # def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
    #     res = super(PickupDeliveryBoard, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar,
    #                                                        submenu=submenu)
    #     # user = self.env.user
    #     # group_obj = self.env.ref('usl_service_erp.group_onsite_manager')  # Replace with your actual group XML ID
    #     # if not self.env.user.has_group('usl_service_erp.group_onsite_manager'):
    #         # Apply domain dynamically for non-group users
    #     domain = [('onsite_engineer.id', '=', self.env.user.id)]
    #     res['domain'] = domain
    #     return res


    @api.onchange('service_order')
    def _update_onsite_engineer(self):
        """Automatically set the onsite engineer based on the assigned line."""
        if self.service_order:
            # Find the first AssignPickupManLine that is related to the service order
            assign_line = self.env['onsite.engr.assign.line'].search([('so_id', '=', self.service_order.id)], limit=1)
            if assign_line and assign_line.onsite_engr:
                # If a related engineer is found in the assign line, set it
                self.onsite_engineer = assign_line.onsite_engr
            else:
                self.onsite_engineer = False  # Optional: reset if no engineer is found

    def action_register_payment(self):
        move_id = self.env['account.move'].search([('so_number', '=', self.service_order.id)])
        return {
            'name': _('Register Payment'),
            'res_model': 'account.payment.register',
            'view_mode': 'form',
            'context': {
                'active_model': 'account.move',
                'active_ids': move_id.ids,
            },
            'target': 'new',
            'type': 'ir.actions.act_window',
        }

    def action_open_onsite_view(self):
        user = self.env.user
        if user.has_group('usl_service_erp.group_onsite_engineer') and not user.has_group('usl_service_erp.group_onsite_manager'):
            return self.env.ref('usl_service_erp.action_onsite_engr_board_user').read()[0]
        else:
            return self.env.ref('usl_service_erp.action_onsite_engr_board').read()[0]

    def compute_conveyance_count(self):
        c_count = 0
        for record in self:
            c_count = self.env['conveyance.claim'].search_count([('onsite_job_id', '=', self.id)])
        record.conveyance_count = c_count

    def view_conveyance(self):
        tree_id = self.env.ref("usl_service_erp.conveyance_claim_tree")
        form_id = self.env.ref("usl_service_erp.conveyance_claim_form")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Conveyance Claims',
            'res_model': 'conveyance.claim',
            'domain': [('onsite_job_id', '=', self.id)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {},
            'target': 'current',
        }

    def _compute_collection_count(self):
        collection_cnt = self.env['batch.payment'].search_count([('service_order_id', '=', self.id)])
        self.collection_count = collection_cnt

    @api.depends('state')  # or any field that indicates readonly
    def _compute_all_readonly(self):
        for record in self:
            record.all_readonly = record.state in ('done', 'cancel')  # or any relevant condition

    def action_view_collection(self):
        # Call the action_view_collection method on the related service_order record
        return {
            'name': 'Batch Collections',
            'type': 'ir.actions.act_window',
            'res_model': 'batch.payment',
            'view_mode': 'list,form',
            'context': {
                'create': False,
                'delete': False,
                'default_payment_type': 'inbound',
            },
            'target': 'current',
            'domain': [('service_order_id', '=', self.id)],
        }

    def _get_user_branch(self):
        return self.env.user.branch_id.id

    @api.onchange('departments')
    def set_origin_department(self):
        for rec in self:
            if rec.departments:
                rec.origin_department = rec.departments.id

    @api.depends('service_order.repair_status1')
    def _compute_show_invoice_button(self):
        """Show the 'Create Invoice' button only when repair_status_id is 'Onsite Support Complete'."""
        for record in self:
            record.show_invoice_button = False
            if record.service_order.repair_status1.repair_status == 'Onsite Support Complete':
                if record.service_order.warranty_status.is_warranty == False and not record.service_order.is_subscription:
                    record.show_invoice_button = True
                elif record.service_order.warranty_status.is_warranty == True:
                    diagnosis_repairs = self.env['diagnosis.repair'].search(
                        [('order_id', '=', record.service_order.id)]) if record.service_order else []
                    for part in diagnosis_repairs.add_part_line:
                        if part.stock_type != 'warranty':
                            record.show_invoice_button = True




    @api.depends('max_reach_time')
    def _compute_formatted_max_reach_time(self):
        for record in self:
            if record.max_reach_time:
                record.formatted_max_reach_time = f"{record.max_reach_time} hours"
            else:
                record.formatted_max_reach_time = "0 hours"

    @api.model
    def create(self, vals):
        res = super(PickupDeliveryBoard, self).create(vals)
        if vals.get('name', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('onsite.engr.board') or _('New')
            res.name = val
        return res

    def copy(self, default=None):
        default = default or {}
        default['name'] = _('New')
        return super(PickupDeliveryBoard, self).copy(default=default)

    def btn_start_kanban(self):
        if self.eta:
            self.state = 'in_progress'
        else:
            self.eta = fields.Datetime.now()
            self.state = 'in_progress'

    def btn_start(self):
        if self.eta:
            self.state = 'in_progress'
        else:
            self.eta = fields.Datetime.now()
            self.state = 'in_progress'

    def btn_complete(self):
        if not self.is_authorized:
            raise ValidationError("Please verify the customer first!")
        return {
            'type': 'ir.actions.act_window',
            'name': _('Complete Onsite Job'),
            'res_model': 'onsite.job.complete.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_onsite_job_complete_wizard_form').id,
            'target': 'new',
            'context': {
                'default_onsite_job_id': self.id,
                'default_service_order_id': self.service_order.id,
                'default_assign_line_id': self.assign_line_id.id,
            }
        }

    def btn_cancel_kanban(self):
        self.state = 'cancelled'

    def btn_eta_kanban(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit ETA'),
            'res_model': 'eta.action.onsite.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_eta_action_onsite_wizard_form').id,
            'target': 'new',
            'context': {'pickup_delivery_board_id': self.id,
                        'default_eta_exists': True if self.eta else False,}
        }

    def btn_verify(self):
        otp_config = self.env['otp.config'].search([],limit=1)
        if not otp_config:
            raise ValidationError("OTP Configuration is Missing!")
        otp_lifespan = otp_config.otp_lifespan
        otp_trials = otp_config.max_otp_attempt

        return {
            'type': 'ir.actions.act_window',
            'name': _('Customer Verification'),
            'res_model': 'otp.wizard.onsite',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_otp_wizard_onsite_form').id,
            'target': 'new',
            'context': {
                'default_pickup_delivery_board_id': self.id,
                'default_customer_id': self.customer_id.id,
                'default_mobile': self.mobile,
                'default_otp_lifespan': otp_lifespan,
                'default_max_otp_attempt': otp_trials,
                'default_service_order_id': self.service_order.id,
                'default_onsite_eng_remarks': self.onsite_eng_remarks,
            }
        }

    diagnosis_repair_count = fields.Integer(compute='_compute_diagnosis_repair_count')

    def _compute_diagnosis_repair_count(self):
        for record in self:
            record.diagnosis_repair_count = self.env['diagnosis.repair'].search_count(
                [('order_id', '=', record.id)])

    def action_conveyance_claim(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Conveyance Claim'),
            'res_model': 'conveyance.claim.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_conveyance_claim_wizard_form').id,
            'target': 'new',
            'context': {
                        'default_onsite_job_id': self.id,
                        'default_from_loc': self.service_order.branch_name.id,
                        'default_to_loc': self.service_order.pickup_area.id,
                        'default_distance': self.distance,
                        }
        }

    def action_diagnosis_repair(self):
        # Find existing diagnosis repair record linked to the service order
        diagnosis_repair = self.env['diagnosis.repair'].sudo().search([('order_id', '=', self.service_order.id)],
                                                                      limit=1)
        return {
            'type': 'ir.actions.act_window',
            'name': 'Diagnosis and Repair',
            'res_model': 'diagnosis.repair',
            'view_mode': 'kanban,form',
            'target': 'current',
            'context': {
                'default_order_id': self.service_order.id,
            },
            'domain': [('order_id', '=', self.service_order.id)],
            'res_id': diagnosis_repair.id,
        }

    def _compute_invoice_count(self):
        for rec in self:
            # Count invoices related to the service_order ID, not the current record ID
            invoice_count = self.env['account.move'].search_count([('so_number', '=', rec.service_order.id)])
            rec.invoice_count = invoice_count

    @api.depends('invoice_count')
    def _hide_button_invoice(self):
        for rec in self:
            get_invoices = self.env['account.move'].search([('so_number', '=', rec.service_order.id)])
            if get_invoices:
                rec.hide_invoice = True
            else:
                rec.hide_invoice = False

    def action_invoice(self):
        line = []
        for rec in self:
            # Access service_order related fields correctly
            service_type_id = rec.service_order.service_type.id if rec.service_order else False
            diagnosis_repairs = self.env['diagnosis.repair'].search(
                [('order_id', '=', rec.service_order.id)]) if rec.service_order else []
            service_types = self.env['service.type.setup'].search([('so_service_type', '=', service_type_id)])

            service_charge_values = diagnosis_repairs.diagnosis_repair_lines_ids.mapped('service_charge')
            total_service_charge = sum(service_charge_values)

            # Get common service account setup
            get_all_account = self.env['product.sale.accounting'].search(
                [('company_id', '=', self.env.user.company_id.id)],
                limit=1,
            )
            expense_service = None
            income_service = None
            income_service_parts = None
            if get_all_account:
                expense_service = get_all_account.expense_account_service or None
                income_service = get_all_account.income_account_service or None
                if not income_service:
                    raise ValidationError("No account head setup as service income account")
                # Service parts should post to a dedicated income head when configured.
                income_service_parts = get_all_account.income_account_service_parts or income_service
            else:
                raise ValidationError("No accounting setup found for your current company")
            # Add lines for service items
            if rec.service_order.warranty_status.is_warranty == False:
                for pr in service_types.mapped('service_item'):
                    line.append((0, 0, {
                        'product_id': pr.id,
                        'price_unit': pr.list_price,
                        'price_unit': total_service_charge,
                        'quantity': 1,
                    }))

            for i in diagnosis_repairs.add_part_line:
                if i.consume_qty != 0:
                    if rec.service_order.warranty_status.is_warranty == False and (i.st_state is None or i.st_state != 'cancel'):
                        price_unit = 0
                        tax_ids = 0
                        if i.stock_type == 'warranty' and i.st_state == 'approved':
                            price_unit = 0
                            tax_ids = False
                        elif i.stock_type == 'none':
                            price_unit = i.unit_price
                            tax_ids = i.tax

                        # Handle tax_ids properly
                        tax_command = False
                        if tax_ids and hasattr(tax_ids, 'ids'):
                            tax_command = [(6, 0, tax_ids.ids)]
                        else:
                            tax_command = [(6, 0, [])]
                        line.append((0, 0, {
                            'product_id': i.part_id.id,
                            # 'account_id': self.env['account.account'].search([('name', '=ilike', 'Product Sales%')]).id,
                            # 'account_id': income_service.id,
                            'account_id': income_service_parts.id,
                            'price_unit': price_unit,
                            'tax_ids': tax_command,
                            'quantity': i.consume_qty,
                            'discount': 0.0,
                        }))
                    elif rec.service_order.warranty_status.is_warranty == True:

                        line.append((0, 0, {
                            'product_id': i.part_id.id,
                            # 'account_id': self.env['account.account'].search([('name', '=ilike', 'Product Sales%')]).id,
                            # 'account_id': income_service.id,
                            'account_id': income_service_parts.id,
                            # 'price_unit': i.unit_price if i.stock_type == 'none'  else 0,
                            'tax_ids': [(6, 0, i.tax.ids)] if i.tax else [(6, 0, [])],  # Handle tax properly
                            'quantity': i.consume_qty,
                            'discount': 0.0,
                        }))

            #     # diagnosis repairs
            # for i in diagnosis_repairs.mapped('diagnosis_repair_lines_ids'):
            #     if i.part:
            #         line.append((0, 0, {
            #             'product_id': i.part.id,
            #             'account_id': i.part.property_account_expense_id.id,
            #             'price_unit': i.part.list_price,
            #             'quantity': 1,
            #             'discount': 0.0,
            #         }))

        # Fetch payment approval configuration
        state_id = self.env['payment.approval.configuration.line'].sudo().search([
            ('branch_id', '=', self.env.user.branch_id.id),
            ('model_id.model', '=', 'account.move'),
            ('company_id', '=', self.env.company.id),
            ('parent_state', '=', 'locked'),
            ('type', '=', 'out_invoice'),
            ('is_initial', '=', True)
        ])

        # Create the invoice
        move_create = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'service_invoice_flag': True,
            'invoice_date': fields.Date.today(),
            'partner_id': rec.service_order.retail.id if rec.service_order else False,
            'branch_id': rec.service_order.branch_name.id if rec.service_order else False,
            'service_type': service_type_id,
            'state_id': state_id.id if state_id else False,
            'so_number': rec.service_order.id,
            'invoice_line_ids': line,
            'operating_unit_id': rec.service_order.departments.id if rec.service_order else False,
            'journal_id': self.env['account.journal'].search([('code', '=', 'INV')], limit=1).id,
        })
        # Update partner info if needed
        # if move_create:
        #     move_create._onchange_partner_id()
        #     # move_create.btn_submit()
        #     # move_create.action_post()
        #
        #     advance_payment_lines = self.env['account.move.line'].search([
        #         ('account_id', '=', 6),  # Account Receivable
        #         ('name', '=', move_create.name)
        #     ])
        #
        #     payment_id = self.env['account.payment'].search([('service_order_id', '=', rec.service_order.id)])
        #     invoice_line_id = self.env['account.move.line'].search([('account_id', '=', 6),('move_id', '=', payment_id.move_id.id),('partner_id', '=', rec.retail.id)])
        #     # Reconcile the advance payments with the new invoice if any advance payments exist
        #     if advance_payment_lines:
        #         advance_payment_lines += invoice_line_id
        #         # Perform reconciliation
        #         advance_payment_lines.reconcile()

        # rec.invoice_created = True

        # Return action to view the invoice
        return {
            'name': _('Service Invoice'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': move_create.id,
            'target': 'current',
            'context': {
                'default_service_invoice_flag': True,
                'default_move_type': 'out_invoice',
            },
        }

    def action_view_invoice(self):
        if self.all_readonly:
            raise ValidationError('You cannot access it')
        else:
            return {
                'type': 'ir.actions.act_window',
                'name': 'View Invoice',
                'res_model': 'account.move',
                'view_mode': 'list,form',
                'domain': [('so_number', '=', self.service_order.id)],
                # 'domain': [('so_number', '=', self.id)],
                'context': {'service_invoice_flag': True},
            }


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def action_create_payments(self):
        # Call the original payment creation logic
        payments = super(AccountPaymentRegister, self).action_create_payments()

        # Ensure payments is a recordset before iterating
        # if not isinstance(payments, models.BaseModel):
        #     return payments

        if payments:
            # invoice = self.env['account.move'].search([('')])
            invoice = self.line_ids[0].move_id
            board_record = self.env['onsite.engr.board'].search([
                ('service_order', '=', invoice.so_number.id)
            ], limit=1)

            if board_record:
                # Set state to 'delivered' for the board record
                board_record.write({'state': 'delivered'})

        return payments


# class PickupDeliveryEtaLog(models.Model):
#     _name = "onsite.delivery.eta.log"
#     _description = 'Pickup Delivery Eta Log'
#
#     pickup_delivery_id = fields.Many2one('onsite.engr.board')
#     service_order_id = fields.Many2one('field.service')
#     pickup_man_id = fields.Many2one('res.users')
#     time = fields.Datetime()
#     reason = fields.Char()


class ResUsersInherit(models.Model):
    _inherit = 'res.users'

    def domain_pass(self):
        if self.env.user.has_group('usl_service_erp.group_onsite_manager'):
            return [(1,'=',1)]
        if self.env.user.has_group('usl_service_erp.group_onsite_engineer'):
            return [('onsite_engineer', '=', self.env.user.id)]
        else:
            return [(1,'=',1)]





