# -*- coding: utf-8 -*-

from odoo import api, fields, models, _, exceptions
from datetime import date, timedelta
from datetime import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tests import Form
from odoo.tools import float_is_zero
from bs4 import BeautifulSoup
import base64
import os
import requests, re
from odoo.http import request, _logger
from odoo.tools.zeep import Client
from dateutil.relativedelta import relativedelta
# from service_erp_custom_addons.usl_service_erp.controller.common import default


class FieldService(models.Model):
    _name = "field.service"
    _description = "Field Service"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'order_no'
    _order = 'id DESC'
    # _order = 'p_delivery_date ASC, id DESC'

    order_no = fields.Char(string='Order No', required=True, copy=False, readonly=True,
                           default=lambda self: _('New'), tracking=True)
    order_date = fields.Datetime(string="Order Date", default=fields.Datetime.now,  tracking=True)
    retail = fields.Many2one(
        'res.partner',
        string='Corporate/Dealer Name', required=True,
        # domain="[('category_id', 'in', customer_group)]",
        tracking=True,
        help="Corporate/Dealer Name"
    )
    communication_media = fields.Many2one('communication.media', string='Communication Media',
                                          tracking=True)

    pickup_street = fields.Char(string="Address")
    pickup_area = fields.Many2one('customer.area.setup',string="Area")
    pickup_district = fields.Many2one('customer.area.setup',string="District",domain=[('parent_area', '=', False)])
    # pickup_country = fields.Many2one('res.country',string="Country")
    pickup_country = fields.Many2one('res.country', string="Country", compute="_compute_country", store=True)
    pickup_country_bd = fields.Char(string="Country", default="Bangladesh")
    is_self_assign_show = fields.Boolean( default=False, compute='_compute_is_self_assign_show')
    old_order_no = fields.Char(string="Old SO Ref")

    @api.depends('company_id','service_type')
    def _compute_country(self):
        for rec in self:
            rec.pickup_country = rec.company_id.country_id.id if rec.company_id else False

    @api.depends('repair_status1')
    def _compute_is_self_assign_show(self):
        for rec in self:
            if self.repair_status1.repair_status == 'Ready For QC':
                rec.is_self_assign_show = True
            else:
                rec.is_self_assign_show = False


    def action_item_consumption_custom(self):
        print("Hello")
        return {
            'name': _('Item Consumption'),
            'type': 'ir.actions.act_window',
            'res_model': 'so.item.consumption',
            'view_mode': 'list,form',
            'context': {
                'create': False,
                'delete': False,
            },
            'target': 'current',
            'domain': [('so_id', '=', self.id)],
        }



    @api.model
    def _get_default_country(self):
        # Retrieve the current user's company and its country
        company = self.env.user.company_id
        return company.country_id.id if company else False

    service_type = fields.Many2one('service.type', string='Service Type', tracking=True)
    imei_no = fields.Char(string='IMEI/Serial No', readonly=False, required=True,
                          state={'draft': [('readonly', False)]})
    product_id = fields.Many2one('product.product', string="Product", tracking=True, domain="[('id', 'in', default_product_ids)]")
    default_product_ids = fields.Many2many('product.product',string='Default Product', compute='_compute_allowed_products')
    converted_from_onsite_service = fields.Boolean(default=False)
    partner_title = fields.Selection([
        ('mr', 'Mr.'),
        ('ms', 'Ms.'),
        ('mrs', 'Mrs.'),
        ('dr', 'Dr.'),
        ('prof', 'Prof.')
    ], string="Title")
    invoice = fields.Char(string='Invoice No', readonly=True, state={'draft': [('readonly', False)]}, tracking=True)
    in_attachment = fields.Binary(string='Invoice Attachment')
    p_date = fields.Date(string='POP Date', tracking=True)
    customer_id = fields.Many2one('res.partner', string='End Customer/Product Owner', required=True,
                                  state={'draft': [('readonly', False)]}, tracking=True)
    warranty_status = fields.Many2one('warranty.status', string='Warranty Status',  tracking=True) #required=True,
    warranty_expiry_date_l = fields.Date(string='Warranty Expiry Date(L)',
                                         state={'draft': [('readonly', False)]}, readonly=True)
    warranty_expiry_date_p = fields.Date(string='Warranty Expiry Date(P)', readonly=True,
                                         state={'draft': [('readonly', False)]})
    warranty_void_reason_1 = fields.Many2one('warranty.void.reason', string="Warranty Void Reason", tracking=True)
    guaranty_expiry_date = fields.Date(string='Guarantee Expiry Date')
    # departments = fields.Many2one('field.service.department', required=True, string='Department', tracking=True, )
    departments = fields.Many2one('operating.unit', string='Department', tracking=True, )
    origin_department=fields.Many2one('operating.unit', default=lambda self: self.env.user.default_operating_unit_id.id,required=True, string='Origin Department', tracking=True, )
    priority_lavel_duration = fields.Char(string='Priority Level Duration', tracking=True)
    phone = fields.Char(string='Mobile', tracking=True, store=True, related="retail.mobile")
    user_id = fields.Many2one('res.users', string='users', default=lambda self: self.env.user, tracking=True)
    distance = fields.Integer(stirng="Distance")
    priority = fields.Selection([
        ('0', 'Very Low'),
        ('1', 'Low'),
        ('2', 'Normal'),
        ('3', 'High'),
        ('4', 'Very High')], string="Priority", tracking=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('service_for_approval', 'Submitted For Approval'),
        ('approval', 'Approved'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Canceled'),
    ], default='draft', string="Status", required=True)

    priority_levels = fields.Many2one('field.service.priority.level', string='Priority Level', tracking=True)
    p_delivery_date = fields.Date(string='Possible Delivery Date', tracking=True)
    customer_remark = fields.Html(string='Customer Remark')
    remark = fields.Html(string='Remark (Problem Description)')

    symptoms_lines_ids = fields.One2many('symptoms.lines', 'order_id', string="Symptoms", tracking=True)
    symptoms_lines_id = fields.Many2one('symptoms.lines', string="Symptoms", tracking=True)
    special_notes_ids = fields.One2many('special.notes', 'order_id', string="Special Notes", tracking=True)

    repair_status = fields.Selection([
        ('repaired', 'Repaired'),
        ('pending', 'Pending'),
        ('not_repaired', 'Not-repaired'),
        ('repairing', 'Repairing'),

    ], string='Repair Status', default='pending', tracking=True)

    repair_status1 = fields.Many2one('repair.status', string='Repair Status',
                                     readonly=True, tracking=True)
    product_receive_date = fields.Date(string='Receive Date', tracking=True)
    delivery_date = fields.Datetime(string='Delivery Date', readonly=True, tracking=True)
    item_receive_branch = fields.Many2one('res.branch', string='Item Receive CSC', tracking=True)
    item_receive_status = fields.Char(string='Item Receive Status', readonly=True)
    receive_customer = fields.Boolean(string='Is Receive From Customer', tracking=True)
    so_transfer = fields.Boolean(string='Is So Transfer', tracking=True)
    is_sms = fields.Boolean(string='Is SMS',default="True", tracking=True)
    special_note = fields.Char(string="Special Note", tracking=True)
    branch_name = fields.Many2one('res.branch', required=True, tracking=True,
                                  default=lambda self: self._get_user_branch(),
                                  domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    active = fields.Boolean(string='Active', default=True, copy=False, tracking=True)
    current_branch = fields.Many2one('res.branch', tracking=True)
    invoice_count = fields.Integer(string='Invoice Count', compute='_compute_invoice_count', tracking=True)
    so_approve = fields.Boolean(compute='_so_approve', string='approve', default=False)
    hide_invoice = fields.Boolean(compute="_hide_button_invoice", string="", )
    user_branch = fields.Many2one('res.branch', string="User Branch")
    receive_creted = fields.Boolean(string='Receive')
    transfer_creted = fields.Boolean(string='Transfer')
    transfered_branch = fields.Many2one('res.branch', tracking=True)
    claim_tag = fields.Boolean(string="Has Claim")
    so_created_branch = fields.Many2one('res.branch', string="Origin CSC")
    tat1 = fields.Integer(string='tat', compute='_tat', store=True)
    all_readonly = fields.Boolean(string="All readonly", default=False)
    is_transferable = fields.Boolean(string='Transfer', default=True)
    origin_branch = fields.Many2one('res.branch', default=lambda self: self.env.user.branch_id)
    engr_count = fields.Integer(compute='_compute_engr_count', store=False, string="Assigned Engineers")
    diagnosis_repair_count = fields.Integer(string="Total Number of Diagnosis & Repair",compute="get_diagnosis_repair_count")
    diagnosis_repair_ids = fields.One2many('diagnosis.repair', 'order_id', string="Diagnosis Repairs")
    billing_service_charge = fields.Float(string="Service Charge", compute="_compute_billing_service_charge")
    billing_parts_total = fields.Float(string="Parts Total", compute="_compute_billing_totals")
    billing_total_amount = fields.Float(string="Total Bill Amount", compute="_compute_billing_totals")
    billing_invoice_table = fields.Html(string="Billing Invoice", compute="_compute_billing_invoice_table", sanitize=False)

    # data_load = fields.Many2one('res.company', string="Company", domain=lambda self: self.load_data())
    previous_log_history_data=fields.One2many('previous.so.log.data','so_number')
    previous_so_log_data=fields.One2many('field.service.monitoring.data','pre_so_number',compute='_compute_order_lines')
    company_id=fields.Many2one('res.company',default=lambda self:self.env.company.id)
    is_parts_consumed = fields.Boolean(string='Is Parts Consumed', default=False, readonly=True)
    is_billed = fields.Boolean(string='Is Billed', default=False, compute='_compute_bill', store=True)
    is_delivered = fields.Boolean(string='Is Delivered', default=False)
    is_advance_payment_created = fields.Boolean(string='Is Advance Payment Created', default=False)
    is_advance_payment_show = fields.Boolean(compute='_compute_advance_payment')
    payment_history_count = fields.Integer(string='Payment History')
    is_advance_payment_show = fields.Boolean(compute='_compute_advance_payment')

    int_dept_transfer = fields.Boolean(default=False, string="Internal Department Transfer")
    so_temp_block = fields.Boolean(string="Temporary Block")
    qa_return_transfer = fields.Boolean(default=False, string="QA Return Transfer")
    qa_delivery_transfer = fields.Boolean(default=False, string="QA Return Transfer")
    internal_dept_transfer = fields.Boolean(default=False, string="Internal Department Transfer")
    has_required_picking = fields.Boolean(default=False, string="Picking Required")
    is_onsite_delivery = fields.Boolean(string="is Onsite")
    collection_ref = fields.Text(string='Collection Reference')
    collection_amount = fields.Float(string='Amount')

    pick_delivery_bool = fields.Boolean(string="is a pickup or delivery")
    is_blocked = fields.Boolean(default=False, string="Is Blocked")
    block_reason = fields.Char(string="Block Reason")

    pickup_status = fields.Selection(
        [('not_assigned', 'Not Assigned'), ('draft', 'Draft'), ('in_progress', 'In Progress'), ('picked', 'Picked'),
         ('in_transit', 'In Transit'),
         ('handover_requested', 'Handover Requested'), ('delivered', 'Delivered'), ('rescheduled', 'Rescheduled'),
         ('cancelled', 'Cancelled')], string='Pickup Status',
        readonly=True, tracking=True, compute="get_pickup_status")
    delivery_status = fields.Selection(
        [('not_assigned', 'Not Assigned'), ('draft', 'Draft'), ('picked', 'Picked'), ('in_transit', 'In Transit'),
         ('delivered', 'Delivered'), ('rescheduled', 'Rescheduled'), ('cancelled', 'Cancelled')], string='Delivery Status',
        readonly=True, tracking=True, compute="get_delivery_status")
    is_handed_over = fields.Boolean(default=False)
    show_confirm = fields.Boolean(default=False, compute='compute_show_confirm')
    severity = fields.Selection([
        ('general','General'),
        ('in-house', 'In-House'),
        ('employee_reference', 'Employee Reference'),
        ('urgent', 'Urgent'),
        ('very_urgent', 'Very Urgent'),
        ('repeated', 'Repeated'),
        ('vip', 'VIP'),
    ])
    severity_id = fields.Many2one('severity.priority', string='Severity')
    is_labour_claimed = fields.Boolean(string="Is Labour Claimed", default=False)
    media_line_ids = fields.One2many('service.communication', 'order_id', string='Communication')
    collection_count = fields.Integer(string='Invoice Count', compute='_compute_collection_count')
    service_flow = fields.Selection([
        ('item_receive', 'Item Receive'),
        ('order_transfer', 'Order Transfer'),
        ('assign_engineer', 'Assign Engineer'),
        ('diagnosis_repair', 'Diagnosis and Repair'),
        ('quality_assurance', 'Quality Assurance'),
        ('transfer_qa', 'Transfer To QA'),
        ('item_consumption', 'Item Consumption'),
        ('create_invoice', 'Create Invoice'),
        ('delivery', 'Delivery'),
    ], compute='_compute_service_flow')
    is_re_claimed = fields.Boolean(string='Is Re-Claimed')
    is_create_reclaimed = fields.Boolean(string='Is Re-Claimed')
    message = fields.Text(string='Re-Claimed SO')
    reclaimed_so = fields.Text(string='Re-Claimed SO')
    delivery_by = fields.Many2one('res.users',string="Delivery By")
    qms_no = fields.Char('QMS No')
    qms_create_date = fields.Datetime(string='QMS Create Date')
    visitor_phone = fields.Char(string='Vendor Phone')
    visitor_name = fields.Char(string='Vendor Name')
    visitor_email = fields.Char(string='Vendor Email')
    product_category = fields.Many2one('product.category',string='Product Category')
    customer_group = fields.Many2one('res.partner.category', string="Customer Type", )
    product_type = fields.Char(string='Product Type')
    physical_condition = fields.Char(string='Physical Condition')
    box_no = fields.Char(string='Box No', default='N/A')
    is_end_customer = fields.Boolean(string='End Customer')
    email = fields.Char(string='Email', tracking=True, store=True, related="retail.email")
    employee_ref = fields.Many2one('res.users', string='Employee Reference')
    warranty_void_attachment_ids = fields.Many2many('ir.attachment', 'warranty_void_attachment_rels', string="Attachment")
    pop_date_attachment_ids = fields.Many2many('ir.attachment', 'pop_date_attachment_rels', string="Attachment")
    addons_line_ids = fields.One2many('additional.items', 'order_id')
    attachment_id = fields.Many2one('ir.attachment', string="Attachment")
    voice_note_path = fields.Char(string="Local File Path")
    warning_message = fields.Char(string='message', readonly=1)
    is_warning_message = fields.Boolean(default=False)
    reclaim_count = fields.Integer()
    is_qms_block_show = fields.Boolean("IS QMS Block Show", default = False, compute='compute_is_qms_block_show')
    is_warranty = fields.Boolean(
        string='Is Warranty',
        compute='_compute_is_warranty',
        store=False
    )
    job_count = fields.Integer(compute='compute_job_count')
    is_onsite_service_complete = fields.Selection([
        ('complete', 'Complete'),
        ('incomplete', 'Incomplete'),
    ], compute='_compute_is_onsite_service_complete')
    is_approved = fields.Boolean(default=False)

    @api.depends('warranty_status')
    def _compute_is_warranty(self):
        for rec in self:
            rec.is_warranty = rec.warranty_status and rec.warranty_status.is_warranty == True

    cn = fields.Many2one('courier.receive.line', string="Courier CN")

    service_type_is_courier = fields.Boolean(compute="_compute_service_type_is_courier", store=True)
    crm_lead_id = fields.Many2one('crm.lead', string="CRM Lead")
    loaner_unit_ids = fields.One2many('loaner.unit', 'service_order_id', string="Loaner Unit")
    compliance_status = fields.Selection([('compliant','Compliant'),('non_compliant','Non Compliant')])
    first_time_fix = fields.Boolean(string="First Time Fix Rate", compute = '_compute_first_time_fix', default=True)

    certification_ids = fields.Many2many('engineer.certification', string="Certifications", compute='_compute_skill_certification_ids')
    skill_ids = fields.Many2many('engineer.skills', string="Need Skills For Solution", compute='_compute_skill_certification_ids')
    current_department = fields.Many2one('operating.unit', string="Current Department",)
    button_label = fields.Char(
        string="Button Label",Default="Order Transfer", compute="_compute_button_label"
    )
    product_brand_id = fields.Many2one('product.brand', string="Product Brand", related="product_id.brand_id")
    product_model_id = fields.Many2one('product.model', string="Product Brand", related="product_id.product_model_id")
    product_group_id = fields.Many2one('product.group', string="Product Group", related="product_id.group_id")

    sla_config_id = fields.Many2one('sla.vendor.config')

    response_deadline = fields.Datetime(
        compute='_compute_sla_deadlines',
        store=True,
        string='Response SLA Deadline'
    )
    resolution_deadline = fields.Datetime(
        compute='_compute_sla_deadlines',
        store=True,
        string='Resolution SLA Deadline'
    )
    sla_status = fields.Selection(
        [('compliant', 'Compliant'), ('breached', 'Breached')],
        compute='_compute_sla_status',
        store=True,
        string='SLA Status'
    )

    get_config = fields.Char(compute='_get_config_id')

    response_sla_breached = fields.Boolean(
        compute='_compute_sla_breaches',
        store=True,
        help="True if Response Deadline has passed"
    )

    resolution_sla_breached = fields.Boolean(
        compute='_compute_sla_breaches',
        store=True,
        help="True if Resolution Deadline has passed"
    )

    response_overdue_time = fields.Integer(
        compute='_compute_overdue_times',
        store=True,
        string='Response Overdue Time (hours)',
        help="Number of hours the response SLA is overdue"
    )

    resolution_overdue_time = fields.Integer(
        compute='_compute_overdue_times',
        store=True,
        string='Resolution Overdue Time (hours)',
        help="Number of hours the resolution SLA is overdue"
    )
    eta_display = fields.Char(string="ETA", compute='_compute_remaining_time')
    is_warranty_void = fields.Boolean(
        string="Is Warranty Void",
        compute='_compute_is_warranty_void',
        store=True
    )

    previous_service_type = fields.Many2one('service.type', string='Previous Service Type', tracking=True)
    converted_pickup_delivery_via_forwarded = fields.Boolean(default=False)
    previous_consumption_ids = fields.One2many(
        'so.item.consumption',
        'so_id',
        string="Previous Item Consumption",
        # compute='_compute_previous_consumption',
        store=False
    )

    @api.onchange('imei_no')
    def _onchange_imei_no_reload_consumption(self):
        if self.imei_no:
            self.previous_consumption_ids = self.env['so.item.consumption'].search([
                ('new_serial', '=', self.imei_no)
            ])
        else:
            self.previous_consumption_ids = False

    @api.onchange('retail', 'customer_id')
    def _onchange_partner_set_sla_config(self):
        """Auto-set SLA config when customer/vendor is changed.

        Keeps the change local to FieldService and only updates `sla_config_id`
        when a matching `sla.vendor.config` exists.
        """
        for rec in self:
            # Do not override if SLA already set (e.g. from CRM lead)
            if rec.sla_config_id:
                continue

            partner = rec.retail or rec.customer_id
            if not partner:
                rec.sla_config_id = False
                continue

            sla_config = rec.env['sla.vendor.config'].search(
                [('vendor_id', '=', partner.id)],
                limit=1
            )
            rec.sla_config_id = sla_config or False

    @api.depends('warranty_status')
    def _compute_is_warranty_void(self):
        for record in self:
            record.is_warranty_void = record.warranty_status.name != 'Void Warranty'

    @api.depends('order_date')
    def _compute_remaining_time(self):
        for rec in self:
            if rec.order_date:
                current_time = fields.Datetime.now()
                days = (current_time - rec.order_date).days
                if days == 0:
                    rec.eta_display = f"Today"
                else:
                    rec.eta_display = f"{days} day{'s' if days != 1 else ''}"
            else:
                rec.eta_display = "-"
    
    # -------------------------
    # Attachment Rehosting Utils
    # -------------------------
    def _copy_or_reassign_attachments_to_self(self, attachments):
        """Ensure the given attachments are readable via this service order by either:
        - Reassigning loose attachments (no res_model/res_id) to this record; or
        - Duplicating foreign attachments and attaching the copies to this record.

        Returns a recordset of the attachments that should be linked to the M2M field.
        """
        self.ensure_one()
        Attachment = self.env['ir.attachment'].sudo()
        target_company_id = self.company_id.id if self.company_id else False
        result = Attachment.browse()
        for att in attachments.sudo():
            # Already correctly attached to this record
            if att.res_model == self._name and att.res_id == self.id and (att.company_id.id == target_company_id or not att.company_id):
                result |= att
                continue

            # If attachment is loose/private (no target model), reassign in place
            if not att.res_model and not att.res_id:
                write_vals = {
                    'res_model': self._name,
                    'res_id': self.id,
                }
                # Align company
                write_vals['company_id'] = target_company_id
                att.write(write_vals)
                result |= att
                continue

            # Otherwise duplicate it and attach the copy to this record
            create_vals = {
                'name': att.name,
                'res_model': self._name,
                'res_id': self.id,
                'company_id': target_company_id,
            }
            if att.type == 'url':
                create_vals.update({'type': 'url', 'url': att.url})
            else:
                # Binary/file attachment
                create_vals.update({'type': 'binary', 'mimetype': att.mimetype or False})
                # Accessing datas requires sudo and may stream from filestore
                try:
                    create_vals['datas'] = att.datas
                except Exception:
                    # If datas cannot be read (rare), skip copying this attachment
                    continue
            new_att = Attachment.create(create_vals)
            result |= new_att
        return result

    def _rehost_m2m_attachments_fields(self, fields_to_process):
        """For each M2M attachment field name provided, ensure all linked attachments
        are attached to this service order (copying when necessary), and replace the
        M2M values with the rehosted/copies.
        """
        for field_name in fields_to_process:
            attachments = self[field_name]
            if not attachments:
                continue
            new_attachments = self._copy_or_reassign_attachments_to_self(attachments)
            # Replace M2M with the safe set; use context flag to avoid recursion
            self.with_context(skip_attachment_rehost=True).write({field_name: [(6, 0, new_attachments.ids)]})
    latitude = fields.Float(string='Customer Latitude', digits=(10, 7))
    longitude = fields.Float(string='Customer Longitude', digits=(10, 7))
    google_map_embed = fields.Html('Map Preview', compute='_compute_map_embed', sanitize=False)
    is_another_product = fields.Boolean(string='Is Unlisted Product', default=False)
    corrected_product_name = fields.Char(string='Product Name')
    hide_reset_to_draft_button = fields.Boolean(string='Hide Reset To Draft button', default=False)
    skip_bill = fields.Boolean(string='Skip BIll', default=False)

    @api.depends('latitude', 'longitude')
    def _compute_map_embed(self):
        for rec in self:
            if rec.latitude and rec.longitude:
                rec.google_map_embed = f"""
                                <iframe width="100%" height="300" frameborder="0" style="border:0"
                                    src="https://www.google.com/maps?q={rec.latitude},{rec.longitude}&hl=es;z=14&output=embed"
                                    allowfullscreen>
                                </iframe>
                            """
            else:
                rec.google_map_embed = "<p><i>Location coordinates not set.</i></p>"

    @api.depends( 'response_deadline', 'resolution_deadline')
    def _compute_overdue_times(self):
        now = fields.Datetime.now()
        for service in self:
            # Calculate Response Overdue Time
            if service.response_deadline and service.response_deadline < now:
                delta = now - service.response_deadline
                service.response_overdue_time = int(delta.total_seconds() / 3600)  # Convert to hours
            else:
                service.response_overdue_time = 0

            # Calculate Resolution Overdue Time
            if service.resolution_deadline and service.resolution_deadline < now:
                delta = now - service.resolution_deadline
                service.resolution_overdue_time = int(delta.total_seconds() / 3600)  # Convert to hours
            else:
                service.resolution_overdue_time = 0

    @api.depends('response_deadline', 'resolution_deadline')
    def _compute_sla_breaches(self):
        now = fields.Datetime.now()
        for service in self:
            # Check Response SLA Breach
            if service.response_deadline and service.response_deadline < now:
                service.response_sla_breached = True
            else:
                service.response_sla_breached = False

            # Check Resolution SLA Breach
            if service.resolution_deadline and service.resolution_deadline < now:
                service.resolution_sla_breached = True
            else:
                service.resolution_sla_breached = False

    def _get_config_id(self):
        for rec in self:
            rec.get_config = ''
            # If SLA already set (e.g. by onchange), keep it
            if rec.sla_config_id:
                continue

            SlaConfig = rec.env['sla.vendor.config'].sudo()
            config_id = SlaConfig.browse()

            # 1) Try to get SLA from related CRM lead, if any
            if rec.crm_lead_id and hasattr(rec.crm_lead_id, 'sla_config_id') and rec.crm_lead_id.sla_config_id:
                config_id = rec.crm_lead_id.sla_config_id

            # 2) Fallback: try to find SLA by selected partner (retail or customer)
            if not config_id:
                partner = rec.retail or rec.customer_id
                if partner:
                    config_id = SlaConfig.search([('vendor_id', '=', partner.id)], limit=1)

            if config_id:
                rec.sla_config_id = config_id
                rec.get_config = ''

    @api.depends('sla_config_id', 'create_date')
    def _compute_sla_deadlines(self):
        for service in self:
            sla_config = service.sla_config_id
            if sla_config:
                # Use create_date if available, otherwise fall back to order_date or now
                base_date = service.create_date or service.order_date or fields.Datetime.now()
                service.response_deadline = base_date + timedelta(hours=sla_config.response_time or 0)
                service.resolution_deadline = base_date + timedelta(hours=sla_config.resolution_time or 0)
            else:
                service.response_deadline = False
                service.resolution_deadline = False

    @api.depends('response_deadline', 'resolution_deadline')
    def _compute_sla_status(self):
        for service in self:
            current_time = fields.Datetime.now()
            sla_status = 'compliant'

            if service.response_deadline and service.response_deadline < current_time:
                sla_status = 'breached'
            elif service.resolution_deadline and service.resolution_deadline < current_time:
                sla_status = 'breached'
            # Optional: Handle other stages (e.g., "Done")
            # elif task.stage_id.name == 'Done':
            #     sla_status = 'compliant'

            service.sla_status = sla_status

    def _set_urgent_priority(self):
        if self.x_urgency_level:
            self.x_urgency_level = 'critical'

    @api.model
    def check_sla_breaches(self):
        """
        This method is called by a scheduled action (cron).
        It logs SLA breaches and optionally triggers alerts.
        """
        now = fields.Datetime.now()

        breached_service = self.search([('sla_status', '=', 'breached')])
        if breached_service:
            for service in breached_service:
                if not service.resolution_deadline:
                    continue

                delta = now - service.resolution_deadline
                days_overdue = delta.days
                message = "Task '{}' SLA Breached: Overdue by {} day(s).".format(service.order_no, days_overdue)
                number = service.crm_lead_id.user_id.mobile
                if number:
                    self._send_sms(number, message)

    def _send_sms(self, to_number, message):
        """
        Sends a WhatsApp message using the Twilio API.

        :param to_number: The recipient's WhatsApp number in E.164 format (e.g., +1415xxxxxxx)
        :param message: The message body to send.
        :return: Twilio message SID if successful.
        """
        account_sid = self.env['ir.config_parameter'].sudo().get_param('twilio_account_sid')
        auth_token = self.env['ir.config_parameter'].sudo().get_param('twilio_auth_token')
        whatsapp_number = self.env['ir.config_parameter'].sudo().get_param(
            'twilio_whatsapp_number')  # whatsapp:+***********

        if account_sid and auth_token and whatsapp_number:
            try:
                client = Client(account_sid, auth_token)
                message = client.messages.create(
                    body=message,
                    from_=whatsapp_number,
                    to=f'whatsapp:{to_number}'
                )
                return message.sid
            except Exception as e:
                return False
        else:
            return False

    lead_count = fields.Integer(string='Lead Count', compute='_compute_lead_count', store=True)

    def _compute_lead_count(self):
        for rec in self:
            if rec.crm_lead_id:
                rec.lead_count = self.env['crm.lead'].sudo().search_count([
                    ('id', '=', rec.crm_lead_id.id)
                ])
            else:
                rec.lead_count = 0

    def action_view_lead(self):
        self.ensure_one()
        return {
            'name': 'CRM Lead',
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'list,form',
            'domain': [('id', '=', self.crm_lead_id.id)],
        }

    @api.onchange('cn')
    def _onchange_cn(self):
        for rec in self:
            if rec.cn:
                rec.retail = rec.cn.partner_id
                rec.phone = rec.cn.partner_id.mobile or ''
                rec.email = rec.cn.partner_id.email or ''
            else:
                rec.customer_id = False
                rec.phone = ''
                rec.email = ''

    @api.onchange('retail')
    def _onchange_retail(self):
        for rec in self:
            if rec.retail and rec.retail.category_id:
                rec.customer_group = rec.retail.category_id.ids[0]
            else:
                rec.customer_group = False

    warehouse_id = fields.Many2one ('stock.warehouse','Warehouse',default=lambda self: self.env.user.context_default_warehouse_id.id)
    def _compute_button_label(self):
        for rec in self:
            if rec.state == 'confirm':
                stock_picking_record = self.env['stock.picking'].search([('service_order_id','=',rec.id),('state','!=','cancel')], order='id desc', limit=1)
                # qc_trnafer_list = ['Transfer To QC', 'Transfer From QC (QA Return)', 'Transfer To Delivery']
                # if 'default_int_dept_transfer_flag' in self.env.context.keys() and self.env.context.get(
                #         'default_int_dept_transfer_flag') == True:
                #     get_transfer_transection_type = self.env['transection.type'].sudo().search(
                #         [('name', 'in', qc_trnafer_list)])
                # else:
                #     get_transfer_transection_type = self.env['transection.type'].sudo().search(
                #         [('name', 'ilike', 'transfer%'), ('name', 'not in', qc_trnafer_list)])
                # get_repair_status = self.env['repair.status'].sudo().search(
                #     [('transection_type', 'in', get_transfer_transection_type.ids)])
                #
                # if rec.repair_status1.id in get_repair_status.ids:
                #     rec.button_label = 'Receipt'
                # else:
                if rec.repair_status1.repair_status == 'Initial' and stock_picking_record and stock_picking_record.state == 'assigned':
                    rec.button_label = 'Receive'
                elif rec.repair_status1.repair_status == 'Ready For QC' and stock_picking_record and stock_picking_record.state != 'assigned':
                    rec.button_label = 'Receive'
                else:
                    rec.button_label = 'Order Transfer'
            else:
                rec.button_label = 'Order Transfer'


    # @api.depends('state')
    # def _compute_button_label(self):
    #     for record in self:
    #         if record.state == 'draft':
    #             record.button_label = "Submit"
    #         else:
    #             record.button_label = "Revert"
    #

    @api.onchange('departments')
    def onchange_department(self):
        for rec in self:
            if rec.departments:
                rec.current_department = rec.departments.id


    @api.depends('symptoms_lines_ids')
    def _compute_skill_certification_ids(self):
        for rec in self:
            rec.skill_ids = False
            if rec.symptoms_lines_ids:
                for record in rec.symptoms_lines_ids:
                    if record.symptoms.skill_ids:
                        rec.skill_ids |= record.symptoms.skill_ids
            rec.certification_ids = False
            if rec.skill_ids:
                # Get certifications where ALL skill_ids are in rec.skill_ids
                certifications = self.env['engineer.certification'].search([])  # start with all
                matching_certs = certifications.filtered(
                    lambda cert: set(cert.skill.ids).issubset(set(rec.skill_ids.ids))
                )
                rec.certification_ids = matching_certs.ids if matching_certs else False


                # For If All Skill Are Not Covered By One Certification

                # remaining_skills = set(rec.skill_ids.ids)
                # selected_certs = self.env['engineer.certification']
                #
                # while remaining_skills:
                #     # Find the certification that covers the most of the remaining skills
                #     best_cert = None
                #     max_overlap = 0
                #     for cert in self.env['engineer.certification'].search([]):
                #         overlap = len(set(cert.skill.ids) & remaining_skills)
                #         if overlap > max_overlap:
                #             best_cert = cert
                #             max_overlap = overlap
                #     if not best_cert:
                #         break  # no more coverage possible
                #     selected_certs |= best_cert
                #     remaining_skills -= set(best_cert.skill_ids.ids)
                #
                # rec.certification_ids = selected_certs if selected_certs else False




    @api.depends('product_id','symptoms_lines_ids')
    def _compute_first_time_fix(self):
        for rec in self:
            rec.first_time_fix = True
            existing_rec = self.env['field.service'].search([('product_id','=',rec.product_id.id),('state','=','confirm')])
            for record in existing_rec:
                ex_symptoms = record.symptoms_lines_ids.mapped('symptoms')
                own_symptoms = rec.symptoms_lines_ids.mapped('symptoms')
                if ex_symptoms == own_symptoms:
                    rec.first_time_fix = False



    @api.depends('service_type')
    def _compute_service_type_is_courier(self):
        for record in self:
            record.service_type_is_courier = record.service_type.name == "Courier Service" if record.service_type else False

    @api.depends('order_date','imei_no','service_type','qms_no','departments','warranty_status')
    def _compute_allowed_products(self):
        self._cr.execute("""SELECT id FROM product_template where type='consu' and is_spare_part ='false'""") # and tracking='serial'
        tagged_templates = {row[0] for row in self._cr.fetchall()}
        products = self.env['product.product'].search([('product_tmpl_id', 'in', list(tagged_templates))])
        for record in self:
            record.default_product_ids = products

    @api.onchange('customer_id')
    def _onchange_customer_id(self):
        if self.customer_id:
            address_parts = filter(None, [
                self.customer_id.street,
                self.customer_id.street2,
                self.customer_id.city,
                self.customer_id.state_id.name if self.customer_id.state_id else "",
                self.customer_id.zip,
            ])
            self.pickup_street = ", ".join(address_parts)
            self.pickup_country = self.customer_id.country_id if self.customer_id.country_id else False
        else:
            self.pickup_street = False
            self.pickup_country = False

    @api.onchange('branch_name')
    def compute_is_qms_block_show(self):
        if self.branch_name:
            if self.branch_name.qms_information:
                self.is_qms_block_show = True
            else:
                self.is_qms_block_show = False
        else:
            self.is_qms_block_show = False

    item_receive_count = fields.Integer(string='Task Count', compute='_compute_item_receive_count')
    order_transfer_count = fields.Integer(string='Task Count', compute='_compute_order_transfer_count')
    item_consumption_count = fields.Integer(string='Task Count', compute='_compute_item_consumption_count')
    item_delivery_count = fields.Integer(string='Task Count', compute='_compute_item_delivery_count')
    has_warranty_set = fields.Char(compute='_has_warranty_set')

    def _compute_item_consumption_count(self):
        for rec in self:
            count = self.env['so.item.consumption'].search_count(
                [('so_id', '=', rec.id)])
            rec.item_consumption_count = count

    def _compute_order_transfer_count(self):
        for rec in self:
            transfer_ids = self.env['repair.status'].search([
                ('transection_type', 'in',
                 self.env['transection.type'].search(
                     [('name', 'in', ['Transfer To Department', 'Transfer To Branch'])]).ids)
            ])
            picking = self.env['stock.picking'].search(
                [('picking_type_code', '=', 'internal'),
                 ('destination_type', 'in', transfer_ids.ids),
                 ('service_order_id', 'in', rec.ids)])
            if picking:
                count = self.env['stock.picking'].search_count(
                    [('id', 'in', picking.ids)])
                rec.order_transfer_count = count
            else:
                rec.order_transfer_count = 0

    def _compute_item_receive_count(self):
        for rec in self:
            count = 0
            count = self.env['stock.picking'].search_count(
                [('service_order_id', 'in', rec.ids), ('smrt_btn_receive', '=', True)])
            rec.item_receive_count = count

    def _compute_item_delivery_count(self):
        for rec in self:
            count = 0
            count = self.env['stock.picking'].search_count(
                [('service_ids', 'in', rec.ids), ('picking_delivery', '=', True), ('name', '=like', 'SOD%')])
            rec.item_delivery_count = count

    def start_recording(self):
        # Placeholder method for starting recording
        # No backend action is needed here as recording happens in the frontend
        return True

    def stop_recording(self):
        # Placeholder method for stopping recording
        # This action can be handled entirely by the frontend
        return True

    def play_recording(self):
        # This method can fetch and play the recorded audio if needed
        if self.voice_note_path:
            return {
                'type': 'ir.actions.act_url',
                'url': f'file://{self.voice_note_path}',
                'target': 'new',
            }
        return True

    @api.model
    def save_voice_note(self, file_name, file_content):
        directory = '/path/to/local/directory'  # Change to your desired directory
        if not os.path.exists(directory):
            os.makedirs(directory)

        file_path = os.path.join(directory, file_name)
        with open(file_path, 'wb') as f:
            f.write(base64.b64decode(file_content))

        # Save as an attachment
        attachment = self.env['ir.attachment'].create({
            'name': file_name,
            'datas': file_content,
            'res_model': self._name,
            'res_id': self.id,
            'type': 'binary',
        })
        self.write({
            'voice_note_path': file_path,
            'attachment_id': attachment.id,
        })
        return {
            'attachment_id': attachment.id,
            'file_path': file_path,
        }

    @api.onchange('product_id')
    def onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.product_category = rec.product_id.categ_id.id
                if rec.product_id.tracking == 'serial':
                    rec.product_type = rec.product_id.tracking
                else:
                    rec.product_type = "Non-Serial"
            # if rec.product_id and rec.product_id.warranty > 0 :
                # warranty = self.env['warranty.status'].search(
                #     [('is_warranty', '=', True)],limit=1)
                # rec.warranty_status = warranty.id
            if rec.p_date and rec.product_id:
                purchase_date = rec.p_date
                warranty_months = rec.product_id.warranty

                # warranty expiry date
                expiry_date = purchase_date + relativedelta(months=warranty_months)

                # today
                today = fields.Date.today()

                # check if warranty is valid
                if today <= expiry_date:
                    warranty = self.env['warranty.status'].search([('is_warranty', '=', True)], limit=1)
                    rec.warranty_status = warranty.id
                else:
                    no_warranty = self.env['warranty.status'].search([('is_warranty', '=', False)], limit=1)
                    rec.warranty_status = no_warranty.id

    @api.depends('product_id')
    def _has_warranty_set(self):
        for rec in self:
            rec.has_warranty_set = ''
            rec.warning_message = ''
            rec.is_warning_message = False
            if rec.product_id and rec.product_id.warranty == 0:
                rec.is_warning_message = True
                rec.warning_message = 'Warranty period is not set for this product'
                # rec.warranty_status = False

    @api.onchange('qms_no')
    def onchange_qms_no(self):
        for rec in self:

            if rec.qms_no:
                exist_rec = self.env['field.service'].search([('qms_no', '=', rec.qms_no)])
                if exist_rec:
                    rec.qms_no = None
                    raise ValidationError("With Same QMS Record Multiple Service Order Can not Create")
                record = self.env['queue.management.system'].search([('name', '=',rec.qms_no)])
                if record:
                    rec.qms_create_date = record.qms_create_date
                    rec.visitor_phone = record.visitor_num
                    rec.visitor_name = record.visitor_name
                    rec.visitor_email = record.visitor_email

    # @api.onchange('is_end_customer')
    # def _onchange_end_customer(self):
    #     if self.is_end_customer:
    #         if not self.customer_id:
    #             customer_id = self.env['res.partner'].create({
    #                 'name': self.visitor_name,
    #                 'mobile': self.visitor_phone,
    #             })
    #             if customer_id:
    #                 self.customer_id = customer_id.id
    #         self.is_end_customer = False

    @api.onchange('is_end_customer')
    def _onchange_end_customer(self):
        if self.is_end_customer:
            partner = self.env['res.partner'].sudo().search([('mobile', 'ilike', self.visitor_phone)],limit=1)
            self.customer_id = partner.id
            self.retail = partner.id
            self.email = partner.email

    @api.onchange('severity_id')
    def _onchange_priority(self):
        for rec in self:
            if rec.severity_id:
                # Convert integer to string for selection field
                rec.priority = str(rec.severity_id.priority_value)

    @api.depends('company_id')
    def _compute_bill(self):
        for rec in self:
            move_id = self.env['account.move'].search([('so_number', '=', rec.id)])
            if move_id.payment_state == 'paid':
                rec.is_billed = True

    @api.depends('diagnosis_repair_ids.diagnosis_repair_lines_ids.service_charge')
    def _compute_billing_service_charge(self):
        for rec in self:
            rec.billing_service_charge = sum(rec.diagnosis_repair_ids.mapped('diagnosis_repair_lines_ids.service_charge'))

    @api.depends(
        'billing_service_charge',
        'diagnosis_repair_ids.add_part_line.consume_qty',
        'diagnosis_repair_ids.add_part_line.unit_price',
        'diagnosis_repair_ids.add_part_line.st_state',
    )
    def _compute_billing_totals(self):
        for rec in self:
            part_lines = rec.diagnosis_repair_ids.mapped('add_part_line').filtered(
                lambda line: line.consume_qty and line.st_state != 'cancel'
            )
            rec.billing_parts_total = sum(line.consume_qty * line.unit_price for line in part_lines)
            rec.billing_total_amount = rec.billing_service_charge + rec.billing_parts_total

    @api.depends(
        'billing_service_charge',
        'billing_parts_total',
        'billing_total_amount',
        'diagnosis_repair_ids.add_part_line.part_id',
        'diagnosis_repair_ids.add_part_line.consume_qty',
        'diagnosis_repair_ids.add_part_line.unit_price',
        'diagnosis_repair_ids.add_part_line.st_state',
    )
    def _compute_billing_invoice_table(self):
        for rec in self:
            part_lines = rec.diagnosis_repair_ids.mapped('add_part_line').filtered(
                lambda line: line.consume_qty and line.st_state != 'cancel'
            )
            rec.billing_invoice_table = self.env['ir.qweb']._render(
                'usl_service_erp.field_service_billing_invoice_table',
                {
                    'part_lines': part_lines,
                    'service_charge': rec.billing_service_charge,
                    'parts_total': rec.billing_parts_total,
                    'total_amount': rec.billing_total_amount,
                }
            )


    @api.depends('repair_status1')
    def _compute_service_flow(self):
        for rec in self:
            if rec.service_type.is_onsite == False:
                if rec.repair_status1.repair_status in ['Initial']:
                    rec.service_flow = 'order_transfer'
                elif rec.repair_status1.repair_status in ['Transfer To Department', 'Transfer To Branch']:
                    picking_ids = self.env['stock.picking'].search([('service_order_id', 'in', rec.ids),('custom_operation_transfer', '=', True)])
                    if any(picking_id.state != 'done' for picking_id in picking_ids):
                        rec.service_flow = 'order_transfer'

                elif rec.repair_status1.repair_status in ['Pending/ In Progress']:
                    picking_ids = self.env['stock.picking'].search([('service_order_id', 'in', rec.ids), ('custom_operation_transfer', '=', True)])
                    assign_engineer_id = self.env['assign.engineer.details'].search([('order_id', '=', rec.id)])
                    assign_engineer_line_ids = self.env['assign.engineer.lines'].search(
                        [('engineer_id', '=', assign_engineer_id.ids)])
                    if any(picking_id.state == 'done' for picking_id in picking_ids) or all(not line.engineer_name for line in assign_engineer_line_ids):
                        rec.service_flow = 'assign_engineer'
                    elif any(picking_id.state != 'done' for picking_id in picking_ids):
                        rec.service_flow = 'order_transfer'
                    else:
                        rec.service_flow = 'diagnosis_repair'
                elif rec.repair_status1.repair_status in ['Assigned', 'Under Diagnosis', 'Under Repair', 'Ready For Replacement', 'Part In Transit']:
                    rec.service_flow = 'diagnosis_repair'
                elif rec.repair_status1.repair_status in ['Product Return To Customer']:
                    rec.service_flow = 'delivery'
                elif rec.repair_status1.repair_status in ['Ready For QC']:
                    destination_type_id = self.env['repair.status'].search([('repair_status', '=like', 'Transfer To QC Department%'),
                                                                            ('transection_type', '=', self.env['transection.type'].search([('name', '=like', 'Transfer To QC%')]).id)
                                                                            ])
                    picking_ids = self.env['stock.picking'].search([
                        ('destination_type', '=', destination_type_id.id),
                        ('service_order_id', 'in', rec.ids),
                        ('int_dept_transfer_flag', '=', True),
                        ('origin','=', False)
                    ])
                    if all(picking_id.state == 'done' for picking_id in picking_ids):
                        rec.service_flow = 'quality_assurance'
                    else:
                        rec.service_flow = 'transfer_qa'

                elif rec.repair_status1.repair_status in ['QA Assigned', 'Under QC', 'QA Return']:
                    rec.service_flow = 'quality_assurance'
                elif rec.repair_status1.repair_status in ['Ready To Deliver']:
                    # Transfer To Delivery Department
                    picking_ids = self.env['stock.picking'].search([
                        ('destination_type.repair_status', '=ilike', 'Transfer To Delivery Department%'),
                        ('service_order_id', 'in', rec.ids),

                    ])
                    if picking_ids and all(picking_id.state != 'done' for picking_id in picking_ids):
                        rec.service_flow = 'quality_assurance'
                    elif not picking_ids:
                        rec.service_flow = 'quality_assurance'
                    elif picking_ids and all(picking_id.state == 'done' for picking_id in picking_ids) and rec.service_type.is_logistic:
                        rec.service_flow = False
                    else:
                        rec.service_flow = 'delivery'
                else:
                    rec.service_flow = False
            else:
                rec.service_flow = ''

    def _compute_collection_count(self):
        collection_cnt = self.env['batch.payment'].search_count([('service_order_id', '=', self.id)])
        self.collection_count = collection_cnt

    def action_view_collection(self):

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

    def action_assign_engineer(self):
        if self.all_readonly:
            raise ValidationError('You can not access it')

        if self.state != "confirm":
            # raise exec("Service Order is not approved")
            raise ValidationError("Service Order is not confirmed yet")
        else:
            if not self.receive_customer:
                raise ValidationError("Service Order Item is not received yet")
            else:

                engineers = self.env['assign.engineer.details'].search([('order_id', '=', self.id)])
                result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_assign_engineer_details')
                # override the context to get rid of the default filtering on operation type
                prepare_assign_engineer_line = []
                for line in self.symptoms_lines_ids:
                    vals = (0, 0, {
                        'symptom_id': line.symptoms.id
                    })
                    prepare_assign_engineer_line.append(vals)

                # choose the view_mode accordingly
                if not engineers:
                    result['context'] = {'default_order_id': self.id,
                                         'default_branch_id': self.branch_name.id,
                                         'default_assign_engineer_lines_ids': prepare_assign_engineer_line
                                         }
                elif len(engineers) > 1:
                    result['domain'] = [('id', 'in', engineers.ids)]
                    result['context'] = {'search_default_order_id': self.id}
                    tree_view = self.env.ref('usl_service_erp.view_assign_engineer_details_tree', False)
                    form_view = self.env.ref('usl_service_erp.view_assign_engineer_details_form', False)
                    views = []
                    if tree_view:
                        views.append((tree_view.id, 'list'))
                    if form_view:
                        views.append((form_view.id, 'form'))
                    if views:
                        result['views'] = views
                elif len(engineers) == 1:
                    res = self.env.ref('usl_service_erp.view_assign_engineer_details_form', False)
                    form_view = [(res and res.id or False, 'form')]
                    result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                   view != 'form']
                    result['res_id'] = engineers.id
                return result





    def get_repair_status_info(self,*args):
        values=[]
        for item in args:
            if item:
                repair_status_id=self.env['repair.status'].sudo().search([('transection_type', 'in',
                                                          self.env['transection.type'].sudo().search(
                                                              [('name', '=ilike', f'{item}%')]).ids)])
                values.append(repair_status_id.id)
        return values

    @api.depends("company_id")
    def compute_show_confirm(self):
        for rec in self:
            rec.show_confirm = False
            handed_over_pickup = self.env['pickup.delivery.board'].sudo().search(
                [('service_order', '=', rec.id), ('state', '=', 'handover_requested')], limit=1)
            if not rec.service_type.is_logistic:
                rec.show_confirm = True
            if rec.service_type.is_logistic:
                rec.show_confirm = False
            if rec.service_type.is_logistic and handed_over_pickup:
                rec.show_confirm = True


    @api.depends("company_id")
    def get_delivery_status(self):
        for rec in self:
            delivery_exists = self.env['pickup.delivery.board'].search([('service_order', '=', rec.id),('job_type', '=', 'delivery')])
            rec.delivery_status = 'not_assigned'
            if delivery_exists:
                for delivery in delivery_exists:
                    if delivery.state != 'cancelled':
                        if delivery.state == 'draft':
                            rec.delivery_status = 'draft'
                        if delivery.state == 'picked':
                            rec.delivery_status = 'picked'
                        if delivery.state == 'in_transit':
                            rec.delivery_status = 'in_transit'
                        if delivery.state == 'delivered':
                            rec.delivery_status = 'delivered'
                        if delivery.state == 'rescheduled':
                            rec.delivery_status = 'rescheduled'
            else:
                rec.delivery_status = 'not_assigned'

    @api.depends("company_id")
    def get_pickup_status(self):
        for rec in self:
            pickup_exists = self.env['pickup.delivery.board'].search([('service_order', '=', rec.id),('job_type', '=', 'pickup')])
            rec.pickup_status = 'not_assigned'
            if pickup_exists:
                for pickup in pickup_exists:
                    if pickup.state != 'cancelled':
                        if pickup.state == 'draft':
                            rec.pickup_status = 'draft'
                        if pickup.state == 'in_progress':
                            rec.pickup_status = 'in_progress'
                        if pickup.state == 'picked':
                            rec.pickup_status = 'picked'
                        if pickup.state == 'in_transit':
                            rec.pickup_status = 'in_transit'
                        if pickup.state == 'delivered':
                            rec.pickup_status = 'delivered'
                        if pickup.state == 'handover_requested':
                            rec.pickup_status = 'handover_requested'
                        if pickup.state == 'rescheduled':
                            rec.pickup_status = 'rescheduled'
            else:
                rec.pickup_status = 'not_assigned'


    @api.onchange('service_type')
    def onchange_service_type(self):
        if self.service_type.is_onsite==True:
            self.is_onsite_delivery=True
        else:
            self.is_onsite_delivery = False

    @api.onchange('pickup_district')
    def _onchange_pickup_district(self):
        self.pickup_area = False
        if self.pickup_district:
            return {
                'domain': {
                    'pickup_area': [
                        ('parent_area.area_name', '=', self.pickup_district.area_name)
                    ]
                }
            }
        else:
            return {'domain': {'pickup_area': [('id', '=', False)]}}

    @api.onchange("service_type")
    def _onchange_service_type(self):
        for rec in self:
            if rec.service_type and rec.service_type.is_logistic:
                rec.pick_delivery_bool = True
                # Perform the search once to get the delivery address
                delivery_address = self.env['res.partner'].search([
                    ('parent_id', '=', rec.customer_id.id),
                    ('type', '=', 'delivery')
                ], limit=1)

                rec.pickup_area = delivery_address.customer_area.id if delivery_address else False
                # rec.pickup_district = delivery_address.state_id.id if delivery_address and delivery_address.state_id else False

                # Keep existing (computed) country, usually company country (Bangladesh),
                # unless a specific delivery address country is found.
                # rec.pickup_country = delivery_address.country_id.id if delivery_address and delivery_address.country_id else False
                if delivery_address and delivery_address.country_id:
                    rec.pickup_country = delivery_address.country_id.id

            else:
                rec.pick_delivery_bool = False
                rec.pickup_area = False
                # rec.pickup_district = False
                rec.pickup_country = False


    @api.depends("company_id")
    def get_diagnosis_repair_count(self):
        for rec in self:
            get_diagnosis_data=self.env['diagnosis.repair'].sudo().search_count(['|',('company_id','=',rec.company_id.id),('company_id', '=', False),('order_id','=',rec.id)])
            rec.diagnosis_repair_count=get_diagnosis_data

    def show_payment_history(self):
        pass

    @api.depends("company_id")
    def _compute_engr_count(self):
        for rec in self:
            count = 0
            eng_assign = rec.env['assign.engineer.details'].search([('order_id', '=', rec.id)])
            count = rec.env['assign.engineer.lines'].search_count([('engineer_id', 'in', eng_assign.ids)])
            rec.engr_count = count

    # def _compute_order_lines(self):
    #     for rec in self:
    #         rec.previous_so_log_data=None
    #         if rec.imei_no:
    #             get_data = self.env['field.service.monitoring.data'].sudo().search(
    #                 [('imei_no', '=', rec.imei_no),('so_number', '!=', rec.id)]) # ('so_number', '!=', rec.ids[0])
    #             rec.previous_so_log_data=get_data
    # @api.depends('imei_no')
    def _compute_order_lines(self):
        for rec in self:
            rec.previous_so_log_data = [(5, 0, 0)]
            if rec.imei_no:
                # Find all service orders with the same IMEI, ordered by ID (creation order)
                all_so = self.env['field.service'].sudo().search([
                    ('imei_no', '=', rec.imei_no)
                ], order='id asc')

                # Update pre_so_number for all service orders with this IMEI
                stock_picking = self.env['stock.picking']
                for i, so in enumerate(all_so):
                    # Get existing monitoring data for this service order
                    monitoring_data = self.env['field.service.monitoring.data'].sudo().search([
                        ('so_number', '=', so.id)
                    ], limit=1)

                    picking = stock_picking.search(
                        [('service_ids', '=', so.id),('picking_delivery', '=', True), ('name', 'ilike', 'SOD%')], limit=1)
                    diagnosis_repair = self.env['diagnosis.repair'].sudo().search([('order_id', '=', so.id)],limit=1)

                    if monitoring_data:
                        # Set pre_so_number to the immediate predecessor
                        if i > 0:
                            prev_so = all_so[i - 1]
                            monitoring_data.pre_so_number = prev_so.id
                        else:
                            monitoring_data.pre_so_number = False  # First SO has no predecessor

                        assign_eng_detail = self.env['assign.engineer.details'].sudo().search([('order_id', '=', so.id)],limit=1)
                        assign_eng_line = self.env['assign.engineer.lines'].sudo().search([('engineer_id', '=', assign_eng_detail.id)],limit=1,order='id desc')
                        if not monitoring_data.item_receive_branch:
                            monitoring_data.item_receive_branch = so.item_receive_branch
                        if not monitoring_data.receive_by:
                            monitoring_data.receive_by = so.user_id
                        if not monitoring_data.department:
                            monitoring_data.department = so.departments if so.departments else False
                        if not monitoring_data.delivery_no:
                            monitoring_data.delivery_no = picking.name if picking else False
                        if not monitoring_data.delivery_date:
                            monitoring_data.delivery_date = so.delivery_date if so.delivery_date else False
                        if not monitoring_data.delivery_by:
                            monitoring_data.delivery_by = so.delivery_by if so.delivery_by else False
                        if not monitoring_data.expected_deliver_date:
                            monitoring_data.expected_deliver_date = so.p_delivery_date if so.p_delivery_date else False
                        if not monitoring_data.warranty_expiry_date_p:
                            monitoring_data.warranty_expiry_date_p = so.warranty_expiry_date_p if so.warranty_expiry_date_p else False
                        if not monitoring_data.brand_name:
                            monitoring_data.brand_name = so.product_brand_id if so.product_brand_id else False
                        if not monitoring_data.assign_f:
                            monitoring_data.assign_f = 'diagnosis and repair'
                        if not monitoring_data.assign_eng_dr:
                            monitoring_data.assign_eng_dr = assign_eng_line.engineer_name
                        if not monitoring_data.assign_date_dr:
                            monitoring_data.assign_date_dr = assign_eng_line.assign_date
                        if not monitoring_data.assign_by_dr:
                            monitoring_data.assign_by_dr = assign_eng_detail.write_uid
                        if not monitoring_data.remarks:
                            monitoring_data.remarks = assign_eng_line.remarks
                        if not monitoring_data.email:
                            monitoring_data.email = monitoring_data.customer.email
                        if not monitoring_data.mobile:
                            monitoring_data.mobile = monitoring_data.customer.mobile
                        if not monitoring_data.warranty_end:
                            monitoring_data.warranty_end = monitoring_data.warranty_start + timedelta(days=monitoring_data.product.warranty) if monitoring_data.warranty_start and monitoring_data.product.warranty else False
                        if not monitoring_data.repair_duration:
                            # Fix: Get the value properly from diagnosis_repair
                            repair_duration_value = diagnosis_repair.repair_duration
                            if repair_duration_value:
                                monitoring_data.repair_duration = repair_duration_value
                            else:
                                monitoring_data.repair_duration = 0
                        if not monitoring_data.repair_time:
                            # Fix: Convert to float before division
                            repair_duration_val = float(
                                monitoring_data.repair_duration) if monitoring_data.repair_duration else 0
                            monitoring_data.repair_time = repair_duration_val / 1440 if repair_duration_val else 0
                        if not monitoring_data.inv_name:
                            account_move = self.env['account.move'].search([('so_number', '=', rec.id)],limit=1)
                            monitoring_data.inv_name = account_move.name

                # Get all monitoring data records with the same IMEI to display in the One2many
                get_data = self.env['field.service.monitoring.data'].sudo().search([
                    ('imei_no', '=', rec.imei_no)
                ])

                rec.previous_so_log_data = [(6, 0, get_data.ids)]


    @api.onchange('departments')
    def set_origin_department(self):
        for rec in self:
            if rec.departments:
                rec.origin_department= self.env.user.default_operating_unit_id.id

    @api.onchange('imei_no')
    def set_previous_log_history(self):
        for rec in self:
            rec.previous_so_log_data=None
            if rec.imei_no:
                get_data = self.env['field.service.monitoring.data'].sudo().search(
                    [('imei_no', '=', rec.imei_no)])
                rec.previous_so_log_data=get_data

    def months_to_days(self, months):
        days_in_month = 365.25 / 12
        return round(months * days_in_month)

    def day_between_datetime(self, date1, date2):

        if isinstance(date1, datetime):
            date1 = date1.date()
        if isinstance(date2, datetime):
            date2 = date2.date()

        if date2 > date1:
            return (date2 - date1).days
        else:
            return (date1 - date2).days

    @api.onchange('p_date')
    def _onchange_pop_date(self):
        domain = {}
        for rec in self:
            expired_warranty = self.env['warranty.status'].search([('name', '=ilike', 'Expired%'),('is_warranty', '=', False)])
            warranty_ids = self.env['warranty.status'].search([('is_warranty', '=', False)])
            warranty_days = self.months_to_days(rec.product_id.warranty)

            if rec.p_date and warranty_days>0:
                left_warranty_days = self.day_between_datetime(rec.p_date, rec.order_date)
                if left_warranty_days>warranty_days:
                    rec.warranty_status = expired_warranty.id
                    domain = {'warranty_status': [('id','in', warranty_ids.ids)]}

        return {'domain': domain}


    def action_confirm(self):
        for rec in self:
            if rec.service_type.is_onsite:
                rec.so_created_branch = rec.branch_name.id
                rec.item_receive_branch = rec.branch_name.id
                rec.product_receive_date =datetime.now()
                rec.state = 'confirm'
            else:
                handed_over_pickup = self.env['pickup.delivery.board'].search([('service_order', '=', rec.id), ('state', '=', 'handover_requested')],limit=1)
                if handed_over_pickup:
                    handed_over_pickup.state = 'delivered'

                result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_receive')
                warehouse_data = self.env['stock.warehouse'].search([
                    ('branch_id', '=', rec.branch_name.id),
                    ('company_id', '=', self.env.company.id),
                    ('is_returnable_warehouse', '=', True),
                    ('is_engineering_warehouse','=',False)
                ])
                in_out_picking_type = self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', warehouse_data[0].id),
                     ('code', 'in', ('incoming','outgoing'))])
                picking_type = self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', warehouse_data[0].id),
                     ('code', '=', 'incoming')],limit=1)
                picking = self.env['stock.picking'].search(
                    [('picking_type_id', 'in', in_out_picking_type.ids),
                     ('service_order_id', '=', rec.id),('state','=','done')],limit=1,order='id desc')
                stock_type_id = warehouse_data.stock_type
                # result['context'] = {'default_service_order_id': rec.ids,
                #                      'default_custom_operation_receive': True,
                #                      'default_picking_type_id': picking_type.id,
                #                      'default_partner_id': self.customer_id.id,
                #                      'default_smrt_btn_receive': True,
                #                      'default_location_dest_id': picking_type.default_location_dest_id.id,
                #                      'default_location_id': 4,
                #                      }
                # res = self.env.ref('usl_service_erp.view_picking_form_field_service_receive', False)
                # form_view = [(res and res.id or False, 'form')]
                # result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                #                                view != 'form']
                if not picking or picking.picking_type_id.code=='outgoing':
                    picking_in = self.env['stock.picking'].create({
                        'service_order_id': rec.ids,
                        'partner_id':rec.customer_id.id,
                        'custom_operation_receive':True,
                        'picking_type_id': picking_type.id,
                        'location_id': 4,
                        'location_dest_id': picking_type.default_location_dest_id.id,
                        'smrt_btn_receive':True,
                        'is_receive_from_so_page':True,
                        'destination_type':rec.repair_status1.id,
                        'operating_unit_id': rec.departments.id,
                        'stock_type_id': stock_type_id.id
                    })
                    lot = False
                    if rec.product_id.tracking == 'serial':
                        check_lot = self.env['stock.lot'].sudo().search(
                            [('name', '=', rec.imei_no), ('product_id', '=', rec.product_id.id),
                             ('company_id', '=', self.env.company.id)], limit=1)
                        if not check_lot:
                            lot = self.env['stock.lot'].create(
                                {'name': rec.imei_no, 'product_id': rec.product_id.id, 'company_id': self.env.company.id, })
                        else:
                            lot = check_lot

                    move = self.env['stock.move'].create({
                        'name':rec.product_id.name,
                        'order_ref': rec.customer_id.id,
                        'product_id': rec.product_id.id,
                        'product_uom_qty': 1,
                        'product_uom': rec.product_id.uom_id.id,
                        'picking_id': picking_in.id,
                        'location_id': 4,
                        'location_dest_id': picking_type.default_location_dest_id.id,
                        'so_reference':rec.ids[0],
                        'serial_no': lot.name if lot else rec.imei_no,
                    })
                    picking_in.action_confirm()

                    # stock_move_lines_record = self.env['stock.move.line'].create({
                    #     'move_id': move.id,
                    #     'product_id': rec.product_id.id,
                    #     'product_uom_id': rec.product_id.uom_id.id,
                    #     'location_id': 4,
                    #     'location_dest_id': picking_type.default_location_dest_id.id,
                    #     'quantity': 1,
                    #     'lot_id': lot.id,
                    # })
                    move_record = self.env['stock.move'].search([('picking_id', '=', picking_in.id)], limit=1)
                    if move_record and move_record.product_id.tracking == 'serial':
                        move_line_record = self.env['stock.move.line'].search([('picking_id','=',picking_in.id)],limit=1)
                        move_line_record.lot_id = lot.id

                    picking_in._action_done()
                monitoring_data = self.env['field.service.monitoring.data'].search([
                    ('so_number', '=', rec.id)
                ], limit=1)
                if not monitoring_data:
                    self.env['field.service.monitoring.data'].create({
                        'so_number': rec.id,
                        'retailer': rec.retail.id,
                        'imei_no': rec.imei_no,
                        'mobile': rec.phone,
                        'email': rec.email,
                        'cost_center': rec.branch_name.id,
                        'brand': rec.departments.id,
                        'product': rec.product_id.id,
                        'customer': rec.customer_id.id,
                        'warranty_status': rec.warranty_status.id,
                        'so_created_by': self.env.user.id,
                        'state': rec.state,
                        'so_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'service_order_date': rec.order_date,
                        'service_type': rec.service_type.id,
                        'repair_status': rec.repair_status1.id,
                        'item_receive_branch': rec.item_receive_branch.id,
                        'item_receive_status': rec.item_receive_status,
                        'warranty_expiry_date_p': rec.warranty_expiry_date_p,
                        'warranty_expiry_date_l': rec.warranty_expiry_date_l,
                        'delivery_date': rec.delivery_date,
                        'product_receive_date': rec.product_receive_date,
                    })
                rec.so_created_branch = rec.branch_name.id
                rec.receive_customer=True
                rec.item_receive_branch = rec.branch_name.id
                rec._send_sms('receive')
                rec.state='confirm'
            return True

    def _send_sms(self, source):
        sms_config = self.env['sms.conf'].search(
            [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
             ('company_id', '=', self.env.company.id)])
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = self.retail.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "
            message = sms_config.message_box_sms.format(
                so_number = self.order_no
            )
            formatted_url = api_url.format(mobile_number, message)
            try:
                response = requests.get(formatted_url)
                erp_send_status = 'ok'
                response_data = response.json()
                api_response = ''
                if response.status_code == 200:
                    api_response = response_data.get('success_message')
                elif response.status_code != 200:
                    api_response = response_data.get('error_message')
            except requests.RequestException as e:
                error_log = e

            self.env['so.sms.log'].create({
                'service_order_id': self.id,
                'source': source,
                'transaction': self.order_no,
                'customer_id': self.retail.id,
                'mobile': self.retail.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

        else:
            return

    def _tat(self):
        for rec in self:
            rec.tat1 = (date.today() - rec.order_date.date()).days

    def _get_user_branch(self):
        return self.env.user.branch_id.id

    def _so_approve(self):
        for rec in self:
            x = self.env['so.approval.config'].search([('user_branch', '=', rec.branch_name.id)])
            if self.env.user.id in x.user_name.ids:
                if rec.so_number.departments.id in self.env.user.operating_unit_ids.ids:
                    rec.so_approve = True
                else:
                    rec.so_approve = False
            else:
                rec.so_approve = False

    def set_line_number(self):
        sl_no = 0
        for line in self.symptoms_lines_ids:
            sl_no += 1
            line.sl_no = sl_no
        return sl_no

    def action_advance_payment(self):
        context = {
            'default_service_order_id': self.id,
            'default_ref': self.order_no,
            'default_partner_id': self.retail.id,
            'default_branch_id': self.branch_name.id
        }
        return {
            'name': 'Advance Payment',
            'type': 'ir.actions.act_window',
            'res_model': 'advance.payment.wizard',
            'view_mode': 'form',
            'context': context,
            'target': 'new',
            'domain': [],
            'views': [[False, 'form']],
        }


    @api.model
    def create(self, vals):
        # Set default values safely
        repair_status = self.env['repair.status'].sudo().search(
            [('active', '=', True), ('repair_status', '=', 'Initial')], limit=1
        )
        vals['repair_status1'] = repair_status.id if repair_status else False

        # Set current department from origin department
        vals['current_department'] = vals.get('origin_department')

        # Generate order number
        if vals.get('order_no', ('New')) == ('New'):
            x = datetime.now()
            s = str(x.year)[2:] + str(x.month).zfill(2) + str(x.day).zfill(2)
            s1 = str(self.env['ir.sequence'].next_by_code('field.service') or _('New'))
            s2 = s1[:2] + s + s1[2:]
            vals['order_no'] = s2

        # Validate symptoms lines
        if not vals.get('symptoms_lines_ids'):
            raise ValidationError("Service Order will not be created with blank symptoms line")

        # Validate addons lines (skip for onsite services)
        if not vals.get('addons_line_ids'):
            service_type_id = vals.get('service_type')
            is_onsite = False

            if service_type_id:
                service_type = self.env['service.type'].browse(service_type_id)
                if service_type:
                    is_onsite = getattr(service_type, 'is_onsite', False)

            if not is_onsite:
                raise ValidationError("Service Order will not be created with blank Addons")

        # Create the record
        res = super(FieldService, self).create(vals)

        # Safety checks before accessing related fields
        try:
            # Check warranty status safely
            if res.warranty_status and res.warranty_status.is_warranty:
                res.claim_tag = True
        except Exception:
            pass

        # Set line number if method exists
        try:
            if hasattr(res, 'set_line_number'):
                res.set_line_number()
        except Exception:
            pass

        # Create repair status log
        try:
            self.env['repair.status.log'].create({
                'service_id': res.id,
                'repair_status_id': res.repair_status1.id if res.repair_status1 else False,
                'department_id': res.departments.id if res.departments else False
            })
        except Exception:
            pass

        # Create monitoring report
        try:
            monitoring_report = self.env['field.service.monitoring.report'].create({'so_number': res.id})
            self.env['field.service.monitoring.report.lines'].create({
                'monitoring_report_id': monitoring_report.id,
                'so_number': res.id,
                'retailer': res.retail.id if res.retail else False,
                'imei_no': res.imei_no or '',
                'mobile': res.phone or '',
                'cost_center': res.branch_name.id if res.branch_name else False,
                'brand': res.departments.id if res.departments else False,
                'product': res.product_id.id if res.product_id else False,
                'customer': res.customer_id.id if res.customer_id else False,
                'warranty_status': res.warranty_status.id if res.warranty_status else False,
                'so_created_by': self.env.user.id,
                'state': res.state or 'draft',
                'so_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'service_order_date': res.order_date or False,
                'service_type': res.service_type.id if res.service_type else False,
                'repair_status': res.repair_status1.id if res.repair_status1 else False,
                'item_receive_branch': res.item_receive_branch.id if res.item_receive_branch else False,
                'item_receive_status': res.item_receive_status or '',
                'product_receive_date': res.product_receive_date or False,
            })
        except Exception as e:
            _logger.error(f"Failed to create monitoring report: {str(e)}")

        # Handle remark
        if res.remark:
            try:
                # soup = BeautifulSoup(res.remark)
                soup = BeautifulSoup(res.remark, features="lxml")
                text = soup.get_text().strip()
                if text:
                    remark1 = self.env['remarks.history'].create({'order_id': res.id})
                    self.env['remarks.lines'].create({
                        'remark_id': remark1.id,
                        'remarks': text,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Service Order'
                    })
            except Exception as e:
                _logger.error(f"Failed to process remark: {str(e)}")

        # Rehost attachments
        try:
            fields_to_process = []
            if 'pop_date_attachment_ids' in vals and vals.get('pop_date_attachment_ids'):
                fields_to_process.append('pop_date_attachment_ids')
            if 'warranty_void_attachment_ids' in vals and vals.get('warranty_void_attachment_ids'):
                fields_to_process.append('warranty_void_attachment_ids')
            if fields_to_process and hasattr(res, '_rehost_m2m_attachments_fields'):
                res._rehost_m2m_attachments_fields(fields_to_process)
        except Exception as e:
            _logger.error(f"Failed to rehost attachments: {str(e)}")

        return res
    # @api.model
    # def create(self, vals):
    #     vals['repair_status1']=self.env['repair.status'].sudo().search([('active','=',True),('repair_status','=','Initial')],limit=1).id
    #     # if not vals.get('current_department') and vals.get('department'):
    #     #     vals['current_department'] = vals['department']
    #     vals['current_department'] = vals['origin_department']
    #     if vals.get('order_no', ('New')) == ('New'):
    #         x = datetime.now()
    #         s = str(x.year)[2:] + str(x.month) + str(x.day)
    #         s1 = str(self.env['ir.sequence'].next_by_code('field.service') or _('New'))
    #         s2 = s1[:2] + s + s1[2:]
    #
    #         vals['order_no'] = s2
    #         if vals.get('symptoms_lines_ids') != []:
    #             if not vals.get('addons_line_ids'):
    #                 # Check if it's an onsite service
    #                 service_type_id = vals.get('service_type')
    #                 is_onsite = False
    #
    #                 if service_type_id:
    #                     service_type = self.env['service.type'].browse(service_type_id)
    #                     if service_type:
    #                         is_onsite = getattr(service_type, 'is_onsite', False)
    #
    #                 if not is_onsite:
    #                     raise ValidationError("Service Order will not be created with blank Addons")
    #                 res = super(FieldService, self).create(vals)
    #                 if res.warranty_status.is_warranty == True:
    #                     res.claim_tag = True
    #                 res.set_line_number()
    #                 # self.env['assign.engineer.details'].create({'order_id': res.id})
    #                 # Section Create Monitoring Report Data Start
    #                 self.env['repair.status.log'].create({
    #                     'service_id':res.id,
    #                     'repair_status_id':res.repair_status1.id,
    #                     'department_id':res.departments.id
    #                 })
    #                 # self.env['field.service.monitoring.data'].create({
    #                 #     'so_number': res.id,
    #                 #     'retailer': res.retail.id,
    #                 #     'imei_no': res.imei_no,
    #                 #     'mobile': res.phone,
    #                 #     'cost_center': res.branch_name.id,
    #                 #     'brand': res.departments.id,
    #                 #     'product': res.product_id.id,
    #                 #     'customer': res.customer_id.id,
    #                 #     'warranty_status': res.warranty_status.id,
    #                 #     'so_created_by': self.env.user.id,
    #                 #     'state': res.state,
    #                 #     'so_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    #                 #     'service_order_date': res.order_date,
    #                 #     'service_type': res.service_type.id,
    #                 #     'repair_status': res.repair_status1.id,
    #                 #     'item_receive_branch': res.item_receive_branch.id,
    #                 #     'item_receive_status': res.item_receive_status,
    #                 #     'warranty_expiry_date_p': res.warranty_expiry_date_p,
    #                 #     'warranty_expiry_date_l': res.warranty_expiry_date_l,
    #                 #     'delivery_date': res.delivery_date,
    #                 #     'product_receive_date': res.product_receive_date,
    #                 # })
    #                 # Section Create Monitoring Report Data End
    #
    #                 # Section Create Monitoring Report  Start
    #                 monitoring_report = self.env['field.service.monitoring.report'].create({'so_number': res.id})
    #                 self.env['field.service.monitoring.report.lines'].create({
    #                     'monitoring_report_id': monitoring_report.id,
    #                     'so_number': res.id,
    #                     'retailer': res.retail.id,
    #                     'imei_no': res.imei_no,
    #                     'mobile': res.phone,
    #                     'cost_center': res.branch_name.id,
    #                     'brand': res.departments.id,
    #                     'product': res.product_id.id,
    #                     'customer': res.customer_id.id,
    #                     'warranty_status': res.warranty_status.id,
    #                     'so_created_by': self.env.user.id,
    #                     'state': res.state,
    #                     'so_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    #                     'service_order_date': res.order_date,
    #                     'service_type': res.service_type.id,
    #                     'repair_status': res.repair_status1.id,
    #                     'item_receive_branch': res.item_receive_branch.id,
    #                     'item_receive_status': res.item_receive_status,
    #                     'product_receive_date': res.product_receive_date,
    #                 })
    #                 # Section Create Monitoring Report  End
    #                 if res.remark:
    #                     soup = BeautifulSoup(res.remark)
    #                     if soup.get_text() != '':
    #                         remark1 = self.env['remarks.history'].create({'order_id': res.id})
    #                         self.env['remarks.lines'].create({'remark_id': remark1.id,
    #                                                           'remarks': soup.get_text(),
    #                                                           'remarked_by': self.env.user.id,
    #                                                           'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    #                                                           'remarked_place': 'Service Order'})
    #                 # Rehost attachments after record exists so they are readable to intended users
    #                 try:
    #                     fields_to_process = []
    #                     if 'pop_date_attachment_ids' in vals:
    #                         fields_to_process.append('pop_date_attachment_ids')
    #                     if 'warranty_void_attachment_ids' in vals:
    #                         fields_to_process.append('warranty_void_attachment_ids')
    #                     if fields_to_process:
    #                         res._rehost_m2m_attachments_fields(fields_to_process)
    #                 except Exception:
    #                     # Never block creation for attachment rehosting issues
    #                     pass
    #                 return res
    #         else:
    #             raise ValidationError("Service Order will not be created with blank symptoms line")
    #         # Note: Legacy placeholder code removed in favor of robust rehosting above

    # @api.onchange("imei_no")
    # def _onchange_imei_number(self):
    #     for rec in self:
    #         if rec.imei_no:
    #             p = rec.env['field.service.data'].search([('serial_no', '=', rec.imei_no)])
    #             if p:
    #                 user = rec.env['res.users'].browse(rec._context.get('uid'))
    #                 imei_number = rec.env['field.service.data'].search([('serial_no', '=', rec.imei_no)])
    #                 # self.serial_no = self.order_id.imei_no.serial_no
    #                 rec.product_id = imei_number.product_id
    #                 rec.customer_id = imei_number.customer_id
    #                 rec.warranty_status = imei_number.warranty_status
    #                 rec.invoice = imei_number.invoice
    #                 rec.warranty_expiry_date_l = imei_number.warranty_expiry_date_l
    #                 rec.warranty_expiry_date_p = imei_number.warranty_expiry_date_p
    #                 rec.branch_name = user.branch_id
    #                 rec.current_branch = user.branch_id
    #                 rec.p_date = imei_number.p_date
    #
    #             else:
    #                 raise UserError(_("Serial number invalid"))
    @api.onchange("imei_no")
    def _onchange_imei_number(self):
        vals = {}
        for rec in self:
            if rec.imei_no:
                transection_id = self.env['transection.type'].search([('name', '=like', 'Closed/Delivered%')])
                repair_status_id = self.env['repair.status'].search([('repair_status', '=like', 'Closed/Delivered%'),('transection_type', '=', transection_id.id)])

                # Re-receive if repair status is cancell/Delivered [Return to customer]
                transection_id1 = self.env['transection.type'].search([('name', '=like', 'Cancelled/Delivered%')])
                repair_status_id1 = self.env['repair.status'].search(
                    [('repair_status', '=like', 'Canceled/Delivered%'), ('transection_type', '=', transection_id1.id)])
                onsite_transection = self.env['transection.type'].search([('name', '=like', 'Onsite Support Complete%')])
                onsite_repair_status = self.env['repair.status'].search(
                    [('repair_status', '=like', 'Onsite Support Complete%'), ('transection_type', '=', onsite_transection.id)])
                exist_so_ids = self.search([('imei_no', 'ilike', rec.imei_no)])
                if exist_so_ids:
                    for so_id in exist_so_ids:
                        if so_id.repair_status1.id in (repair_status_id.id, repair_status_id1.id,onsite_repair_status.id):
                            picking_id = self.env['stock.picking'].search([
                                ('service_ids', 'in', so_id.ids),
                                ('picking_delivery', '=', True),
                                ('state', '=', 'done'),
                                ('origin', 'not ilike', 'Return of%')
                            ], order='id DESC')
                            check_days = self.check_date_between(so_id)
                            # if picking_id[0]:
                            if picking_id:
                                if check_days:
                                    vals.update({
                                        'departments': so_id.departments.id,
                                        'service_type': so_id.service_type.id,
                                        'communication_media': so_id.communication_media.id,
                                        'p_delivery_date': so_id.p_delivery_date,
                                        'retail': so_id.retail.id,
                                    })
                                    rec.write({
                                        'reclaim_count': (so_id.reclaim_count + 1),
                                        'is_re_claimed': True,
                                        'message': f"There already exists service order {', '.join(so.order_no for so in exist_so_ids)}. Do you want to Reclaim it?",
                                        'reclaimed_so': f"{', '.join(so.order_no for so in exist_so_ids)}"
                                    })
                                else:
                                    rec.write({
                                        'is_re_claimed': True,
                                        'message': f"Your claim date is already expire. Do you want to renew it?",
                                    })


                        else:
                            raise ValidationError(f"Your given {so_id.imei_no} is not delivered yet")
                if rec.env['field.service.data'].search([('serial_no', '=', rec.imei_no)]):
                    imei_number = rec.env['field.service.data'].search([('serial_no', '=', rec.imei_no)])
                    vals.update({
                        'product_id': imei_number.product_id,
                        'customer_id': imei_number.customer_id,
                        'warranty_status': imei_number.warranty_status,
                        'invoice': imei_number.invoice,
                        'warranty_expiry_date_l': imei_number.warranty_expiry_date_l,
                        'warranty_expiry_date_p': imei_number.warranty_expiry_date_p,
                        'current_branch': self.env.user.branch_id.id,
                        'p_date': imei_number.p_date
                    })

                # if not self.imei_no:
                #     raise exceptions.UserError("No IMEI numbers provided.")
                # url = 'http://172.17.15.122:8053/api/get_invoice_by_serial'
                # try:
                #     api_response = requests.get(url, params={'serial_number': self.imei_no})
                #     data = api_response.json()
                #     if data['status']=="success":
                #         self.product_id = data['product_id']
                #         self.customer_id = data['customer_id']
                #         self.invoice = data['invoice_id']
                #         # vals.update({
                #         #     'product_id': data['product_id'],
                #             # 'customer_id': data['customer_id'],
                #             # 'warranty_status': imei_number.warranty_status,
                #             # 'invoice': data['invoice_id'],
                #             # 'warranty_expiry_date_l': imei_number.warranty_expiry_date_l,
                #             # 'warranty_expiry_date_p': imei_number.warranty_expiry_date_p,
                #             # 'current_branch': self.env.user.branch_id.id,
                #             # 'p_date': imei_number.p_date
                #         # })
                # except Exception as e:
                #         print(e)
                #         return False
        self.update(vals)
                # else:
                #     raise UserError(_("Serial number invalid"))
    def check_date_between(self, so_id=False):
        today = datetime.today()
        temp = 0
        if so_id.delivery_date:
            date_done = fields.Datetime.from_string(so_id.delivery_date)
            temp = (today - date_done).days

        if temp <= so_id.service_type.reclaim_days:
            return True
        else:
            return False

    def write(self, vals):
        # Guard to skip rehosting when we are only syncing the M2M after copying
        skip_rehost = bool(self.env.context.get('skip_attachment_rehost'))

        # Ensure vals is a dictionary
        if not isinstance(vals, dict):
            vals = dict(vals)  # Convert tuple to dict if necessary

        if vals.get('repair_status1'):
            if self.env['repair.status'].search([('id', '=', vals.get('repair_status1'))]).is_transfer == False:
                vals.update({'is_transferable': False})
            picking = self.env['stock.picking'].search(
                [('service_order_id', '=', self.id), ('active_picking', '=', True)])
            if self.env['repair.status'].search([('id', '=', vals.get(
                    'repair_status1'))]).transection_type.name == 'Under Diagnosis' and self.repair_status1.transection_type.name == "QA Return":
                if not picking or picking.state != 'done':
                    raise ValidationError("So Transfer is not received ")
            if self.repair_status1.id == self.get_repair_status_info("Ready to Deliver"):
                if not picking or picking.state != 'done':
                    raise ValidationError("So Transfer is not received ")

            ready_for_qc_id = self.get_repair_status_info('ready for qc')[0]
            if vals.get('repair_status1') == ready_for_qc_id:
                if not self.env.context.get('skip_qa_create'):
                    for order in self:
                        # Only create QA on first transition to Ready For QC, not on repeated sync writes.
                        if order.repair_status1.id == ready_for_qc_id:
                            continue

                        diagnosis_repair_lines = self.env['diagnosis.repair.lines'].sudo().search([
                            ('diagnosis_status', 'in', ('complete', 'not_possible', 'product_not_available')),
                            ('diagnosis_repair.order_id', '=', order.id),
                        ])

                        diagnosis_repair_line_ids = self.env['diagnosis.repair.lines']
                        for line in diagnosis_repair_lines:
                            existing_qa_line = self.env['quality.assurance.details.lines'].search([
                                ('diagnosis_repair_lines_id', '=', line.id),
                                ('qa_status', '!=', 'qa_return'),
                            ], limit=1)
                            if existing_qa_line:
                                continue
                            diagnosis_repair_line_ids |= line

                        if not diagnosis_repair_line_ids:
                            continue

                        item_consumption_line_ids = self.env['so.item.consumption'].sudo().search(
                            [('so_id', '=', order.id)])
                        qa_lines = []
                        repair_lines = []
                        consumption_lines = []
                        qa_details_lines = self.env['quality.assurance']

                        for consu in item_consumption_line_ids:
                            consumption_lines.append((0, 0, {
                                'consumption_line_id': consu.id,
                            }))

                        for diagnosis in diagnosis_repair_line_ids:
                            qa_lines.append((0, 0, {
                                'qa_status': 'pending',
                                'diagnosis_repair_lines_id': diagnosis.id,
                                'diagnosis_repair_id': diagnosis.diagnosis_repair.id,
                            }))
                            repair_lines.append((0, 0, {
                                'diagnosis_repair_id': diagnosis.diagnosis_repair.id,
                                'diagnosis_repair_lines_id': diagnosis.id,
                            }))
                            qa_details_lines |= self.env['quality.assurance.details.lines'].sudo().search([
                                ('order_id', '=', order.id),
                                ('qa_status', '!=', 'qa_return'),
                                ('symptoms', '=', diagnosis.symptoms.id),
                            ]).mapped('quality_assurance_id')

                        has_qa_return = False
                        if picking and picking.diagnosis_id:
                            returned_lines = self.env['diagnosis.repair.lines'].search([
                                ('diagnosis_repair', '=', picking.diagnosis_id.id),
                            ])
                            has_qa_return = any(line.qa_status == 'qa_return' for line in returned_lines)

                        existing_open_qa = self.env['quality.assurance'].search([
                            ('order_id', '=', order.id),
                            ('qa_completion', '=', False),
                        ], limit=1)

                        allow_new_qa = (
                            order.reopen_state == 'reopen'
                            or has_qa_return
                            or not qa_details_lines
                        )
                        if existing_open_qa and order.reopen_state != 'reopen' and not has_qa_return:
                            allow_new_qa = False

                        if qa_lines and allow_new_qa:
                            self.env['quality.assurance'].create({
                                'order_id': order.id,
                                'phone': order.phone,
                                'priority': order.priority,
                                'priority_lavel_duration': order.priority_lavel_duration,
                                'warranty_status': order.warranty_status.id,
                                'repair_status_id': vals.get('repair_status1'),
                                'diagnosis_repair': diagnosis_repair_line_ids[0].diagnosis_repair.id,
                                'symptoms_lines_ids': order.symptoms_lines_ids.ids,
                                'repair_details_ids': repair_lines,
                                'consumption_details_ids': consumption_lines,
                                'qa_details_ids': qa_lines,
                            })
            else:
                self.internal_dept_transfer = False
                self.env['stock.picking'].sudo().search(
                    [('service_order_id', '=', self.id), ('active_picking', '=', True)]).active_picking = False

        self.set_line_number()

        # Call the super write method
        res = super(FieldService, self).write(vals)

        # After write, ensure newly set attachments are rehosted to this record
        if not skip_rehost:
            try:
                fields_to_process = []
                if 'pop_date_attachment_ids' in vals:
                    fields_to_process.append('pop_date_attachment_ids')
                if 'warranty_void_attachment_ids' in vals:
                    fields_to_process.append('warranty_void_attachment_ids')
                if fields_to_process:
                    for record in self:
                        record._rehost_m2m_attachments_fields(fields_to_process)
            except Exception:
                # Do not fail core write due to attachment rehosting
                pass

        # Section Write Monitoring Report Data Start
        for res_rec in self:
            fs_monitoring_line = self.env['field.service.monitoring.data'].search(
                [('so_number', '=', res_rec.id)])
            if fs_monitoring_line:
                if 'repair_status1' in vals.keys() and fs_monitoring_line.repair_status != vals['repair_status1']:
                    fs_monitoring_line.repair_status = vals['repair_status1']
                elif 'item_receive_status' in vals.keys() and fs_monitoring_line.item_receive_status != vals[
                    'item_receive_status']:
                    fs_monitoring_line.item_receive_status = vals['item_receive_status']
                elif 'product_receive_date' in vals.keys() and fs_monitoring_line.product_receive_date != vals[
                    'product_receive_date']:
                    fs_monitoring_line.product_receive_date = vals['product_receive_date']
                elif 'state' in vals.keys() and fs_monitoring_line.state != vals['state']:
                    fs_monitoring_line.state = vals['state']

            try:
                if 'remark' in vals and vals['remark']:
                    remarks = self.env['remarks.history'].search([('order_id', '=', res_rec.id)])
                    if res_rec.is_bulk_service_order:
                        if not remarks.remarks_lines_ids:
                            self.env['remarks.lines'].create({'remark_id': remarks.id,
                                                              'remarks': str(res_rec.remark)[3:-4],
                                                              'remarked_by': res_rec.env.user.id,
                                                              'remarked_date': date.today(),
                                                              'remarked_place': 'Bulk Service Order', })
                    elif not remarks.id:
                        remark1 = self.env['remarks.history'].create({'order_id': res_rec.id})
                        self.env['remarks.lines'].create({'remark_id': remark1.id,
                                                          'remarks': str(res_rec.remark)[3:-4],
                                                          'remarked_by': res_rec.env.user.id,
                                                          'remarked_date': date.today(),
                                                          'remarked_place': 'Service Order', })
                    else:
                        # soup = BeautifulSoup(res_rec.remark)
                        soup = BeautifulSoup(res.remark, features="lxml")
                        vals_line = (0, 0, {
                            'remarks': soup.get_text(),
                            'remark_id': remarks.id,
                            'remarked_by': self.env.user.id,
                            'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'remarked_place': 'Service Order',
                        })
                        remarks.remarks_lines_ids = vals_line
            except:
                pass

        return res

    # def write(self, vals):
    #     # Guard to skip rehosting when we are only syncing the M2M after copying
    #     skip_rehost = bool(self.env.context.get('skip_attachment_rehost'))
    #     if vals.get('repair_status1'):
    #         if self.env['repair.status'].search([('id', '=', vals.get('repair_status1'))]).is_transfer == False:
    #             vals.update({'is_transferable': False})
    #         picking = self.env['stock.picking'].search(
    #             [('service_order_id', '=', self.id), ('active_picking', '=', True)])
    #         if self.env['repair.status'].search([('id', '=', vals.get(
    #                 'repair_status1'))]).transection_type.name == 'Under Diagnosis' and self.repair_status1.transection_type.name == "QA Return":
    #             if not picking or picking.state != 'done':
    #                 raise ValidationError("So Transfer is not received ")
    #         if self.repair_status1.id == self.get_repair_status_info("Ready to Deliver"):
    #             if not picking or picking.state != 'done':
    #                 raise ValidationError("So Transfer is not received ")
    #
    #         if vals.get('repair_status1') == self.get_repair_status_info('ready for qc')[0]:
    #             diagnosis_repair_lines = self.env['diagnosis.repair.lines'].sudo().search([
    #                 ('diagnosis_status', 'in', ('complete', 'not_possible', 'product_not_available')),
    #                 ('diagnosis_repair.order_id', '=', self.id)
    #             ])
    #
    #             diagnosis_repair_line_ids = []
    #             for line in diagnosis_repair_lines:
    #                 qa_line = self.env['quality.assurance.details.lines'].search([
    #                     ('diagnosis_repair_lines_id', '=', line.id)
    #                 ], limit=1)
    #
    #                 # Comment below condition for create quality assurance
    #                 # if qa_line.qa_status != 'qa_return':
    #                 diagnosis_repair_line_ids.append(self.env['diagnosis.repair.lines'].sudo().search([
    #                 ('id', '=', line.id)
    #             ]))
    #             # d=diagnosis_repair_line_ids[0].diagnosis_repair.repair_status_id
    #             item_consumption_line_ids = self.env['so.item.consumption'].sudo().search(
    #                 [('so_id', '=', self.id)])
    #             qa_lines = []
    #             repair_lines = []
    #             consumption_lines = []
    #             qa_details_lines = self.env['quality.assurance']
    #             for consu in item_consumption_line_ids:
    #                 values = {
    #                     'consumption_line_id': consu.id
    #                 }
    #                 consumption_lines.append((0, 0, values))
    #
    #             for diagnosis in diagnosis_repair_line_ids:
    #                 values = {
    #                     'qa_status': 'pending',
    #                     'diagnosis_repair_lines_id': diagnosis.id,
    #                     'diagnosis_repair_id': diagnosis.diagnosis_repair.id,
    #                 }
    #                 values1 = {
    #                     'diagnosis_repair_id': diagnosis.diagnosis_repair.id,
    #                     'diagnosis_repair_lines_id': diagnosis.id
    #                 }
    #
    #                 qa_lines.append((0, 0, values))
    #                 repair_lines.append((0, 0, values1))
    #                 qa_details_lines |= self.env['quality.assurance.details.lines'].sudo().search([
    #                     ('order_id', '=', self.id),
    #                     ('qa_status', '!=', 'qa_return'),
    #                     ('symptoms', '=', diagnosis.symptoms.id)
    #                 ]).mapped('quality_assurance_id')
    #             # Comment below condition for create quality assurance
    #             diagnosis_repair_lines = self.env['diagnosis.repair.lines'].search([('diagnosis_repair', '=', picking.diagnosis_id.id)])
    #             # if qa_lines and (not qa_details_lines or self.reopen_state == 'reopen' or diagnosis_repair_lines.qa_status == 'qa_return'):
    #             has_qa_return = any(line.qa_status == 'qa_return' for line in diagnosis_repair_lines)
    #             if qa_lines and (not qa_details_lines or self.reopen_state == 'reopen' or has_qa_return):
    #                 # self.qa = False
    #                 # if not self.env['quality.assurance'].sudo().search(
    #                 #         [('id','in',qa_details_lines)]):
    #                 quality_assurance = self.env['quality.assurance'].create({
    #                     'order_id': self.id,
    #                     'phone': self.phone,
    #                     'priority': self.priority,
    #                     'priority_lavel_duration': self.priority_lavel_duration,
    #                     'warranty_status': self.warranty_status.id,
    #                     'repair_status_id': vals.get('repair_status1'),
    #                     'diagnosis_repair': diagnosis_repair_line_ids[0].diagnosis_repair.id,
    #                     # 'item_consumption_id':self.env['item.consumption'].sudo().search([('order_id','=',res.order_id.id)]),
    #                     'symptoms_lines_ids': self.symptoms_lines_ids.ids,
    #                     'repair_details_ids': repair_lines,
    #                     'consumption_details_ids': consumption_lines,
    #                     'qa_details_ids': qa_lines,
    #
    #                 })
    #         else:
    #             self.internal_dept_transfer=False
    #             #if self.repair_status1 in self.get_repair_status_info('ready for qc','qa return','ready to deliver') and vals['repair_status1'] not in self.get_repair_status_info('ready for qc','qa return','ready to deliver'):
    #             self.env['stock.picking'].sudo().search([('service_order_id','=',self.id),('active_picking', '=', True)]).active_picking = False
    #     self.set_line_number()
    #
    #     # After write, ensure newly set attachments are rehosted to this record
    #     res = True
    #     try:
    #         res = super(FieldService, self).write({})  # no-op to satisfy method contract
    #     except Exception:
    #         pass
    #     if not skip_rehost:
    #         try:
    #             fields_to_process = []
    #             if 'pop_date_attachment_ids' in vals:
    #                 fields_to_process.append('pop_date_attachment_ids')
    #             if 'warranty_void_attachment_ids' in vals:
    #                 fields_to_process.append('warranty_void_attachment_ids')
    #             if fields_to_process:
    #                 for record in self:
    #                     record._rehost_m2m_attachments_fields(fields_to_process)
    #         except Exception:
    #             # Do not fail core write due to attachment rehosting
    #             pass
    #
    #     # Section Write Monitoring Report Data Start
    #     for res in self:
    #         fs_monitoring_line = self.env['field.service.monitoring.data'].search(
    #             [('so_number', '=', res.id)])
    #         if fs_monitoring_line:
    #             if 'repair_status1' in vals.keys() and fs_monitoring_line.repair_status != vals['repair_status1']:
    #                 fs_monitoring_line.repair_status = vals['repair_status1']
    #             # elif 'item_receive_branch' in vals.keys() and fs_monitoring_line.item_receive_branch != vals[
    #             #     'item_receive_branch']:
    #             #     fs_monitoring_line.item_receive_branch = vals['item_receive_branch']
    #             elif 'item_receive_status' in vals.keys() and fs_monitoring_line.item_receive_status != vals[
    #                 'item_receive_status']:
    #                 fs_monitoring_line.item_receive_status = vals['item_receive_status']
    #             elif 'product_receive_date' in vals.keys() and fs_monitoring_line.product_receive_date != vals[
    #                 'product_receive_date']:
    #                 fs_monitoring_line.product_receive_date = vals['product_receive_date']
    #             elif 'state' in vals.keys() and fs_monitoring_line.state != vals['state']:
    #                 fs_monitoring_line.state = vals['state']
    #         # Section Write Monitoring Report Data End
    #
    #         # # Section Write Monitoring Report  Start
    #         # monitoring_report = self.env['field.service.monitoring.report'].search(
    #         #     [('so_number', '=', self.id)])
    #         # if not monitoring_report.id:
    #         #     monitoring_report = self.env['field.service.monitoring.report'].create(
    #         #         {'so_number': self.id})
    #         #     self.env['field.service.monitoring.report.lines'].create({
    #         #         'monitoring_report_id': monitoring_report.id,
    #         #         'state': vals['state'],
    #         #         'so_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    #         #         'repair_status': vals['repair_status1'],
    #         #         'item_receive_branch': res.item_receive_branch.id,
    #         #         'item_receive_status': res.item_receive_status,
    #         #         'product_receive_date': res.product_receive_date,
    #         #
    #         #     })
    #         # else:
    #         #     val = []
    #         #     vals = (0, 0, {
    #         #         'monitoring_report_id': monitoring_report.id,
    #         #         'state': vals['state'],
    #         #         'item_receive_branch': vals['item_receive_branch'],
    #         #         'item_receive_status': vals['item_receive_status'],
    #         #         'product_receive_date': vals['product_receive_date'],
    #         #     })
    #         #     val.append(vals)
    #         #     monitoring_report.monitoring_report_lines_ids = val
    #         # # Section Write Monitoring Report Data End
    #
    #         try:
    #             if vals['remark']:
    #
    #                 remarks = self.env['remarks.history'].search([('order_id', '=', res.id)])
    #                 if res.is_bulk_service_order:
    #                     if not remarks.remarks_lines_ids:
    #                         self.env['remarks.lines'].create({'remark_id': remarks.id,
    #                                                           'remarks': str(res.remark)[3:-4],
    #                                                           'remarked_by': res.env.user.id,
    #                                                           'remarked_date': date.today(),
    #                                                           'remarked_place': 'Bulk Service Order', })
    #                 elif not remarks.id:
    #                     remark1 = self.env['remarks.history'].create({'order_id': res.id})
    #                     self.env['remarks.lines'].create({'remark_id': remark1.id,
    #                                                       'remarks': str(res.remark)[3:-4],
    #                                                       'remark_id': remarks.id,
    #                                                       'remarked_by': res.env.user.id,
    #                                                       'remarked_date': date.today(),
    #                                                       'remarked_place': 'Service Order', })
    #                 else:
    #                     value = []
    #                     soup = BeautifulSoup(res.remark)
    #                     vals = (0, 0, {
    #                         'remarks': soup.get_text(),
    #                         'remark_id': remarks.id,
    #                         'remarked_by': self.env.user.id,
    #                         'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    #                         'remarked_place': 'Service Order',
    #                     })
    #                     value.append(vals)
    #                     remarks.remarks_lines_ids = value
    #             return super(FieldService, self).write(vals)
    #         except:
    #             return super(FieldService, self).write(vals)

    def action_invoice(self):
        line = []
        for rec in self:
            if rec.branch_name.id != self.env.user.branch_id.id:
                raise UserError(_('Service Order "%s" does not belong to your branch.') % rec.display_name)
            # for so in rec:
            dr = self.env['diagnosis.repair'].sudo().search([('order_id', '=', rec.id)])
            # Get service_charge values from diagnosis.repair.lines
            service_charge_values = dr.diagnosis_repair_lines_ids.mapped('service_charge')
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

            sts = self.env['service.type.setup'].search([('so_service_type', '=', rec.service_type.id)])
            for pr in sts.service_item:
                line.append((0, 0, {
                    'product_id': pr.id,
                    # Force service income head (so draft journal items also show it)
                    'account_id': income_service.id,
                    'price_unit': total_service_charge,
                    'quantity': 1,
                }))
            for i in dr.add_part_line:
                if i.consume_qty != 0:
                    if rec.warranty_status.is_warranty == False and (i.st_state is None or i.st_state !='cancel'):
                        price_unit = 0
                        tax_ids = 0
                        if i.stock_type == 'warranty' and i.st_state == 'approved':
                            price_unit = i.unit_price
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
                    elif rec.warranty_status.is_warranty == True:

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
        state_id = self.env['payment.approval.configuration.line'].sudo().search([
            ('branch_id', '=', self.env.user.branch_id.id), ('model_id.model', '=', 'account.move'),
             ('company_id', '=', self.env.company.id), ('parent_state', '=', 'locked'), ('type', '=', 'out_invoice'), ('is_initial', '=', True)
        ])
        # Determine the operating unit to use
        # Check if user has access to the service order's department
        user_operating_units = self.env.user.operating_unit_ids
        operating_unit_id = False
        
        if self.departments and self.departments.id in user_operating_units.ids:
            # User has access to the service order's department
            operating_unit_id = self.departments.id
        elif user_operating_units:
            # Use the first available operating unit for the user
            operating_unit_id = user_operating_units[0].id
        # If no operating unit is available, leave it as False (will be handled by security rules)
        
        move_create = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'service_invoice_flag': True,
            'invoice_date': fields.Date.today(),
            'partner_id': self.retail.id,
            'branch_id': self.branch_name.id,
            'service_type': self.service_type.id,
            'state_id': state_id.id,
            'so_number': self.id,
            'invoice_line_ids': line,
            'operating_unit_id': operating_unit_id,
            'journal_id': self.env['account.journal'].search([('code', '=', 'INV')]).id
        })
        # if move_create:
        #     move_create._onchange_partner_id()
        #     move_create.btn_submit()
        #     move_create.action_post()
        #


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
            'domain': [('id', '=', move_create.id)],

        }

    def action_create_reclaimed(self):
        for rec in self:
            if rec.order_no:
                if rec.is_re_claimed:
                    rec.is_re_claimed = False
                    rec.is_create_reclaimed = True

    def action_cancel_reclaimed(self):
        for rec in self:
            if rec.is_re_claimed:
                rec.is_re_claimed = False
                rec.is_create_reclaimed = False

    def actions_delivery(self):
        result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.field_service_delivery_action')
        for rec in self:
            inv = self.env['account.move'].search([('so_number', '=', rec.id)])
            # if rec.all_readonly:
            #     raise ValidationError('You can not access it')

            # del_status = self.env['repair.status'].search([('is_delivery', '=', True)])
            # if not any(status in del_status for status in rec.repair_status1):
            #     raise UserError(_('The SO "%s" is not Ready for Delivery.') % rec.order_no)

            if rec.warranty_status.is_warranty == False and not inv and not rec.skip_bill:
                raise UserError(_('This SO "%s" is Non-Warranty Status, Please Invoice first for Delivery.')% rec.order_no)
            # invoice_status = self.env['warranty.status'].search([('is_delivery', '=', True)])


            delivery = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                 ('code', '=', 'outgoing')],limit=1)

            query = """select stock_picking_id from stock_picking_rel where field_service_id={}""".format(
                rec.id)
            self._cr.execute(query=query)
            get_relevant_picking = self._cr.fetchall()
            relevant_picking = []
            if get_relevant_picking:
                for res in get_relevant_picking:
                    relevant_picking.append(res[0])
            vals = {}
            picking = self.env['stock.picking'].search([
                    ('picking_type_code', '=', 'outgoing'),
                    ('name', '=like', 'SOD%'),
                    ('service_ids', 'in', rec.ids)

                ])
# ----------- To show reopen pickings ----------------
            delivery_ids = self.env['stock.picking'].search([
                ('service_ids', 'in', self.ids),
                ('picking_delivery', '=', True),
                ('name', '=ilike', 'SOD%'),
                ('state', '=', 'done')
            ])
            delivery_picking_return_ids = []
            for delivery_id in delivery_ids:
                delivery_picking_return_ids += self.env['stock.picking'].search([
                    ('return_id', '=', delivery_id.id)
                ]).ids
#          ----------------------------------
            picking_reopen_id = self.env['stock.picking'].search([
                    ('picking_type_code', '=', 'incoming'),
                    ('name', '=like', 'SOD%'),
                    ('service_ids', 'in', rec.ids),
                    ('reopen_so_delivery', '=', True)
                ])
            if picking and not picking_reopen_id:
                    result['domain'] = [('id', 'in', picking.ids + delivery_picking_return_ids)]
            elif picking and picking_reopen_id:
                # if rec.reopen_times == len(picking_reopen_id.ids):
                pickings = picking.ids + picking_reopen_id.ids + delivery_picking_return_ids
                result['domain'] = [('id', 'in', pickings)]
            # else: # To delivery for reopen so
                vals = {'default_hide_picking_type': True,
                        'default_picking_type_id': delivery.id,
                                     'default_partner_id': rec.retail.id,
                                     'default_service_ids': rec.ids,
                                     'default_is_create': True,
                                     'default_reopen_so_delivery': True,
                                     'default_barcode': rec.order_no,
                                     'default_delivery_btn_flg': True,
                                     'default_picking_delivery': True,
                                     # 'default_item_consumption_log_ids':val_list
                                    'default_destination_type': rec.repair_status1.id,
                                    'default_branch_id':rec.branch_name.id,
                                    # 'default_picking_type_id': delivery.id,
                                    'default_is_from_service': True,

                        }
                if rec.repair_status1.repair_status == 'Ready To Deliver':
                    picking_reopen_id.reopen_so_delivery = False
            else:
                # consumed_ids = self.env['so.item.consumption'].search(
                #     [('so_id', '=', self.id), ('consumed_status', '=', 'consumed')])
                # val_list = []
                # if consumed_ids:
                #     for consu in consumed_ids:
                #         vals = {
                #             'order_id': consu.so_id.id,
                #             'part': consu.part_line_id.part_id.id,
                #             'qty': int(consu.consume_quantity),
                #             'so_item_consumption_id': consu.id,
                #
                #             'good_ct_serial_no': consu.allocated_lot.ids[
                #                 0] if consu.allocated_lot.ids else False,
                #             'bad_ct_serial_no': consu.part_line_id.defective_sno
                #         }
                #         val_list.append((0, 0, vals))
                picking_type_id = False
                returnable_warehouse = self.env['stock.warehouse'].search([('is_returnable_warehouse','=',True),('branch_id','=',rec.branch_name.id)], limit=1)
                if returnable_warehouse:
                    picking_type_id = self.env['stock.picking.type'].search([('code','=','outgoing'),('warehouse_id','=', returnable_warehouse.id)],limit=1)
                vals = {'default_hide_picking_type': True,
                                     'default_partner_id': rec.retail.id,
                                     'default_service_ids': rec.ids,
                                     'default_is_create': True,
                                     'default_barcode':rec.order_no,
                                     'default_delivery_btn_flg':True,
                                     'default_picking_delivery': True,
                                     #'default_item_consumption_log_ids':val_list
                                    'default_destination_type': rec.repair_status1.id,
                                    'default_branch_id': rec.branch_name.id,
                                    # 'default_picking_type_id':delivery.ids,
                                    'default_picking_type_id':picking_type_id.id if picking_type_id else False,
                                    'default_is_from_service':True,
                        }

            if vals:
                res = self.env.ref('usl_service_erp.so_delivery_form_view', False)
                form_view = [(res and res.id or False, 'form')]
                result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                               view != 'form']
                result['context'] = vals
        return result

    def _compute_invoice_count(self):
        for rec in self:
            invoice_count = self.env['account.move'].search_count([('so_number', '=', rec.id)])
            rec.invoice_count = invoice_count

    @api.depends('invoice_count')
    def _hide_button_invoice(self):
        temp=False
        for rec in self:
            diagnosis_id = self.env['diagnosis.repair'].search([('order_id', '=', rec.id)])
            part_ids = diagnosis_id.add_part_line
            get_invoices = self.env['account.move'].search([('so_number', '=', rec.id)])
            if get_invoices:
                temp = True
            elif rec.warranty_status.is_warranty == True:
                if any(line.stock_type == 'none' for line in diagnosis_id.add_part_line):
                    temp = False
                else:
                    temp = True
            elif rec.repair_status1.repair_status not in ['Initial', 'Ready To Deliver', 'Product Return To Customer', 'Sales Return(STBL)']:
                temp = True
            # elif all(part_id.stock_type == 'warranty' for part_id in part_ids) and part_ids:
            #     temp = True
            else:
                temp = False
        self.hide_invoice = temp

    def _compute_advance_payment(self):
        temp=False
        for rec in self:
            if rec.warranty_status.is_warranty == True:
                temp = True
            elif rec.repair_status1.repair_status not in ['Initial', 'Ready To Deliver','Product Return To Customer', 'Sales Return(STBL)']:
                temp = True
            else:
                temp = False
        self.is_advance_payment_show = temp


    def action_view_invoice(self):
        # if self.all_readonly:
        #     raise ValidationError('You can not access it')
        # else:

        return {
            'type': 'ir.actions.act_window',
            'name': 'View Invoice',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': [('so_number', '=', self.id)],
            'context': {'service_invoice_flag': True},
        }

    def actions_test(self):
        for rec in self:
            if rec.state != "confirm":
                # raise exec("Service Order is not approved")
                raise ValidationError("Service Order is not approved yet")
            else:
                return
    @api.onchange('is_another_product')
    def onchange_product(self):
        for rec in self:
            if rec.is_another_product:
                rec.product_id = self.env['product.product'].search([('name', '=', 'Common unlisted product')],limit=1).id
            else:
                rec.product_id = False

    def transfer_button(self):
        for rec in self:
            if rec.is_another_product:
                raise ValidationError("⚠️The selected product does not match our listed products. Please add exact Product to proceed"
                )
            rec.hide_reset_to_draft_button = True
            destination_type = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Transfer To Department%'),
                ('transection_type', '=',
                 self.env['transection.type'].search([('name', '=ilike', 'Transfer To Department%')]).id)
            ],limit=1)
            if rec.state != "confirm":
                raise ValidationError("Service Order is not confirmed yet")
            # elif not self.repair_status1.is_transfer:
            #     raise ValidationError(
            #         "Service Order is not permitted when Repair status is in '" + self.repair_status1.repair_status + "'")
            else:
                if not rec.receive_customer:
                    raise ValidationError("Service Order Item is not received yet")
                else:
                    user = self.env['res.users'].browse(self._context.get('uid'))
                    if rec.so_transfer:
                        warehouse_data = self.env['stock.warehouse'].search([
                            ('branch_id', '=', rec.item_receive_branch.id),
                            ('company_id', '=', user.company_id.id)
                        ], limit=1)
                    else:
                        warehouse_data = self.env['stock.warehouse'].search([
                            ('branch_id', '=', rec.branch_name.id),
                            ('company_id', '=', user.company_id.id),('is_returnable_warehouse','=',True)
                        ], limit=1)
                    result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_transfer')
                    picking_type = self.env['stock.picking.type'].search(
                        [('warehouse_id', '=', warehouse_data.id),
                         ('code', '=', 'internal')], limit=1)
                    transfer_ids = self.env['repair.status'].search([
                        ('transection_type', 'in',
                         self.env['transection.type'].search(
                             [('name', 'in', ['Transfer To Department', 'Transfer To Branch'])]).ids)
                    ])
                    picking = self.env['stock.picking'].search(
                        [('picking_type_code', '=', 'internal'),
                         ('destination_type', 'in', transfer_ids.ids),
                         ('service_order_id', 'in', rec.ids)])
                    stock_type_id = warehouse_data.stock_type

                    if picking:
                        result['domain'] = [('id', 'in', picking.ids)]

                    else:
                        result['context'] = {'default_service_order_id': rec.ids,
                                             'default_operating_unit_id': rec.origin_department.id,
                                             'default_operating_unit_dest_id':rec.departments.id,
                                             'default_custom_operation_transfer': True,
                                             'default_picking_type_id': picking_type.id,
                                             'default_destination_type': destination_type.id,
                                             'default_branch_id': self.branch_name.id,
                                             'default_transfer_to_branch': self.branch_name.id,
                                             'default_stock_type_id': stock_type_id.id,
                                             }
                        res = self.env.ref('usl_service_erp.form_view_initial_so_transfer', False)
                        form_view = [(res and res.id or False, 'form')]
                        result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                       view != 'form']
                        result['context']
                    return result

    # def transfer_qa_button(self):
    #
    #     for rec in self:
    #         if rec.state != "confirm":
    #             raise ValidationError("Service Order is not confirmed yet")
    #         else:
    #             if not rec.receive_customer:
    #                 raise ValidationError("Service Order Item is not received yet")
    #             else:
    #                 user = self.env['res.users'].browse(self._context.get('uid'))
    #                 if rec.so_transfer:
    #                     warehouse_data = self.env['stock.warehouse'].search([
    #                         ('branch_id', '=', rec.item_receive_branch.id),
    #                         ('company_id', '=', user.company_id.id)
    #                     ], limit=1)
    #                 else:
    #                     warehouse_data = self.env['stock.warehouse'].search([
    #                         ('branch_id', '=', rec.branch_name.id),
    #                         ('company_id', '=', user.company_id.id),('is_returnable_warehouse','=',True)
    #                     ], limit=1)
    #                 result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_transfer')
    #                 picking_type = self.env['stock.picking.type'].search(
    #                     [('warehouse_id', '=', warehouse_data.id),
    #                      ('code', '=', 'internal')], limit=1)
    #
    #                 qc_transfer_domain=self.env['transection.type'].sudo().search([('name','in',['Transfer To QC','Transfer From QC (QA Return)','Transfer To Delivery'])]).ids
    #                 dest_type_state=self.env['repair.status'].sudo().search([('transection_type','in',qc_transfer_domain)])
    #                 picking = self.env['stock.picking'].search(
    #                     [('picking_type_id', '=', picking_type.id),
    #                      ('destination_type', '=',dest_type_state.ids),
    #                      ('service_order_id', '=', rec.ids)]).ids
    #                 if picking:
    #                     result['domain'] = [('id', '=', picking)]
    #                 else:
    #                     result['context'] = {'default_service_order_id': rec.ids,
    #                                          'default_operating_unit_dest_id':rec.departments.id,
    #                                          'default_custom_operation_transfer': True,
    #                                          'default_qa_transfer': True,
    #                                          'default_picking_type_id': picking_type.id}
    #
    #                     res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
    #                     form_view = [(res and res.id or False, 'form')]
    #                     result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
    #                                                    view != 'form']
    #                     result['context']
    #                 return result


    def transfer_qa_button(self):
        if (self.repair_status1.id in self.get_repair_status_info('ready for qc','qa return','ready to deliver')) or (self.repair_status1.unique_code == 'replaced'):
            for rec in self:
                if rec.state != "confirm":
                    raise ValidationError("Service Order is not confirmed yet")
                else:
                    if not rec.receive_customer:
                        raise ValidationError("Service Order Item is not received yet")
                    else:
                        user = self.env['res.users'].browse(self._context.get('uid'))
                        if rec.so_transfer:
                            warehouse_data = self.env['stock.warehouse'].search([
                                ('branch_id', '=', rec.item_receive_branch.id),
                                ('company_id', '=', user.company_id.id)
                            ], limit=1)
                        else:
                            warehouse_data = self.env['stock.warehouse'].search([
                                ('branch_id', '=', rec.branch_name.id),
                                ('company_id', '=', user.company_id.id),('is_returnable_warehouse','=',True)
                            ], limit=1)
                        result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_transfer')
                        picking_type = self.env['stock.picking.type'].search(
                            [('warehouse_id', '=', warehouse_data.id),
                             ('code', '=', 'internal')], limit=1)

                        qc_transfer_domain=self.env['transection.type'].sudo().search([('name','in',['Transfer To QC','Transfer From QC (QA Return)','Transfer To Delivery'])]).ids
                        dest_type_state=self.env['repair.status'].sudo().search([('transection_type','in',qc_transfer_domain)])

                        trans_type = rec.repair_status1.transection_type.name
                        current_repair_state_trans_type=''
                        if trans_type == "Ready For QC":
                            current_repair_state_trans_type = 'Transfer To QC'
                        elif trans_type == 'QA Return':
                            current_repair_state_trans_type = 'Transfer From QC (QA Return)'
                        elif trans_type == 'Ready To deliver':
                            current_repair_state_trans_type = 'Transfer To Delivery'
                        current_dest_type_state=self.env['repair.status'].sudo().search([('transection_type','=',current_repair_state_trans_type)]).id


                        picking = self.env['stock.picking'].search(
                            [('picking_type_id', '=', picking_type.id),
                             # ('destination_type', '=',dest_type_state.ids),
                             ('destination_type.transection_type.name', '=', current_repair_state_trans_type),
                             ('service_order_id', '=', rec.ids)]).ids
                        if picking:
                            result['domain'] = [('id', '=', picking)]
                        else:
                            result['context'] = {'default_service_order_id': rec.ids,
                                                 'default_operating_unit_dest_id':rec.departments.id,
                                                 'default_destination_type':current_dest_type_state,
                                                 # 'default_custom_operation_transfer': True,
                                                 'default_qa_transfer': True,
                                                 'default_int_dept_transfer_flag': True,
                                                 'default_picking_type_id': picking_type.id}

                            res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
                            form_view = [(res and res.id or False, 'form')]
                            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                           view != 'form']
                            result['context']
                        return result
        else:
            raise ValidationError("Tranfer is not applicable for Current Reapir Status ")



    def receive_button(self):
        for rec in self:
            # if rec.all_readonly:
            #     raise ValidationError('You can not access it')
            # user = self.env['res.users'].browse(self._context.get('uid'))
            # if rec.receive_customer:
            #     warehouse_data = self.env['stock.warehouse'].search([
            #         ('branch_id', '=', rec.item_receive_branch.id),
            #         ('company_id', '=', user.company_id.id),
            #
            #     ])
            # else:
            #     warehouse_data = self.env['stock.warehouse'].search([
            #         ('branch_id', '=', rec.branch_name.id),
            #         ('company_id', '=', user.company_id.id),
            #     ])
            # picking_type = self.env['stock.picking.type'].search(
            #     [('warehouse_id', '=', warehouse_data.id),
            #      ('code', '=', 'incoming')], limit=1)
            # picking = self.env['stock.picking'].search(
            #     [('picking_type_id', '=', picking_type.id),
            #      ('service_order_id', '=', rec.id)]).id
            # if rec.state != "approval":
            #     raise ValidationError("Service Order is not approved yet")
            # else:
            #     result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_receive')
            #     if picking:
            #         result['domain'] = [('id', '=', picking)]
            #     else:
            #         result['context'] = {'default_service_order_id': rec.ids,
            #                              'default_custom_operation_receive': True,
            #                              'default_picking_type_id': picking_type.id,
            #                              'default_partner_id': self.customer_id.id,
            #                              'default_smrt_btn_receive': True,
            #                              'default_location_dest_id': picking_type.default_location_dest_id.id,
            #                              'default_location_id': 4,
            #                              }
            #     result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_receive')
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', rec.branch_name.id),
                ('company_id', '=', self.env.user.company_id.id),
                ('is_returnable_warehouse', '=', True)
            ])
            # picking_type = self.env['stock.picking.type'].search(
            #     [('warehouse_id', '=', warehouse_data.id),
            #      ('code', 'in', ('incoming', 'outgoing'))])
            #     picking = self.env['stock.picking'].search(
            #         [('picking_type_id', '=', picking_type.id),
            #          ('service_order_id', '=', rec.id)]).id
            #
            #     result['context'] = {'default_service_order_id': rec.ids,
            #                          'default_custom_operation_receive': True,
            #                          'default_picking_type_id': picking_type.id,
            #                          'default_partner_id': self.customer_id.id,
            #                          'default_smrt_btn_receive': True,
            #                          'default_location_dest_id': picking_type.default_location_dest_id.id,
            #                          'default_location_id': 4,
            #                          }
            #     res = self.env.ref('usl_service_erp.view_picking_form_field_service_receive', False)
            #     form_view = [(res and res.id or False, 'form')]
            #     result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
            #                                    view != 'form']
            #     return result

            return {
                'name': _('Service Order Receive'),
                'type': 'ir.actions.act_window',
                'res_model': 'stock.picking',
                'view_mode': 'list,form',
                'views': [(self.env.ref('usl_service_erp.view_picking_tree_field_service_receive').id, 'list'),
                          (self.env.ref('usl_service_erp.view_picking_form_field_service_receive').id, 'form'),
                          (False, 'kanban')],
                'domain': [('service_order_id', 'in', rec.ids), ('smrt_btn_receive', '=', True)],
                # 'context': {'search_default_group_by_payment_method': 1}
            }


    def button_show_dropdown(self):
        """ This method is triggered when the dropdown button is clicked.
            You can leave this empty as it just acts as a trigger for JS.
        """
        # This can remain empty or perform an action
        pass

    def action_remarks(self):
        if self.all_readonly:
            raise ValidationError('You can not access it')
        if self.state != "confirm":
            # raise exec("Service Order is not approved")
            raise ValidationError("Service Order is not approved yet")
        else:
            if not self.receive_customer:
                raise ValidationError("Service Order Item is not received yet")
            else:

                engineers = self.env['remarks.history'].search([('order_id', '=', self.id)])
                result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_remarks_history')
                # override the context to get rid of the default filtering on operation type
                result['context'] = {'default_order_id': self.id}
                # choose the view_mode accordingly
                if not engineers or len(engineers) > 1:
                    result['domain'] = [('id', 'in', engineers.ids)]
                elif len(engineers) == 1:
                    res = self.env.ref('usl_service_erp.view_remarks_history_form', False)
                    form_view = [(res and res.id or False, 'form')]
                    result['view_id'] = form_view
                    result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                   view != 'form']
                    result['res_id'] = engineers.id
                return result

    def reset_to_draft(self):
        for rec in self:
            if rec.service_type.is_onsite:
                rec.state = 'draft'
            else:
                if rec.all_readonly:
                    raise ValidationError('You can not access it')
                # if rec.repair_status1.sequence_code==0:
                if rec.repair_status1.transection_type.name.upper() == 'create'.upper() or rec.repair_status1.transection_type.name.upper() == 'initial'.upper():
                    # warehouse_data = self.env['stock.warehouse'].search([
                    #     ('branch_id', '=', rec.branch_name.id),
                    #     ('company_id', '=', self.env.user.company_id.id),
                    #     ('is_returnable_warehouse', '=', True)
                    # ])
                    warehouse_data = self.env['stock.warehouse'].search([
                        ('branch_id', '=', rec.branch_name.id),
                        ('company_id', '=', self.env.user.company_id.id),
                        ('is_returnable_warehouse', '=', True),
                        ('is_engineering_warehouse', '=', False)
                    ],limit=1)
                    picking_type = self.env['stock.picking.type'].search(
                        [('warehouse_id', '=', warehouse_data.id),
                         ('code', '=', 'incoming')], limit=1)
                    get_picking_ids = self.env['stock.picking'].search(
                        [('picking_type_id', '=', picking_type.id),
                         ('service_order_ref', '=', rec.order_no), ('state', '=', 'done')], limit=1, order="id desc")
                    # stock_return_picking_form = Form(self.env['stock.return.picking'].with_context(
                    #     active_ids=get_picking_ids.ids,
                    #     active_id=get_picking_ids.ids[0],
                    #     active_model='stock.picking'
                    # ))
                    if not get_picking_ids:
                        raise ValidationError("No completed picking found for this service order. Cannot reset to draft.")

                    stock_return_picking_form = Form(self.env['stock.return.picking'].with_context(
                        active_ids=get_picking_ids.ids,
                        active_id=get_picking_ids.id,  # use .id instead of .ids[0] since limit=1 already ensures singleton
                        active_model='stock.picking'
                    ))

                    return_wiz = stock_return_picking_form.save()
                    # return_wiz.location_id = 4
                    # Dynamically detect correct location field
                    # if 'location_id' in return_wiz._fields:
                    #     return_wiz.location_id = 4
                    # elif 'location_dest_id' in return_wiz._fields:
                    #     return_wiz.location_dest_id = 4
                    # elif 'original_location_id' in return_wiz._fields:
                    #     return_wiz.original_location_id = 4
                    # else:
                    #     raise ValidationError(
                    #         "No valid location field found in stock.return.picking wizard. Please check module version.")
                    if not return_wiz.product_return_moves:
                        for move in get_picking_ids.move_ids_without_package:
                            self.env['stock.return.picking.line'].create({
                                'wizard_id': return_wiz.id,
                                'product_id': move.product_id.id,
                                'quantity': move.product_uom_qty,
                                'move_id': move.id,
                                'to_refund': True,
                            })

                    for return_move in return_wiz.product_return_moves:
                        exist_product = False
                        for line in get_picking_ids.move_ids_without_package:
                            if line.product_id.id == return_move.product_id.id:
                                return_move.write({
                                    'product_id': line.product_id.id,
                                    # 'product_uom_qty': line.product_uom_qty,
                                    'quantity': line.product_uom_qty,
                                    'to_refund': True
                                })
                                exist_product = True
                        if not exist_product:
                            return_wiz.write({'product_return_moves': [(3, return_move.id)]})
                    # res = return_wiz._create_return()
                    # return_pick = self.env['stock.picking'].browse(res['res_id'])
                    return_pick = return_wiz._create_return()
                    val = self.env['ir.sequence'].next_by_code('so.return') or _('New')
                    return_pick.name = val
                    return_pick.service_order_id = rec.ids
                    return_pick.custom_operation_receive = True
                    # Set quantities done for all move lines
                    for move_line in return_pick.move_line_ids:
                        move_line.quantity = move_line.move_id.product_uom_qty
                    for rt_line in get_picking_ids.move_ids_without_package:
                        stock_move_line = self.env['stock.move.line'].search(
                            [('picking_id', '=', return_pick.id), ('lot_id', '!=', None),
                             ('product_id', '=', rt_line.product_id.id)])
                        get_receive_stock_move = self.env['stock.move.line'].sudo().search(
                            [('move_id', '=', rt_line.id), ('lot_id', '!=', None)])
                        for sl_rt_line in get_receive_stock_move.lot_id:
                            # stm_line[0].qty_done=stm_line[0].
                            if sl_rt_line.id not in stock_move_line.lot_id.ids:
                                stm_line = stock_move_line.filtered(
                                    lambda row: row.lot_id.id not in stock_move_line.lot_id.ids)
                                if stm_line:
                                    stm_line[0].lot_id = sl_rt_line.id
                                    stm_line[0].lot_name = sl_rt_line.name
                            if sl_rt_line.id in stock_move_line.lot_id.ids:
                                stm_line = stock_move_line.filtered(
                                    lambda row: row.lot_id.id in stock_move_line.lot_id.ids)
                                if stm_line:
                                    # stm_line[0].qty_done = stm_line[0].product_qty
                                    stm_line[0].quantity = stm_line[0].move_id.product_uom_qty

                    return_pick.button_validate()

                rec.state = 'draft'

    def action_service_for_approval(self):
        for rec in self:
            rec.state = 'service_for_approval'

    # def action_approval(self):
    #     for rec in self:
    #         pending = self.env['repair.status'].search(
    #             [('repair_status', '=', 'Pending')])
    #         rec.state = 'approval'
    #         rec.repair_status1 = pending.id

    def action_approval(self):
        for rec in self:
            self.so_created_branch = self.branch_name.id
            pending = self.env['repair.status'].search(
                [('repair_status', '=', 'Pending')])
            rec.state = 'approval'
            rec.repair_status1 = pending.id

    def action_cancel_new(self):
        self.ensure_one()
        return {
            'name': _('Cancel Reason'),
            'type': 'ir.actions.act_window',
            'res_model': 'cancel.reason.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_service_order_id': self.id,
                'active_id': self.id,
                'active_model': 'field.service'
}
        }

    def action_print_report(self):
        """Custom print action that checks state"""
        # Check if any record is in draft state
        draft_records = self.filtered(lambda r: r.state == 'draft')
        if draft_records:
            raise UserError(_(
                "You cannot print the report when the record is in 'Draft' state. Please confirm the record first."
            ))

        # If no draft records, proceed with printing
        return self.env.ref('usl_service_erp.report_field_service_report_details').report_action(self)

    def _can_generate_report(self, report):
        """Override to prevent report generation in draft state"""
        if report == self.env.ref('usl_service_erp.report_field_service_report_details'):
            if self.state == 'draft':
                raise UserError(_(
                    "You cannot print the report when the record is in 'Draft' state. Please confirm the record first."
                ))
        return super()._can_generate_report(report)

    parts_claim_count = fields.Integer(
        string="Parts Claims",
        compute="_compute_parts_claim_count"
    )

    labour_claim_count = fields.Integer(
        string="Labour Claims",
        compute="_compute_labour_claim_count"
    )

    def _compute_parts_claim_count(self):
        for record in self:
            record.parts_claim_count = self.env['parts.claim.order'].search_count([
                ('id', '=', self.env['parts.claim.order.line'].search([('origin', '=', record.order_no)],limit=1).parts_claim_order_id.id),
                ('is_parts_claim', '=', True),
            ])

    def _compute_labour_claim_count(self):
        for record in self:
            record.labour_claim_count = self.env['parts.claim.order'].search_count([
                ('id', '=', self.env['parts.claim.order.line'].search([('so_id', '=', record.id)],limit=1).parts_claim_order_id.id),
                ('is_labour_claim', '=', True),
            ])

    def action_open_parts_claim(self):
        self.ensure_one()

        # Find related diagnosis records
        # diagnosis_ids = self.env['diagnosis.repair'].search([
        #     ('order_id', '=', self.id)
        # ])

        # Collect all brand IDs from add.part lines
        # brand_ids = diagnosis_ids.mapped(
        #     'add_part_line.part_id.brand_id'
        # ).ids

        # Fetch item consumptions for this service order
        item_consumptions = self.env['so.item.consumption'].search([
            ('so_id', '=', self.id),
            ('is_parts_claimed', '=', False),
            ('consumed_status', '=', 'consumed')
        ])

        if not item_consumptions:
            raise UserError(_("No consumed parts available for Parts Claim."))
        # Collect unique brand IDs from consumed items
        brand_ids = item_consumptions.mapped(
            'product_id.brand_id'
        ).ids

        return {
            'type': 'ir.actions.act_window',
            'name': 'Parts Claim Order',
            'res_model': 'parts.claim.order',
            'view_mode': 'form',
            'view_id': self.env.ref(
                'usl_service_erp.view_parts_claim_order_form'
            ).id,
            'target': 'current',
            'context': {
                'default_is_parts_claim': True,
                'default_departments': self.departments.id,
                'default_from_date': min(item_consumptions.mapped('create_date')).date(),
                'default_to_date': max(item_consumptions.mapped('create_date')).date(),

                'default_brand_id': [(6, 0, brand_ids)],
            }
        }

    def action_parts_claim(self):
        self.ensure_one()
        claim_ids = self.env['parts.claim.order.line'].search([
            ('origin', '=', self.order_no)
        ]).mapped('parts_claim_order_id').filtered(
            lambda c: c.is_parts_claim
        ).ids

        # Fetch item consumptions for this service order
        item_consumptions = self.env['so.item.consumption'].search([
            ('so_id', '=', self.id),
            ('is_parts_claimed', '=', False),
            ('consumed_status', '=', 'consumed')
        ])
        # Collect unique brand IDs from consumed items
        brand_ids = item_consumptions.mapped(
            'product_id.brand_id'
        ).ids

        return {
            'type': 'ir.actions.act_window',
            'name': 'Parts Claim Order',
            'res_model': 'parts.claim.order',
            'view_mode': 'form',
            'view_mode': 'list,form',
            'domain': [('id', 'in', claim_ids)],
            'target': 'current',
        }

    def action_open_labour_claim(self):
        self.ensure_one()

        order_date = self.order_date

        return {
            'type': 'ir.actions.act_window',
            'name': 'Labour Claim Order',
            'res_model': 'parts.claim.order',
            'view_mode': 'form',
            'view_id': self.env.ref(
                'usl_service_erp.view_labour_claim_order_form'
            ).id,
            'target': 'current',
        }

    def action_labour_claim(self):
        self.ensure_one()

        order_date = self.order_date
        claim_ids = self.env['parts.claim.order.line'].search([
            ('so_id', '=', self.id)
        ]).mapped('parts_claim_order_id').filtered(
            lambda c: c.is_labour_claim
        ).ids

        return {
            'type': 'ir.actions.act_window',
            'name': 'Labour Claim Order',
            'res_model': 'parts.claim.order',
            'view_mode': 'list,form',
            'domain': [('id', 'in', claim_ids)],
            'target': 'current',
            'context': {
                'default_is_labour_claim': True,
                'default_departments': self.departments.id,
                'default_from_date': order_date.date() if order_date else False,
                'default_to_date': order_date.date() if order_date else False,
                'default_brand_id': [(6, 0, self.product_id.brand_id.ids)],
            }
        }

    def action_draft(self):
        for rec in self:
            rec.state = 'draft'

    def action_symptoms(self):
        return

    def action_view_assign(self):
        # Check if the record is readonly
        if self.all_readonly:
            raise ValidationError('You can not access it')

        # Check if the service order is confirmed
        if self.state != "confirm":
            raise ValidationError("Service Order is not confirmed yet")
        else:
            # Check if the service order item is received
            if not self.receive_customer:
                raise ValidationError("Service Order Item is not received yet")
            else:
                # Check if the service type is onsite by accessing the related field
                if self.service_type.is_onsite:  # Accessing the is_onsite from service_type
                    form_id = self.env.ref("usl_service_erp.view_onsite_engr_assign_form")
                    onsite_engr_assign = self.env['onsite.engr.assign'].search(
                        [('service_order', '=', self.id), ('assign_for', '=', 'pickup')], limit=1)

                    # Show onsite engineer assign form
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Assign Onsite Engineer',
                        'view_type': 'form',
                        'res_model': 'onsite.engr.assign',
                        'res_id': onsite_engr_assign.id,
                        'views': [(form_id.id, 'form')],
                        'context': {
                            'default_service_order': self.id,
                        },
                        'target': 'current',
                    }
                else:
                    return  self.action_assign_engineer()


                # Default behavior if not onsite
                engineers = self.env['assign.engineer.details'].search([('order_id', '=', self.id)])
                result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_assign_engineer_details')

                # Prepare lines for assign_engineer_lines_ids
                prepare_assign_engineer_line = []
                for line in self.symptoms_lines_ids:
                    vals = (0, 0, {
                        'symptom_id': line.symptoms.id
                    })
                    prepare_assign_engineer_line.append(vals)

                # Set context to include default assign_engineer_lines_ids
                result['context'] = {
                    'default_branch_id': self.branch_name.id,
                    'default_order_id': self.id,
                    'default_assign_engineer_lines_ids': prepare_assign_engineer_line
                }

                # Adjust the view mode based on number of engineer assignments
                if not engineers or len(engineers) > 1:
                    result['domain'] = [('id', 'in', engineers.ids)]
                elif len(engineers) == 1:
                    res = self.env.ref('usl_service_erp.view_assign_engineer_details_form', False)
                    form_view = [(res and res.id or False, 'form')]
                    result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                   view != 'form']
                    result['res_id'] = engineers.id
                return result

    # def action_view_assign(self):
    #     if self.all_readonly:
    #         raise ValidationError('You can not access it')
    #
    #     if self.state != "confirm":
    #         # raise exec("Service Order is not approved")
    #         raise ValidationError("Service Order is not confirmed yet")
    #     else:
    #         if not self.receive_customer:
    #             raise ValidationError("Service Order Item is not received yet")
    #         else:
    #
    #             engineers = self.env['assign.engineer.details'].search([('order_id', '=', self.id)])
    #             result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_assign_engineer_details')
    #             # override the context to get rid of the default filtering on operation type
    #             prepare_assign_engineer_line=[]
    #             for line in self.symptoms_lines_ids:
    #                 vals=(0,0,{
    #                     'symptom_id':line.symptoms.id
    #                 })
    #                 prepare_assign_engineer_line.append(vals)
    #             result['context'] = {'default_order_id': self.id,
    #                                  'default_assign_engineer_lines_ids': prepare_assign_engineer_line
    #                                  }
    #
    #             # choose the view_mode accordingly
    #             if not engineers or len(engineers) > 1:
    #                 result['domain'] = [('id', 'in', engineers.ids)]
    #             elif len(engineers) == 1:
    #                 res = self.env.ref('usl_service_erp.view_assign_engineer_details_form', False)
    #                 form_view = [(res and res.id or False, 'form')]
    #                 result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
    #                                                view != 'form']
    #                 result['res_id'] = engineers.id
    #             return result

    def action_diagnosis_repair(self):

        if self.state != "confirm":
            # raise exec("Service Order is not approved")
            raise ValidationError("Service Order is not confirmed yet")
        else:
            if not self.receive_customer:
                raise ValidationError("Service Order Item is not received yet")
            else:

                return {
                    'name': _('Diagnosis Repair'),
                    'type': 'ir.actions.act_window',
                    'res_model': 'diagnosis.repair',
                    'view_mode': 'list,form',
                    'context': {'default_order_id': self.id},
                    'target': 'current',
                    'domain': [('order_id', '=', self.id)],
                }

    def action_item_consumption(self):
        if self.all_readonly:
            raise ValidationError('You can not access it')

        orderid = self.env['item.consumption'].search([('order_id', '=', self.id)])
        result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_item_consumption')
        result['context'] = {'default_order_id': self.id}
        if not orderid or len(orderid) > 1:
            result['domain'] = [('id', 'in', orderid.ids)]
        elif len(orderid) == 1:
            res = self.env.ref('usl_service_erp.view_item_consumption_form', False)
            form_view = [(res and res.id or False, 'form')]
            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                           view != 'form']
            result['res_id'] = orderid.id
        return result

    @api.onchange('warranty_void_reason_1')
    def _onchange_warranty_void_reason_1(self):

        if self.warranty_void_reason_1.id:
            warranty_status = self.env['warranty.status'].search([('name', '=', 'Non Warranty')])
            self.warranty_status = warranty_status.id
        else:
            warranty_status = self.env['warranty.status'].search([('name', '=', 'Warranty')])
            self.warranty_status = warranty_status.id

    def server_action_so_tree_filter_by_branch(self):
        form_id = self.env.ref('usl_service_erp.view_field_service_form').id,
        tree_id = self.env.ref('usl_service_erp.view_field_service_tree').id,
        user = self.env['res.users'].browse(self._context.get('uid'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Service Order'),
            'view_mode': 'list,form',
            'res_model': 'field.service',
            'domain': [('branch_name', '=', user.branch_id.id)],
            'views': [(tree_id, 'list'), (form_id, 'form')],
            'target': 'current',
        }

    def internal_dept_transfer_button(self,source_doc=None):
        # if self.repair_status1.id in self.get_repair_status_info('ready for qc', 'qa return', 'ready to deliver') or self.repair_status1.unique_code == 'replaced':
        for rec in self:
            if rec.state != "confirm":
                raise ValidationError("Service Order is not confirmed yet")
            else:
                if not rec.receive_customer:
                    raise ValidationError("Service Order Item is not received yet")
                else:
                    user = self.env['res.users'].browse(self._context.get('uid'))
                    if rec.so_transfer:
                        warehouse_data = self.env['stock.warehouse'].search([
                            ('branch_id', '=', self.env.user.branch_id.id),
                            ('company_id', '=', user.company_id.id),
                            ('is_returnable_warehouse', '=', True)
                        ], limit=1)
                    else:
                        warehouse_data = self.env['stock.warehouse'].search([
                            ('branch_id', '=', rec.branch_name.id),
                            ('company_id', '=', user.company_id.id),('is_returnable_warehouse','=',True)
                        ], limit=1)
                    result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_transfer')
                    picking_type = self.env['stock.picking.type'].search(
                        [('warehouse_id', '=', warehouse_data.id),
                         ('code', '=', 'internal')], limit=1)
                    current_repair_state_trans_type=None
                    if self.repair_status1.id in self.get_repair_status_info('ready for qc'):
                        current_repair_state_trans_type= self.get_repair_status_info('Transfer To QC')
                    current_dest_type_state_qc = self.env['repair.status'].sudo().search(
                        [('id', '=', current_repair_state_trans_type)]).id
                    # if self.repair_status1.id in self.get_repair_status_info('QA Return'):
                    #     current_repair_state_trans_type = self.get_repair_status_info('Transfer From QC (QA Return)')
                    if self.repair_status1.id in self.get_repair_status_info('Ready To deliver','Closed/Delivered'):
                        current_repair_state_trans_type = self.get_repair_status_info('Transfer To Delivery')
                    current_dest_type_state_dl = self.env['repair.status'].sudo().search(
                        [('id', '=', current_repair_state_trans_type)]).id
                    current_dest_type_state = self.env['repair.status'].sudo().search(
                        [('id', '=', current_repair_state_trans_type)]).id
                    quality_assurance = self.env['quality.assurance'].search(
                        [('order_id', 'in', rec.ids)],
                        order='id desc',
                        limit=1
                    )

                    #Diagnosis repair object for further reuse
                    diagnosis_repair = self.env['diagnosis.repair'].search([
                        ('order_id', '=', rec.ids),
                    ])
                    diagnosis_rep_lines = diagnosis_repair.diagnosis_repair_lines_ids
                    qc_picking_line_match = False


                    # Newly Adde Because Only want to see the Transfer to QC Dept Record
                    if source_doc != 'delivery_dept':
                        current_dest_type_state_qc = self.env['repair.status'].search([('repair_status','=','Transfer To QC Department')]).id
                    picking_qc = self.env['stock.picking'].search([
                        ('picking_type_code', '=', 'internal'),
                        ('destination_type', '=', current_dest_type_state_qc),
                        ('origin', 'not ilike', 'Return%'),
                        ('return_id', '=', False),
                        ('qa_transfer','=',True),
                        ('service_order_id', '=', rec.ids)
                    ])
                    diagnosis_count = len(diagnosis_rep_lines)
                    stock_move_count = len(picking_qc.move_ids_without_package)
                    qc_picking_line_match = (diagnosis_count == stock_move_count)

                    # if rec.repair_status1.repair_status == 'Ready To Deliver':
                    #     current_dest_type_state_dl = current_dest_type_state_qc = self.env['repair.status'].search([('repair_status','=','Transfer To QC Department')]).id
                    picking_dl = self.env['stock.picking'].search([
                        ('picking_type_code', '=', 'internal'),
                        ('destination_type', '=', current_dest_type_state_dl),
                        ('qa_transfer', '=', True),
                        ('service_order_id', '=', rec.ids)
                    ])
                    common_pickings = picking_qc or picking_dl
                    if rec.reopen_state == 'reopen' and rec.repair_status1.repair_status == 'Ready For QC':
                        created_record = self.env['stock.picking'].search([
                            ('destination_type.repair_status','=','Transfer To QC Department'),
                            ('picking_type_code', '=', 'internal'),
                            ('state','!=','cancel'),
                            ('return_id','=', False),
                            ('qa_transfer', '=', True),
                            ('service_order_id','=', rec.ids),
                        ])
                        if created_record and rec.reopen_times == len(created_record):
                            picking_qc = False
                            picking_dl = False
                    if rec.reopen_state == 'reopen' and rec.repair_status1.repair_status == 'Ready To Deliver':
                        created_record = self.env['stock.picking'].search([
                            ('destination_type.repair_status', '=', 'Transfer To Delivery Department'),
                            ('picking_type_code', '=', 'internal'),
                            ('state', '!=', 'cancel'),
                            ('return_id', '=', False),
                            ('qa_transfer', '=', True),
                            ('service_order_id', '=', rec.ids),
                        ])
                        if created_record and rec.reopen_times == len(created_record):
                            picking_qc = False
                            picking_dl = False

                    if (picking_qc or picking_dl) and qc_picking_line_match:
                        diagnosis_repair_lines = self.env['diagnosis.repair.lines'].search([
                            ('diagnosis_repair', '=', common_pickings.diagnosis_id.id),
                            ('qa_status', '=', 'qa_return'),
                        ])
                        # Create Picking for QA Return
                        if diagnosis_repair_lines.qa_status == 'qa_return':
                            result['context'] = {'default_service_order_id': rec.ids,
                                                 'default_operating_unit_dest_id': rec.departments.id,
                                                 'default_destination_type': current_dest_type_state,
                                                 'default_branch_id': self.env.user.branch_id.id,
                                                 'default_operating_unit_id': rec.departments.id,
                                                 # 'default_custom_operation_transfer': True,
                                                 'default_qa_transfer': True,
                                                 'default_int_dept_transfer_flag': True,
                                                 'default_active_picking': True,
                                                 'default_diagnosis_id': diagnosis_repair.id,
                                                 'default_quality_assurance_id': quality_assurance.id,
                                                 'default_picking_type_id': picking_type.id}

                            if self.get_repair_status_info('ready to deliver') and source_doc == 'delivery_dept':
                                existing_stock_picking = self.env['stock.picking'].search([
                                    ('service_order_id', '=', rec.ids),
                                    ('operating_unit_dest_id', '=', rec.departments.id),
                                    ('destination_type', '=', current_dest_type_state),
                                    ('branch_id', '=', self.env.user.branch_id.id),
                                    ('operating_unit_id', '=', rec.departments.id),
                                    ('qa_transfer', '=', True),
                                    ('int_dept_transfer_flag', '=', True),
                                    ('active_picking', '=', True),
                                    ('diagnosis_id', '=', diagnosis_repair.id),
                                    ('quality_assurance_id', '=', quality_assurance.id),
                                    ('picking_type_id', '=', picking_type.id),
                                    ('state', '!=', 'cancel'),
                                ])
                                if existing_stock_picking:
                                    tree_view = self.env.ref(
                                        'usl_service_erp.view_picking_tree_field_service_transfer').id
                                    form_view = self.env.ref(
                                        'usl_service_erp.view_picking_form_field_service_transfer').id

                                    result['views'] = [(tree_view, 'list'), (form_view, 'form')]
                                    result['view_mode'] = 'list,form'
                                    result['domain'] = [('id', 'in', common_pickings.ids)]
                                    result['context'] = {
                                        'search_default_service_order_id': rec.ids,
                                        'default_service_order_id': rec.ids,
                                    }
                                    return result

                            res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
                            form_view = [(res and res.id or False, 'form')]
                            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                           view != 'form']
                            if self.get_repair_status_info('ready for qc'):
                                diagnosis_repair.write({'is_hide_transfer_to_qa': True})
                            if self.get_repair_status_info('ready to deliver') and source_doc == 'delivery_dept':
                                quality_assurance.write({'is_hide_transfer_to_department': True})

                        else:
                            result['domain'] = [('id', 'in', common_pickings.ids)]

                    else:
                        if self.repair_status1.id in self.get_repair_status_info('ready for qc', 'qa return','ready to deliver') or self.repair_status1.unique_code == 'replaced':
                            destination_dept = rec.current_department.id
                            if self.repair_status1.id in self.get_repair_status_info('ready for qc'):
                                destination_dept = self.env['operating.unit'].sudo().search(
                                    [('name', '=like', 'QC%'),('is_fd_dept','=',False)],limit=1).id
                            elif self.repair_status1.id in self.get_repair_status_info('ready to deliver'):
                                destination_dept = self.env['operating.unit'].search([('is_fd_dept','=',True)],limit=1).id

                            result['context'] = {'default_service_order_id': rec.ids,
                                                 'default_operating_unit_dest_id':destination_dept ,
                                                 'default_destination_type':current_dest_type_state,
                                                 'default_branch_id': self.env.user.branch_id.id,
                                                 'default_operating_unit_id': rec.current_department.id,
                                                 # 'default_custom_operation_transfer': True,
                                                     'default_qa_transfer': True,
                                                 'default_int_dept_transfer_flag': True,
                                                 'default_active_picking': True,
                                                 'default_diagnosis_id': diagnosis_repair.id,
                                                 'default_quality_assurance_id': quality_assurance.id if source_doc == 'delivery_dept' else False,
                                                 'default_picking_type_id': picking_type.id}

                            if self.get_repair_status_info('ready to deliver') and source_doc == 'delivery_dept':
                                existing_stock_picking = self.env['stock.picking'].search([
                                    ('service_order_id', '=', rec.ids),
                                    ('operating_unit_dest_id', '=', rec.departments.id),
                                    ('destination_type', '=', current_dest_type_state),
                                    ('branch_id', '=', self.env.user.branch_id.id),
                                    ('operating_unit_id', '=', rec.departments.id),
                                    ('qa_transfer', '=', True),
                                    ('int_dept_transfer_flag', '=', True),
                                    ('active_picking', '=', True),
                                    ('diagnosis_id', '=', diagnosis_repair.id),
                                    ('quality_assurance_id', '=', quality_assurance.id),
                                    ('picking_type_id', '=', picking_type.id),
                                    ('state', '!=', 'cancel'),
                                ])
                                if existing_stock_picking:
                                    tree_view = self.env.ref('usl_service_erp.view_picking_tree_field_service_transfer').id
                                    form_view = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer').id

                                    result['views'] = [(tree_view, 'list'), (form_view, 'form')]
                                    result['view_mode'] = 'list,form'
                                    result['domain'] = [('id', 'in', common_pickings.ids)]
                                    result['context'] = {
                                        'search_default_service_order_id': rec.ids,
                                        'default_service_order_id': rec.ids,
                                    }
                                    return result

                            res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
                            form_view = [(res and res.id or False, 'form')]
                            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                           view != 'form']
                            if self.get_repair_status_info('ready for qc'):
                                diagnosis_repair.write({'is_hide_transfer_to_qa': True})
                            if self.get_repair_status_info('ready to deliver') and source_doc == 'delivery_dept':
                                quality_assurance.write({'is_hide_transfer_to_department': True})
                        else:
                            raise ValidationError("Transfer is not applicable for Current Repair Status ")
                        # result['context']
                    return result
        # else:
        #     raise ValidationError("Tranfer is not applicable for Current Reapir Status ")

    def compute_job_count(self):
        j_count = 0
        for record in self:
            j_count = self.env['onsite.engr.board'].search_count([('service_order', '=', record.id)])
            record.job_count = j_count

    def _compute_is_onsite_service_complete(self):
        for rec in self:
            onsite_jobs = rec.env['onsite.engr.board'].search([('service_order', '=', rec.id)])
            onsite_complete_state = rec.env['repair.status'].search([('repair_status', '=like', 'Onsite Support Complete%'),
                 ('transection_type', '=',rec.env['transection.type'].search([('name', '=like', 'Onsite Support Complete%')]).id)])
            if rec.repair_status1 == onsite_complete_state and any(job.state == 'delivered' for job in onsite_jobs):
                rec.is_onsite_service_complete = 'complete'
            else:
                rec.is_onsite_service_complete = 'incomplete'

    def create_loaner_unit(self):
        for rec in self:
            if rec.state == 'confirm':
                self.env['loaner.unit'].create({
                    'serial_number': rec.imei_no,
                    'model_id': rec.imei_no,
                    'customer_id': rec.customer_id.id,
                })
    def action_skip_invoice(self):
        for rec in self:
            rec.skip_bill = True

class ResUsers(models.Model):
    _inherit = "res.users"
    _rec_name = "name"

    task_count = fields.Integer(string='Task Count', compute='_compute_task_count', tracking=True)

    def _compute_task_count(self):
        for rec in self:
            task_count = self.env['diagnosis.repair'].search_count(
                ['&', '&', ('engineer', '=', rec.name), ('state', '!=', 'approved'), ('test1', '!=', True)
                 ])
            rec.task_count = task_count

    def name_get(self):
        list = []
        for rec in self:
            name = str(rec.name) + ' ' + '(' + str(rec.task_count) + ')'
            list.append((rec.id, name))
        return list

    def _get_domain(self):
        for rec in self:
            if rec.has_group('usl_service_erp.group_service_manager'):
                return []
            elif rec.has_group('usl_service_erp.group_service_engineer'):
                return [('diagnosis_repair_lines_ids.engineer', '=', rec.id)]
            elif rec.has_group('usl_service_erp.group_QA_engineer'):
                return []
            else:
                return [('diagnosis_repair_lines_ids.engineer', '=', 0)]

    def get_so_domain(self):
        logged_user_allowed_branches = self.env.user.branch_ids
        if logged_user_allowed_branches:
            return [('branch_name', 'in', logged_user_allowed_branches.ids)]
        else:
            return [('branch_name', '=', 0)]

    # @api.model
    # def fetch_sale_eerna_data(self, imei_no=None):
    #     if not imei_no:
    #         raise exceptions.UserError("No IMEI numbers provided.")
    #     url = 'http://172.17.15.122:8053/api/get_invoice_by_serial'
    #
    #     for imei_no in imei_no:
    #         payload = {
    #             "page": 1,
    #             "limit": 1,
    #             "imei_no": imei_no,
    #         }
    #         response = requests.post(url, json=payload)
    #
    #         if response.status_code == 200:
    #             data = response.json().get('data', [])
    #             if not data:
    #                 raise exceptions.UserError(f"No data found in the API response for IMEI number: {imei_no}.")
    #
    #             for item in data:
    #                     self.create({
    #                         'product_id': item.get('product_id'),
    #                         'customer_id': ','.join(item.get('customer_id', [])),
    #                         'invoice': item.get('invoice_id'),
    #                         'warranty_status': 'Under Warranty',
    #                     })
    #         else:
    #             raise exceptions.UserError(
    #                 f"Failed to fetch data from API for IMEI number: {imei_no}. Status code: {response.status_code}")


class SymptomsLines(models.Model):
    _name = "symptoms.lines"
    _description = "Symptoms Lines"

    sl_no = fields.Integer(string='SLN.')
    symptoms = fields.Many2one('symptoms.type', string="Symptoms")
    reason = fields.Many2one("reasons.type", string="Reason")
    order_id = fields.Many2one('field.service', string="Order")

    @api.constrains('order_id', 'symptoms')
    def _check_unique_symptoms(self):
        for record in self:
            if record.symptoms and record.order_id:
                existing = self.search([
                    ('order_id', '=', record.order_id.id),
                    ('symptoms', '=', record.symptoms.id),
                    ('id', '!=', record.id)
                ])
                if existing:
                    raise ValidationError(f"Please remove duplicate symptom. '{record.symptoms.symptom}' already exists for this service order!")


class SpecialNotes(models.Model):
    _name = "special.notes"
    _description = "Special Notes"

    sl_no = fields.Integer(string='SLN.', tracking=True)
    wui = fields.Char(string="Operating System User")
    wup = fields.Char(string="Operating System Password")
    bui = fields.Char(string="BIOS User Id")
    bup = fields.Char(string="BIOS Password")
    order_id = fields.Many2one('field.service', string="Order")



class AdditionalItem(models.Model):
    _name = 'additional.items'

    item_id = fields.Many2one('product.product', string='Item', domain="[('is_addons_part', '=', True)]")
    qty = fields.Float(default=1, string='Quantity')
    remarks = fields.Text(string='Remarks')
    order_id = fields.Many2one('field.service')