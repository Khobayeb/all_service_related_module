from email.policy import default
from odoo.exceptions import UserError
from pyarrow import string
import requests, re
from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError

class QualityAssuranceEngineer(models.Model):
    _name = 'quality.assurance'
    _description = 'Quality Assurance'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = "name"
    _order = 'name desc'

    name = fields.Char(string='Quality Assurance No', required=True, copy=False, readonly=True,
                       default=lambda self: _('New'))
    order_id = fields.Many2one('field.service', string="Service Order", readonly=True, tracking=True)
    order_no = fields.Char(related='order_id.order_no', string="Order No", store=True)
    qc_category_lines = fields.One2many('quality.assurance.category.lines', 'qc_id', string='QC Check List')
    order_date = fields.Datetime(related='order_id.order_date',store=True,string="Order Date",readonly=True, tracking=True)
    retail = fields.Many2one(
        'res.partner',
        related='order_id.retail',store=True,
        string='Dealer/Retail',  tracking=True)
    communication_media = fields.Many2one('communication.media', related='order_id.communication_media',string='Communication Media',store=True,tracking=True)
    service_type = fields.Many2one('service.type', related='order_id.service_type',string='Service Type',store=True, tracking=True)
    imei_no = fields.Char(string='IMEI/Serial No',related='order_id.imei_no',store=True, readonly=False,
                          state={'draft': [('readonly', False)]})
    product_id = fields.Many2one('product.product',related='order_id.product_id',store=True, string="Product", readonly=True,
                                 state={'draft': [('readonly', False)]}, tracking=True)
    invoice = fields.Char(string='Invoice No',related='order_id.invoice',store=True,readonly=True, state={'draft': [('readonly', False)]}, tracking=True)
    in_attachment = fields.Binary(string='Invoice Attachment',related='order_id.in_attachment',store=True, tracking=True)
    p_date = fields.Date(string='POP Date', related='order_id.p_date',store=True, tracking=True)
    customer_id = fields.Many2one('res.partner',related='order_id.customer_id',store=True, string='Customer', readonly=True,state={'draft': [('readonly', False)]}, tracking=True)
    warranty_status = fields.Many2one('warranty.status',related='order_id.warranty_status',store=True, string=' Warranty Status', tracking=True)
    warranty_expiry_date_l = fields.Date(string='Warranty Expiry Date(L)', related='order_id.warranty_expiry_date_l',store=True,state={'draft': [('readonly', False)]}, readonly=True)
    warranty_expiry_date_p = fields.Date(string='Warranty Expiry Date(P)',related='order_id.warranty_expiry_date_p',store=True, readonly=True,state={'draft': [('readonly', False)]})
    warranty_void_reason_1 = fields.Many2one('warranty.void.reason',related='order_id.warranty_void_reason_1',store=True,string="Warranty Void Reason", tracking=True)
    guaranty_expiry_date = fields.Date(string='Guarantee Expiry Date',related='order_id.guaranty_expiry_date',store=True)
    departments = fields.Many2one('operating.unit', string='Department', tracking=True,related='order_id.departments',store=True, )
    origin_department = fields.Many2one('operating.unit',related='order_id.origin_department',store=True, string='Department', tracking=True)
    priority_lavel_duration = fields.Char(string='Priority Level Duration',related='order_id.priority_lavel_duration',store=True, tracking=True)
    phone = fields.Char(string='Phone', tracking=True, related='order_id.phone',store=True)
    priority = fields.Selection([
        ('0', 'Normal'),
        ('1', 'Low'),
        ('2', 'High'),
        ('3', 'Very High')], string="Priority", tracking=True,related='order_id.priority',store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('service_for_approval', 'Submitted For Approval'),
        ('approval', 'Approved'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Canceled'),
    ], default='draft', string="Status",related='order_id.state',store=True)

    priority_levels = fields.Many2one('field.service.priority.level', string='Priority Level', tracking=True,related='order_id.priority_levels',store=True)
    p_delivery_date = fields.Date(string='Possible Delivery Date', tracking=True,related='order_id.p_delivery_date',store=True)
    customer_remark = fields.Html(string='Customer Remark', tracking=True,related='order_id.customer_remark',store=True)
    remark = fields.Html(string='Remark', tracking=True,related='order_id.remark',store=True)
    symptoms_lines_ids = fields.One2many('symptoms.lines', 'order_id', string="Symptoms", tracking=True, compute='_compute_symptoms_lines_ids')

    qa_eng = fields.Many2many('res.users',compute='_get_qa_engnr')

    def _get_qa_engnr(self):
        val = []
        for rec in self:

            rec.qa_eng = self.env['assign.qa.engineer.line'].search([('quality_assurance_id', '=', rec.id)]).engineer_name.ids




    @api.depends('symptoms_lines_id')
    def _compute_symptoms_lines_ids(self):
        for record in self:
            record.symptoms_lines_ids = record.order_id.symptoms_lines_ids

    symptoms_lines_id = fields.Many2one('symptoms.lines', string="Symptoms", tracking=True)
    assign_qa_engineer_id = fields.Many2one('assign.qa.engineer')
    qa_details_ids = fields.One2many('quality.assurance.details.lines', 'quality_assurance_id', store=True, string='QA Details',
                                     readonly=False)
    item_receive_branch = fields.Many2one('res.branch', string='Item Receive Branch', tracking=True,related='order_id.item_receive_branch',store=True)
    branch_id = fields.Many2one('res.branch',  tracking=True,related='order_id.branch_name',store=True)
    qa = fields.Boolean(string="QA")
    origin_branch = fields.Many2one('res.branch', related='order_id.origin_branch',store=True)
    product_receive_date = fields.Date(string='Product Receive Date', tracking=True,related='order_id.product_receive_date',store=True)
    diagnosis_repair = fields.Many2one('diagnosis.repair',string="Diagnosis Reppair")
    engineer = fields.Many2one('res.users', string="Engineer", domain=lambda self: self._get_user_domain())
    #                            readonly=True)
    current_repair_status = fields.Many2one('repair.status', related='order_id.repair_status1',
                                            string='Current Repair Status',
                                             readonly=True)
    repair_status_id = fields.Many2one('repair.status', domain="[('id','in',compute_current_repair_status)]")
    transection_type = fields.Many2one('transection.type', related="repair_status_id.transection_type")
    compute_current_repair_status = fields.Many2many('repair.status', compute="_set_current_repair_status")
    qc_category_list = fields.Many2one('qc.category', string='QC Category')
    qc_remark = fields.Text(string="QC Remark")
    consumption_details_ids = fields.One2many('consumption.details.history', 'quality_id',
                                              string='Consumption Details',
                                              readonly=False)
    repair_details_ids = fields.One2many('diagnosis.details.history', 'qa_id',
                                         string='Repair Details',
                                         readonly=False)

    assigne_qa_engnr_ids = fields.Many2many('res.users', string="Engineer Name")
    transfer_status=fields.Char(compute='get_transfer_status', string='Transfer Status')
    user_permission = fields.Boolean(default=False,compute='get_parmission', store=True)
    qa_completion=fields.Boolean(defalut=False)
    current_repair_status_name = fields.Char(compute='_get_current_repair_status')
    is_ready_for_delivery = fields.Boolean('Is ready for delivery', compute='_compute_is_ready_for_delivery')
    ready_to_del_date = fields.Datetime(string="ready tp delivery date")
    addons_ids = fields.One2many('additional.items.qa', 'qa_id', string="Addons")
    special_notes_ids = fields.One2many('special.items.qa', 'qa_id', string="Special Note")
    is_hide_transfer_to_department = fields.Boolean(default=False)

    @api.onchange('repair_status_id')
    def _onchange_repair_status_id(self):
        for rec in self:
            if rec.repair_status_id.repair_status == 'Ready To Deliver':
                blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
                diagnosis_blank_eng_record = blank__eng_record.filtered(
                    lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments.id == self.order_id.departments.id
                              and x.engineer_id.order_id.product_category.id == self.diagnosis_repair.order_id.product_category.id)  # Final All Without Eng Lines in Diagnosis

                blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
                qa_blank_eng_record = blank__eng_record_qa.filtered(
                    lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments.id == self.order_id.departments.id
                              and x.engineer_id.order_id.product_category.id == self.diagnosis_repair.order_id.product_category.id)  # Final All Without Eng Lines in QA

                # operating_unit_ids = rec.repair_details_ids.engineer.operating_unit_ids
                allocate_success = False
                # For QA Eng Check And Assign Engineer
                if qa_blank_eng_record:
                    group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
                    # engineer_ids = self.env['engineer.work.load'].search([
                    #     ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
                    #     ('is_active', '=', True)
                    # ])
                    # can_allocate_qa = rec.engineer.id in engineer_ids.user_ids.ids
                    if not allocate_success:
                        repair_status = self.env['repair.status'].search([
                            ('repair_status', '=ilike', 'QA Assigned%'),
                            ('transection_type', '=',
                             self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                        ])
                        qa_blank_eng_record[0].engineer_name = rec.engineer.id
                        qa_blank_eng_record[0].order_id.write({'repair_status1' : repair_status.id})
                        allocate_success = True

                # # Finding the Workload Assign to the Service Engineer and the specific department
                # if diagnosis_blank_eng_record and not allocate_success:
                #     # group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
                #     # engineer_ids = self.env['engineer.work.load'].search([
                #     #     ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
                #     #     ('is_active', '=', True)
                #     # ])
                #     # can_allocate = self.engineer.id in engineer_ids.user_ids.ids
                #
                #     if not allocate_success and rec.engineer.has_group('usl_service_erp.group_service_engineer'):
                #         qa_blank_eng_record[0].engineer_name = rec.engineer.id
                #         allocate_success = True



    # def _compute_ready_to_del_date(self):
    #     repair_status = self.env['repair.status'].search([
    #         ('repair_status', '=ilike', 'Ready To Deliver%'),
    #         ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Ready To Deliver%')]).id)
    #     ])
    #     for rec in self :
    #         if rec.repair_status_id.id == repair_status.id:
    #             ready_to_del_date


    def _get_ready_to_deliver_status(self):
        """Helper function to fetch 'Ready To Deliver%' repair status."""
        return self.env['repair.status'].search([
            ('repair_status', '=ilike', 'Ready To Deliver%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Ready To Deliver%')], limit=1).id)
        ], limit=1)


    @api.depends('repair_status_id')
    def _compute_is_ready_for_delivery(self):
        """Compute is_ready_for_delivery and set ready_to_del_date if status becomes True."""
        ready_status = self._get_ready_to_deliver_status()

        for rec in self:
            was_ready = rec.is_ready_for_delivery  # Store previous value
            is_now_ready = rec.repair_status_id.id == ready_status.id

            rec.is_ready_for_delivery = is_now_ready

            qa_return_id = self.env['repair.status'].search([
            ('repair_status', '=ilike', 'QA Return%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'QA Return%')], limit=1).id)], limit=1)

            if qa_return_id.id == rec.repair_status_id.id:
                rec.is_ready_for_delivery = True

            replace_id = self.env['repair.status'].search([('unique_code', '=', 'replaced')], limit=1)

            if replace_id.id == rec.repair_status_id.id:
                rec.is_ready_for_delivery = True

            # Check if the state changed from False to True
            if not was_ready and is_now_ready:
                rec.ready_to_del_date = datetime.now()
            elif not is_now_ready:
                rec.ready_to_del_date = False

    @api.depends('repair_status_id')
    def _get_current_repair_status(self):
        for rec in self:
            rec.current_repair_status_name=self.repair_status_id.transection_type.name

    def qa_transfer(self):
        qa_return_id = self.env['repair.status'].search([
            ('repair_status', '=ilike', 'QA Return%'),
            ('transection_type', '=',
             self.env['transection.type'].search([('name', '=ilike', 'QA Return%')], limit=1).id)], limit=1)
        trans_typ_replace = self.env['transection.type'].search([('name', '=', 'Replacement')],limit=1)
        qa_replace_id=None
        if trans_typ_replace:
            qa_replace_id = self.env['repair.status'].search([('transection_type', '=', trans_typ_replace.id)])
        picking = self.env['stock.picking'].sudo().search(
            [('service_order_id', '=', self.order_no), ('qa_transfer', '=', True)])
        for rec in self:
            # if rec.repair_status_id.id == qa_replace_id.id:


            if rec.repair_status_id.id == qa_return_id.id or ( qa_replace_id and rec.repair_status_id.id == qa_replace_id.id):

                picking_type_id = self.env['stock.warehouse'].search([
                    ('branch_id', '=', picking.transfer_to_branch.id),('operating_unit_id', '=', None),
                    ('is_returnable_warehouse', '=', True)
                ],limit=1).int_type_id
                result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_order_transfer')
                qa_dept_return_id = self.env['repair.status'].search([
                    ('repair_status', '=ilike', 'Transfer From QC Department(QA Return)%'),
                    ('transection_type', '=',
                     self.env['transection.type'].search([('name', '=ilike', 'Transfer From QC (QA Return)%')], limit=1).id)], limit=1)
                picking_ids = self.env['stock.picking'].search([
                    ('picking_type_code', '=', 'internal'),
                    ('destination_type', '=', qa_dept_return_id.id),
                    ('qa_return_transfer_flag', '=', True),
                    ('service_order_id', '=', rec.ids)
                ])

                if picking_ids:
                    result['domain'] = [('id', 'in', picking_ids.ids)]
                else:
                    # result['context'] = {'default_service_order_id': rec.order_id.ids,
                    #                      'default_operating_unit_dest_id': picking.operating_unit_id.id,
                    #                      'default_destination_type': qa_dept_return_id.id,
                    #                      'default_branch_id': picking.transfer_to_branch.id,
                    #                      'default_transfer_to_branch': picking.branch_id.id,
                    #                      'default_operating_unit_id': picking.operating_unit_dest_id.id,
                    #                      'default_location_dest_id': picking.location_id.id,
                    #                      # 'default_custom_operation_transfer': True,
                    #                      'default_qa_return_transfer_flag': True,
                    #                      'default_picking_type_id': picking_type_id.id}
                    context_data = {
                        'default_service_order_id': rec.order_id.ids,
                                         'default_operating_unit_dest_id': picking.operating_unit_id.id,
                                         'default_destination_type': qa_dept_return_id.id,
                                         'default_branch_id': picking.transfer_to_branch.id,
                                         'default_transfer_to_branch': picking.branch_id.id,
                                         'default_operating_unit_id': picking.operating_unit_dest_id.id,
                                         'default_location_dest_id': picking.location_id.id,
                                         # 'default_custom_operation_transfer': True,
                                         'default_qa_return_transfer_flag': True,
                                         'default_picking_type_id': picking_type_id.id
                    }

                    # **If repair status is 'Replaced', add replaced product lines**
                    if rec.repair_status_id.id == qa_replace_id.id:
                        replaced_lines = picking.replaced_product_lines
                        alt_product = self.env['quality.assurance.details.lines'].search([
                        ('order_id', '=', rec.order_id.id),
                        ])
                        context_data['default_replaced_product_lines'] = [(0, 0, {
                            'product_id': rec.product_id.id,
                            # 'alternative_product_ids': [(6, 0, line.alternative_product_ids.ids)],
                            'alternate_product':alt_product.alternate_product.id,
                            # 'product_uom_qty': 1,
                            # 'quantity_done': line.quantity_done,
                            # 'product_uom': line.product_uom.id,
                            # 'product_flag': line.product_flag,
                            'location_id': picking.location_id.id,
                            'location_dest_id': picking.location_dest_id.id,
                        }) ]

                    result['context'] = context_data

                    res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
                    form_view = [(res and res.id or False, 'form')]
                    result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                                   view != 'form']
                    result['context']
                return result
            else:
                return self.order_id.internal_dept_transfer_button(source_doc='delivery_dept')

    # def action_qa_assign(self):
    #     for rec in self:
    #         qa_details_lines = self.env['quality.assurance']
    #         qa_details_lines |= self.env['quality.assurance.details.lines'].sudo().search([
    #             ('order_id', '=', rec.order_id.id),
    #             ('qa_status', '!=', 'qa_return'),
    #         ]).mapped('quality_assurance_id')
    #         for qal in qa_details_lines:
    #             picking = self.env['stock.picking'].sudo().search(
    #                 [('service_order_id', '=', qal.order_id.id), ('active_picking', '=', True)])
    #             if picking and picking.state == 'done':
    #                 val_list = []
    #                   vals = (0, 0, {
    #                       'engineer_name': self.env.user.id,
    #                       'order_id': self.order_id.id
    #                   })
    #                  val_list.append(vals)
    #                 engnr = self.env['assign.qa.engineer'].create({
    #                     'order_id': qal.order_id.id,
    #                     'quality_id': qal.id,
    #                     'diagnosis_repair_id': qal.diagnosis_repair.id,
    #                     'assign_qa_engineer_lines_ids': val_list,
    #                     'self_qa_assign': True
    #                 })
    #                 qal.qa = True
    #                 qal.order_id.qa = True
    #                 return qal.qa
    #             else:
    #                 raise ValidationError('QA is not transfered or recieved')

    def action_qa_assign(self):
        picking = self.env['stock.picking'].sudo().search([
            ('service_order_id', 'in', [self.order_id.id]),
            ('active_picking', '=', True)
        ])
        qa_eng = self.env['assign.qa.engineer.line'].search([('quality_assurance_id', '=', self.id)])
        if not qa_eng:
            if picking and picking.state == 'done':

                val_list = []
                vals = (0, 0, {
                    'engineer_name': self.env.user.id,
                    'quality_assurance_id':self.id,
                    'order_id': self.order_id.id
                })
                val_list.append(vals)
                engnr = self.env['assign.qa.engineer'].create({
                    'order_id': self.order_id.id,
                    'quality_id': self.id,
                    'diagnosis_repair_id': self.diagnosis_repair.id,
                    'assign_qa_engineer_lines_ids':val_list,
                    'self_qa_assign':True
                })
                self.qa = True
                self.order_id.qa=True
                return self.qa
            else:
                raise ValidationError('QA is not transfered or recieved')

    @api.depends('repair_status_id', 'order_id', 'assigne_qa_engnr_ids')
    def get_parmission(self):
        if self.env.user.id in self.assigne_qa_engnr_ids.ids:
            self.user_permission=True
        else:
            if self.env.user.has_group('usl_service_erp.group_service_manager'):
                self.user_permission = True
            else:
                self.user_permission = False




    def _quality_assurance_kanban_view_render(self):
        form_id = self.env.ref("usl_service_erp.view_quality_assurance_form")
        kanban_id = self.env.ref("usl_service_erp.view_quality_assurance_kanban")
        status_ids=self.order_id.get_repair_status_info('ready for qc','qa assigned','under qc','qa return','ready to deliver','Replaced')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quality Assurance',
            'view_type': 'form',
            'view_mode': 'kanban,form',
            'res_model': 'quality.assurance',
            'domain': [
                ('repair_status_id', 'in', status_ids),
                ('user_permission','=',True),
                ('qa_completion', '=', False),
                ('branch_id', '=', self.env.user.branch_id.id)],
            'views': [(kanban_id.id, 'kanban'), (form_id.id, 'form')],
            # 'context': {'default_qa_flag1': True},
            'target': 'current'
        }


    def get_transfer_status(self):
        for rec in self:
            picking=rec.transfer_status=rec.env['stock.picking'].sudo().search([('service_order_id','=',rec.order_id.id),('active_picking','=',True)],limit=1)
            if picking:
                rec.transfer_status=picking.state
            else:
                rec.transfer_status = 'No Transfer Order'





    @api.onchange('qc_category_list')
    def _onchange_qc_category_list(self):
        if self.qc_category_list:
            qc_check = self.env['qc.category'].search([('id', '=', self.qc_category_list.id)])
            if qc_check.id != False:
                self.qc_category_lines = [(5, 0, 0)]
                for i in qc_check.category_ids:
                    val_list = []
                    vals = (0, 0, {
                        'description1': i.name,
                        'name': qc_check.category,
                    })
                    val_list.append(vals)
                    self.qc_category_lines = val_list


    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        # Call the original read_group method
        res = super(QualityAssuranceEngineer, self).read_group(domain, fields, groupby, offset=offset, limit=limit,
                                                      orderby=orderby,
                                                      lazy=lazy)

        # Check if the groupby is on repair_status_id
        if 'repair_status_id' in groupby:
            # Fetch all statuses from the 'repair.status' model and order by the desired field (e.g., 'sequence')
            all_statuses = self.env['repair.status'].search([('is_qa', '=', True)],
                                                            order='sequence asc')  # Assuming 'sequence' is a field in repair.status

            # Map the result with the existing data
            existing_group_ids = [group['repair_status_id'][0] for group in res if group['repair_status_id']]

            # Loop over all statuses and append the ones that don't exist in the result
            for status in all_statuses:
                for line in res:
                    if isinstance(line['repair_status_id'], tuple) and line['repair_status_id'][0] == status.id:
                        line['sequence'] = status.sequence
            for status in all_statuses:
                if status.id not in existing_group_ids:
                    # Append empty group
                    res.append({
                        'repair_status_id': (status.id, status.repair_status),  # Assign correct status name
                        '__count': 0,  # No records for this group
                        'sequence': status.sequence,
                    })
            res = sorted(res, key=lambda group: group.get('sequence', 0))

        return res





    @api.depends('engineer')
    def _set_current_repair_status(self):
        self.compute_current_repair_status = self.env['repair.status'].sudo().search(
            [('is_qa', '=', True)]).ids


    def _get_user_domain(self):
        all_users = self.env['res.users'].sudo().search([])
        get_users = self.env.ref("usl_service_erp.group_service_engineer").users
        if not isinstance(get_users, bool) and get_users:
            domain = [('id', 'in', get_users.ids)]
        else:
            domain = [('id', 'in', all_users.ids)]
        return domain


    @api.model
    def create(self, vals):
        res = super(QualityAssuranceEngineer, self).create(vals)
        if vals.get('name', _('New')) == _('New'):
            res.name = self.env['ir.sequence'].next_by_code('quality.assurance') or _('New')

        return res

    def write(self, vals):
        all_complete = False
        values = self._prepare_lines_from_services(self.order_id)
        # Only update if not already in vals
        if 'addons_ids' not in vals:
            vals['addons_ids'] = values.get('addons_ids', [(5, 0, 0)])
        if 'special_notes_ids' not in vals:
            vals['special_notes_ids'] = values.get('special_notes_ids', [(5, 0, 0)])
        diagnosis_id = self.qa_details_ids[0].diagnosis_repair_lines_id.diagnosis_repair or False
        if not vals.get('repair_status_id'):
            if vals.get('qa_details_ids'):
                if all(rec[2].get('qa_status') == 'complete' for rec in vals.get('qa_details_ids', []) if
                       isinstance(rec, tuple) and len(rec) > 2 and isinstance(rec[2], dict)):
                    all_complete = True

                for rec in vals['qa_details_ids']:
                    quality_assurance_line_id=self.env['quality.assurance.details.lines'].search([('id','=',rec[1])])

                    for qa_line in quality_assurance_line_id:
                        qa_comments=qa_line.qa_comments
                        qa_status=qa_line.qa_status
                        if rec[2] and 'qa_status' in rec[2].keys():
                            qa_status= rec[2]['qa_status']
                        if rec[2] and 'qa_comments' in rec[2].keys():
                            qa_comments= rec[2]['qa_comments']
                        qa_line.diagnosis_repair_lines_id.write({
                            'qa_comments':qa_comments,
                            'qa_status': qa_status
                        })

                l=[]
                for r in vals['qa_details_ids']:
                    if r[2] and 'qa_status' in r[2]:
                        l.append(r[2]['qa_status'])
                # if all(value == 'complete' for value in l):
                #     ready_status = self.env['repair.status'].sudo().search(
                #         [('repair_status', '=ilike', 'Ready To Deliver')], limit=1)
                #     self.repair_status_id = ready_status.id
                #     self.order_id.repair_status1 = ready_status.id
                if any(x in ('qa_return') for x in l):
                    self.order_id.repair_status1 = self.order_id.get_repair_status_info('qa return')[0]
                    self.repair_status_id = self.order_id.get_repair_status_info('qa return')[0]
                    diagnosis_id.qa_flag = True
                    assign_eng_lines = self.env['assign.engineer.details'].sudo().search([('order_id', '=',  self.order_id.id)]).assign_engineer_lines_ids
                    for line in assign_eng_lines:
                        line.is_qa1 = True
                        line.qa_result =  self.order_id.get_repair_status_info('qa return')[0]

                    diagnosis_id.repair_status_id = self.order_id.get_repair_status_info('qa return')[0]
                    diagnosis_id.qa_flag = False
                    self.order_id.qa=False
                #arnob
                elif any(x in ('completed') for x in l):
                    if self.order_id.warranty_status.is_warranty == False :
                        repair_line = self.env['diagnosis.repair.lines'].search(
                            [('diagnosis_repair', '=', self.diagnosis_repair.id)])
                        for line in repair_line:
                            if line.diagnosis_status in ('not_possible', 'product_not_available'):
                                rep_stat = self.env['repair.status'].search([('unique_code', '=', 'replaced')], limit=1)
                                self.order_id.repair_status1 = rep_stat.id
                                self.repair_status_id = rep_stat.id
                                diagnosis_id.qa_flag = True
                                diagnosis_id.repair_status_id = rep_stat.id
                                diagnosis_id.qa_flag = False
                                self.order_id.qa = False
                    else:
                        self.order_id.repair_status1 = self.order_id.get_repair_status_info('ready to deliver')[0]
                        self.repair_status_id = self.order_id.get_repair_status_info('ready to deliver')[0]
                        diagnosis_id.qa_flag = True
                        diagnosis_id.repair_status_id = self.order_id.get_repair_status_info('ready to deliver')[0]
                        diagnosis_id.qa_flag = False
                        self.order_id.qa = False

        else:
            repair_status_list=self.order_id.get_repair_status_info('ready for qc','qa assigned','under qc','qa return','ready to deliver','replaced')
            status_list=list(dict.fromkeys([self.env['repair.status'].search([('id', '=', i)]).sequence for i in repair_status_list]))
            state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
            latest_status = self.repair_status_id.sorted(lambda r: r.create_date)[-1]
            cur_idx = status_list.index(latest_status.sequence)
            # cur_idx=status_list.index(self.repair_status_id.sequence)
            new_idx=status_list.index(state.sequence)
            # if self.repair_status_id.sequence in status_list and new_idx-cur_idx>1 or new_idx-cur_idx<=0:
            if (self.repair_status_id.sequence in status_list and (new_idx-cur_idx>1 or new_idx-cur_idx<=0)) and (self.repair_status_id.unique_code if self.repair_status_id.unique_code else 'a') != 'replaced':
               return
                # raise ValidationError(
                #     _('You can not go to ' + (state.transection_type.name if state.transection_type else 'this')   + ' repair status  from ' + self.repair_status_id.transection_type.name))
            else:
                if self.order_id.get_repair_status_info('qa assigned')[0] == state.id and self.qa==False:
                    self.action_qa_assign()
                if self.order_id.repair_status1.id in self.order_id.get_repair_status_info('under qc'):
                    l=[x.qa_status for x in self.qa_details_ids]
                    if any(x in ('pending','progress','cancel') for x in l):
                        raise ValidationError('Some processes are incomplete')
                    else:
                        for rec in self.qa_details_ids:
                            quality_assurance_line_id = self.env['quality.assurance.details.lines'].search(
                                [('id', '=', rec.ids)])
                            rec.qa_delivery_date = fields.date.today()
                            for qa_line in quality_assurance_line_id:
                                qa_line.diagnosis_repair_lines_id.write({
                                    'qa_comments': rec.qa_comments,
                                    'qa_status': rec.qa_status
                                })
                            rec.qa_delivery_date = fields.date.today()
                self.order_id.repair_status1 = vals.get('repair_status_id')
                diagnosis_id.qa_flag = True
                diagnosis_id.repair_status_id = vals.get('repair_status_id')
                diagnosis_id.qa_flag = False




        qa_rec =  super(QualityAssuranceEngineer,self).write(vals)
        if all_complete:
            get_wanted_repair_status = self.env['repair.status'].search([
            ('repair_status', '=ilike', 'Ready To Deliver%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Ready To Deliver%')], limit=1).id)
            ], limit=1)
            # self.repair_status_id = get_wanted_repair_status.id
            # if self.qa_details_ids.qa_status == 'qa_return':
            if any(line.qa_status == 'qa_return' for line in self.qa_details_ids):
                get_wanted_repair_status = self.env['repair.status'].search([
            ('repair_status', '=ilike', 'QA Return%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'QA Return%')], limit=1).id)], limit=1)
                self.order_id.write({'repair_status1': get_wanted_repair_status.id})
            # if self.qa_details_ids.qa_status == 'complete':
            if all(line.qa_status == 'complete' for line in self.qa_details_ids):
                self.order_id.write({'repair_status1': get_wanted_repair_status.id})
        return qa_rec

    def _prepare_lines_from_services(self, service_orders):
        """Accept multiple service_order records, return combined lines."""
        addons_lines = [(5, 0, 0)]
        special_notes_ids = [(5, 0, 0)]

        # Loop over all service orders
        for service_order in service_orders:
            # Addons lines for this service_order
            addons = self.env['additional.items'].sudo().search([('order_id', '=', service_order.ids[0])])
            for addons in addons:
                addons_lines.append((0, 0, {
                    'order_id': addons.order_id.id,
                    'item_id': addons.item_id.id,
                    'qty': addons.qty,
                    'remarks': addons.remarks,
                }))

            # Special Note for this service_order
            notes = self.env['special.notes'].sudo().search([('order_id', '=', service_order.ids[0])])
            for notes in notes:
                special_notes_ids.append((0, 0, {
                    'order_id': notes.order_id.id,
                    'wui': notes.wui,
                    'wup': notes.wup,
                    'bui': notes.bui,
                    'bup': notes.bup,
                }))

        return {
            'addons_ids': addons_lines,
            'special_notes_ids': special_notes_ids,
        }

class QualityAssuranceDetailsLines(models.Model):
    _name = "quality.assurance.details.lines"
    _description = "Quality Assurance Details Lines"
    order_id = fields.Many2one('field.service', string="Service Order", readonly=True, tracking=True,store=True,related="diagnosis_repair_id.order_id")
    product_id = fields.Many2one('product.product', readonly=False, string="Part", store=True, related='diagnosis_repair_lines_id.part')
    warranty_status = fields.Many2one('warranty.status', readonly=False)
    alternative_product_ids = fields.Many2many(
        'product.product', 'qadl_replace_pp', string="Alternative Products", compute="_compute_alternative_products"
    )
    alternate_product = fields.Many2one('product.product', string="Alternate Product",
                                         domain="[('id', 'in', alternative_product_ids)]")

    @api.depends('product_id')
    def _compute_alternative_products(self):
        for record in self:
            # if record.order_id.product_id:
            #     alternative_products = record.order_id.product_id.product_tmpl_id.alternative_product_ids.mapped('product_variant_ids') or self.env['product.product']
            #     record.alternative_product_ids = alternative_products | record.order_id.product_id
            # else:
            record.alternative_product_ids = False

    problem = fields.Many2one('symptoms.lines', readonly=False)
    diagnosis_date = fields.Date(string="Diagnosis Date",store=True, related='diagnosis_repair_lines_id.diagnosis_date')
    order_date = fields.Date(string="Order Date")
    service_charge = fields.Integer(string="Service Charge")
    total_amount = fields.Integer(string="Total Amount")
    customer_confirmaation = fields.Char(string="Cost")
    # qa_status = fields.Many2one('repair.status', string="QA Status", domain=lambda self: self._get_repair_status(),
    #                             readonly='make_field_readonly',
    #                             ondelete='cascade')
    qa_status = fields.Selection(
        [('pending', 'Pending'), ('progress', 'In Progress'), ('complete', 'Completed'), ('cancel', 'Cancelled'),('qa_return', 'QA Return')],
        string="QA Status", default='pending')
    remarks = fields.Char(string='remarks')
    task_status = fields.Many2one('repair.status', string="Task Status", ondelete='cascade')
    #  repair_status_name =fields.Char(string="Repair status name")
    #
    # @api.onchange('task_status')
    # def _onchnage_task_status(self):
    #     for rec in self:
    #         if rec.task_status.repair_status:
    #             rec.repair_status_name = rec.task_status.repair_status

    qa_comments = fields.Char(string="QA Comments")
    qa_result = fields.Float(string="QA Result (%)")
    learner_id = fields.Char(string="Learner_id")
    rep_seq = fields.Char(string='Token')

    diagnosis_repair_lines_id = fields.Many2one('diagnosis.repair.lines', string="Diagnosis && Repair Lines",
                                                ondelete='cascade')
    symptoms = fields.Many2one('symptoms.type', string="Symptoms",store=True, related='diagnosis_repair_lines_id.symptoms')
    diagnosis_repair_id = fields.Many2one('diagnosis.repair', string="Diagnosis && Repair", ondelete='cascade',store=True)
    diagnosis_engineer = fields.Many2one('res.users')
    engineer = fields.Many2one('res.users', string="Engineer", ondelete='cascade', related='diagnosis_repair_id.engineer',store=True)
    quality_assurance_id = fields.Many2one('quality.assurance', string='Quality Assurance')
    approval = fields.Boolean(string="Approval")
    qa_remarks = fields.Char(string="Remarks(QA)")
    qc_failed_reason = fields.Many2one('qc.failed.reason', string="Return/Cancel Reason(QA)")
    qa_delivery_date = fields.Datetime(string='QA Delivery Date')
    qa_date = fields.Datetime(string='QA Date')
    create_date = fields.Datetime(string='Create Date')
    qa_flag = fields.Boolean(default=False)
    consumed_part = fields.Many2one('product.product')
    defective_sno = fields.Char(string="Defective CT/Serial No")
    is_tat_failed = fields.Boolean()

    @api.onchange('qa_status')
    def _onchange_qa_status(self):
        if self.qa_status == 'complete':
            ready_status = self.env['repair.status'].sudo().search([('repair_status', '=ilike', 'Ready To Deliver')],limit=1)
            for record in self:
                if record.quality_assurance_id.qa_details_ids and all(line.qa_status == 'complete' for line in record.quality_assurance_id.qa_details_ids):
                    record.quality_assurance_id.write({'repair_status_id':ready_status.id})
                    # query = """update quality_assurance set repair_status_id={}""".format(ready_status.id)
                    # self._cr.execute(query=query)
                    # query = """update field_service set repair_status1={}""".format(ready_status.id)
                    # self._cr.execute(query=query)
                    record.order_id.write({'repair_status1': ready_status.id})
        for rec in self:
            if rec.qa_status == 'complete':
                ready_status = self.env['repair.status'].sudo().search([('repair_status', '=ilike', 'Ready To Deliver')],limit=1)
                # for record in self:
                #     if record.quality_assurance_id.qa_details_ids and all(line.qa_status == 'complete' for line in record.quality_assurance_id.qa_details_ids):
                #         record.quality_assurance_id.write({'repair_status_id':ready_status.id})
                # self.quality_assurance_id.sudo().write({'repair_status_id': ready_status.id})
                # query1 = """update quality_assurance set repair_status_id={}""".format(ready_status.id)
                # self._cr.execute(query=query1)
                # query2 = """update field_service set repair_status1={}""".format(ready_status.id)
                # self._cr.execute(query=query2)
                # self.order_id.sudo().write({'repair_status1': ready_status.id})
                if not ready_status:
                    raise UserError("No 'Ready To Deliver' repair status found!")

                # if rec.quality_assurance_id:
                #     query1 = """update quality_assurance set repair_status_id={} where id ={}""".format(ready_status.id, rec.quality_assurance_id.id)
                #     self._cr.execute(query=query1)
                if rec.quality_assurance_id.ids and rec.quality_assurance_id.ids[0] and isinstance(rec.quality_assurance_id.ids[0], int):
                    query1 = """update quality_assurance set repair_status_id=%s where id =%s"""
                    self._cr.execute(query1, (ready_status.id, rec.quality_assurance_id.ids[0]))
                # else:
                #     raise UserError("No QA record linked!")

                if rec.order_id:
                    rec.order_id.sudo().write({'repair_status1': ready_status.id})
                else:
                    raise UserError("No Order ID found!")
            self._send_sms('ready_for_delivery')
            category_ids = self.quality_assurance_id.product_id.categ_id.ids
            tat_conf_id = self.env['tat.configuration'].search(
                [('conf_type', '=', 'qc'), ('product_category_id', 'in', category_ids)])
            tat_failed_days = abs(fields.Datetime.now() - self.create_date)
            if tat_failed_days.days > tat_conf_id.days:
                self.is_tat_failed = True
            else:
                self.is_tat_failed = False

        if self.qa_status in ['complete', 'cancel', 'qa_return']:
            if self.quality_assurance_id:
                is_replaced = False
                qc_category_lines = self.quality_assurance_id.qc_category_lines
                diagnosis_status = self.quality_assurance_id.repair_details_ids
                for status in diagnosis_status:
                    if status.diagnosis_status in ('not_possible','product_not_available'):
                        is_replaced = True
                    else:
                        is_replaced = False
                if is_replaced == False:
                    if not qc_category_lines:
                        raise ValidationError("Quality Control Check List cannot be empty!")
                if not all(line.checked for line in qc_category_lines):
                    raise ValidationError("All the entries of Quality Control Check List must be checked!")
                self.qa_delivery_date = fields.Date.today()


    def _get_repair_status(self):
        get_repair_status = self.env['repair.status'].sudo().search(
            ['|',
             ('repair_status', '=', 'Ready To Deliver'),
             ('repair_status', '=', 'QA Return')])
        domain = [('id', 'in', get_repair_status.ids)]
        return domain

    def _send_sms(self, source):
        sms_config = self.env['sms.conf'].search(
            [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
             ('company_id', '=', self.env.company.id)])
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = self.order_id.retail.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "
            message = sms_config.message_box_sms.format(
                so_number=self.order_id.order_no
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
                'service_order_id': self.order_id.id,
                'source': source,
                'transaction': self.order_id.order_no,
                'customer_id': self.order_id.retail.id,
                'mobile': self.order_id.retail.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

        else:
            return

    @api.model
    def create(self, vals):
        res = super(QualityAssuranceDetailsLines, self).create(vals)

        for rec in res:
            # rec.diagnosis_repair.order_id.repair_status1 = res.task_status1
            if rec.qa_remarks != False:
                if self.env['remarks.history'].search(
                        [('order_id', '=', rec.quality_assurance_id.order_id.id)]).id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': rec.quality_assurance_id.order_id.id})
                else:
                    remark1 = self.env['remarks.history'].search([('order_id', '=', rec.quality_assurance_id.order_id.id)])
                self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': rec.qa_remarks,
                                                  'remarked_by': self.env.user.id,
                                                  'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                                  'remarked_place': 'Quality Assurance'})
        return res

    def write(self, vals):
        res = super(QualityAssuranceDetailsLines, self).write(vals)
        try:
            if vals['qa_remarks']:
                remarks = self.env['remarks.history'].search([('order_id', '=', self.quality_assurance_id.order_id.id)])
                if remarks.id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': self.quality_assurance_id.order_id.id})
                    self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': self.qa_remarks})
                else:
                    value = []
                    vals = (0, 0, {
                        'remarks': self.qa_remarks,
                        'remark_id': remarks.id,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Quality Assurance',
                    })
                    value.append(vals)
                    remarks.remarks_lines_ids = value
                    return res
        except:
            return res


class QualityCheckListLines(models.Model):
    _name = "quality.assurance.lines"
    _rec_name = "name"
    name = fields.Char(string="Name")
    description1 = fields.Char(string="Description")
    sl_no = fields.Integer(string="serial number")
    description = fields.Many2one("quality.list.lines", name="Description")
    qa_id = fields.Many2one('field.service', string='QA Line')
    checked = fields.Boolean(string="Is Checked")

    qc_id = fields.Many2one('quality.assurance', string='QA Line')

class CategoryCheckListLines(models.Model):
    _name = "quality.assurance.category.lines"
    _rec_name = "name"
    name = fields.Char(string="Name")
    description1 = fields.Char(string="Description")
    sl_no = fields.Integer(string="serial number")
    description = fields.Many2one("qc.category.lines", name="Description")
    qa_id = fields.Many2one('field.service', string='QA Line')
    checked = fields.Boolean(string="Is Checked")
    qc_id = fields.Many2one('quality.assurance', string='QA Line')
    qc_line_remark = fields.Char("QC Remark")

class DiagnosisRepairInherit(models.Model):
    _inherit = 'diagnosis.repair'
    qa_flag=fields.Boolean(default=False)
    qa_return_transfer_flag = fields.Boolean(default=False)
    is_hide_transfer_to_qa = fields.Boolean(default=False)

    def qa_transfer(self):
        # self.custom_operation_transfer = True
        if self.order_id.is_onsite_delivery and not self.order_id.converted_from_onsite_service:
            # If 'is_onsite_delivery' is True, raise a warning message
            raise UserError("Transfer is not valid for onsite service")

        # Otherwise, proceed with the transfer logic
        # if self.complete_job == self.total_job:
        for line in self.diagnosis_repair_lines_ids:
            if line.diagnosis_status not in ('complete','not_possible','product_not_available','forwarded','cancel'):
                raise ValidationError('Your diagnosis process is still incomplete')
            elif self.hide_skip_qc_button:
                self.is_hide_transfer_to_qa = True
                self.hide_transfer_button = False
                return self.order_id.internal_dept_transfer_button()
            else:
                self.is_hide_transfer_to_qa = True
                return self.order_id.internal_dept_transfer_button()

        # else:
        #     raise ValidationError('All diagnosis process is still incomplete')


class DiagnosisDetails(models.Model):

    _name= 'diagnosis.details.history'
    qa_id= fields.Many2one('quality.assurance',string='Quality Assurance')
    diagnosis_repair_id = fields.Many2one('diagnosis.repair')
    diagnosis_repair_lines_id = fields.Many2one('diagnosis.repair.lines')

    # Link back to the Service Order (SO) via the QA record so that
    # `field.service` can expose these lines directly in its QA view.
    so_id = fields.Many2one(
        'field.service',
        string='Service Order',
        related='qa_id.order_id',
        store=True,
    )

    symptoms = fields.Many2one('symptoms.type', string="Symptoms", related='diagnosis_repair_lines_id.symptoms',store=True)
    diagnosis_date = fields.Date(string="Diagnosis Date", default=fields.Datetime.now, tracking=True,related='diagnosis_repair_lines_id.diagnosis_date',store=True)
    part = fields.Many2one('product.product',related='diagnosis_repair_lines_id.part',store=True)
    engineer = fields.Many2one('res.users', string="Engineer",related='diagnosis_repair_lines_id.engineer',store=True)
    rep_seq = fields.Char(string='Token', related='diagnosis_repair_lines_id.rep_seq',store=True)
    diagnosis_status = fields.Selection(string="Diagnosis Status", related='diagnosis_repair_lines_id.diagnosis_status',strore=True)
    customer_confirmation = fields.Selection(string="Customer Confirmation", related='diagnosis_repair_lines_id.customer_confirmation',strore=True)
    possible_solution = fields.Many2many('possible.solution.lines', string="Possible Solutions", related='diagnosis_repair_lines_id.possible_solution',strore=True)
    engineer_observation = fields.Many2one('engineer.observation', string="Engineer Observation", related='diagnosis_repair_lines_id.engineer_observation',strore=True)
    learner_id = fields.Char(string="Learner ID", related='diagnosis_repair_lines_id.learner_id',strore=True)
    faulty_tag = fields.Char(string="Faulty Tag", related='diagnosis_repair_lines_id.faulty_tag',strore=True)
    remarks = fields.Char(string="Remarks", related='diagnosis_repair_lines_id.remarks',strore=True)
    attach_diagnosis_doc = fields.Binary(string="Attach Diagnosis Doc", related='diagnosis_repair_lines_id.attach_diagnosis_doc',strore=True)
    possible_delivery_date = fields.Date(string="Possible Diagnosis Date", related='diagnosis_repair_lines_id.possible_delivery_date',strore=True)


class ConsumptionDetails(models.Model):
    _name = 'consumption.details.history'
    quality_id = fields.Many2one('quality.assurance', string='Quality Assurance')
    diagnosis_repair_id = fields.Many2one('diagnosis.repair')
    consumption_line_id = fields.Many2one('so.item.consumption')

    # Link back to the Service Order (SO) via the underlying consumption
    # line so that `field.service` can show item consumptions in its QA view.
    so_id = fields.Many2one(
        'field.service',
        string='Service Order',
        related='consumption_line_id.so_id',
        store=True,
    )
    product_id = fields.Many2one('product.product', string="Part",related='consumption_line_id.product_id',store=True)
    consume_quantity = fields.Float(string="Consume Quantity",related='consumption_line_id.consume_quantity',store=True)
    return_qty = fields.Float(string="UnConsumed Quantity",related='consumption_line_id.return_qty',store=True)
    consumed_picking_id = fields.Many2one('stock.picking', string="Consumed Picking",
                                          related='consumption_line_id.consumed_picking_id',store=True)
    stock_type = fields.Selection(string="Stock Type",
                                             related='consumption_line_id.stock_type', strore=True)
    consumed_status = fields.Selection(string="Consumed Status",
                                  related='consumption_line_id.consumed_status', strore=True)
    location_id = fields.Many2one('stock.location', string="Location",
                                          related='consumption_line_id.location_id', store=True)
    allocated_lot = fields.Many2many('stock.lot',
                                     string="Consumed Lots", compute="_get_consumed_lots")
    lot_id = fields.Many2many('stock.lot', string="UnConsumed Lots", compute="_get_unconsumed_lots")


    @api.depends('quality_id')
    def _get_consumed_lots(self):
        for rec in self:
            rec.allocated_lot = False
            if rec.consumption_line_id:
                rec.allocated_lot= rec.consumption_line_id.allocated_lot.ids

    @api.depends('quality_id')
    def _get_unconsumed_lots(self):
        for rec in self:
            rec.lot_id = False
            if rec.consumption_line_id:
                rec.lot_id = rec.consumption_line_id.lot_id.ids


    # def write(self,vals):
    #     if vals['qa_flag']==True:
    #         for rec in self:
    #             ready_for_qc_state=rec.order_id.get_repair_status_info('ready for qc')
    #
    #             state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
    #             if 'repair_status_id' in vals and \
    #                     vals['repair_status_id'] in self.env['repair.status'].sudo().search([('transection_type', 'in',
    #                                                                                           self.env[
    #                                                                                               'transection.type'].sudo().search(
    #                                                                                               ['|', '|', '|', (
    #                                                                                               'name', '=ilike',
    #                                                                                               'ready for qc%'),
    #                                                                                                ('name', '=ilike',
    #                                                                                                 'ready to deliver%'),
    #                                                                                                ('name', '=ilike',
    #                                                                                                 'Cancelled/Delivered%'),
    #                                                                                                ('name', '=ilike',
    #                                                                                                 'Closed/Delivered%')]).ids)]).ids:
    #
    #                 if rec.qa_flag == False:
    #                     if state.sequence > ready_for_qc_state.sequence:
    #                         raise ValidationError(
    #                             _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))
    #             elif 'repair_status_id' in vals:
    #                 if rec.qa_flag == False:
    #                     if state.sequence > ready_for_qc_state.sequence:
    #                         raise ValidationError(
    #                             _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))
    #         return super(DiagnosisRepairInherit,self).write(vals)
    #     else:
    #         return super(DiagnosisRepairInherit, self).write(vals)

    # def write(self, vals):
    #     for rec in self:
    #         ready_for_qc_state = self.env['repair.status'].sudo().search(
    #             [('transection_type', '=', self.env['transection.type'].sudo().search(
    #                 [('name', '=ilike', 'ready for qc%')], limit=1).id)], limit=1)
    #         if 'repair_status_id' in vals and \
    #                 vals['repair_status_id'] == self.env['repair.status'].sudo().search([('transection_type', '=',
    #                                                                                       self.env[
    #                                                                                           'transection.type'].sudo().search(
    #                                                                                           [('name', '=ilike',
    #                                                                                             'assigned%')],
    #                                                                                           limit=1).id)], limit=1).id \
    #                 and not rec.repair_status_id.transection_type.name.__contains__('Assigned'):
    #             raise ValidationError(
    #                 "Sorry you can not go back in Assign state from " + rec.repair_status_id.repair_status + " state")
    #         elif 'repair_status_id' in vals and \
    #                 vals['repair_status_id'] in self.env['repair.status'].sudo().search([('transection_type', 'in',
    #                                                                                       self.env[
    #                                                                                           'transection.type'].sudo().search(
    #                                                                                           ['|', '|', '|', (
    #                                                                                           'name', '=ilike',
    #                                                                                           'ready for qc%'),
    #                                                                                            ('name', '=ilike',
    #                                                                                             'ready to deliver%'),
    #                                                                                            ('name', '=ilike',
    #                                                                                             'Cancelled/Delivered%'),
    #                                                                                            ('name', '=ilike',
    #                                                                                             'Closed/Delivered%')]).ids)]).ids:
    #             state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
    #             if rec.qa_flag == False:
    #                 if state.sequence > ready_for_qc_state.sequence:
    #                     raise ValidationError(
    #                         _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))
    #
    #             get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
    #                 [('order_id', '=', rec.order_id.id)])
    #             for data in get_all_diagnosis_data_of_so:
    #                 for line in data.diagnosis_repair_lines_ids:
    #                     if line.diagnosis_status not in ('complete', 'cancel'):
    #                         raise ValidationError(
    #                             _("Can't Update Status to: " + state.repair_status + " because \nEngineer: " + line.engineer.name + " has some incomplete work"))
    #         elif 'repair_status_id' in vals and \
    #                 vals['repair_status_id'] == self.env['repair.status'].sudo().search([('transection_type', '=',
    #                                                                                       self.env[
    #                                                                                           'transection.type'].sudo().search(
    #                                                                                           [('name', '=ilike',
    #                                                                                             'Product Return To Customer%')],
    #                                                                                           limit=1).id)],
    #                                                                                     limit=1).id:
    #             get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
    #                 [('order_id', '=', rec.order_id.id)])
    #             state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
    #             for data in get_all_diagnosis_data_of_so:
    #                 for line in data.diagnosis_repair_lines_ids:
    #                     if line.diagnosis_status == 'complete':
    #                         raise ValidationError(
    #                             _("Can't Update Status to: " + state.repair_status + " because \nEngineer: " + line.engineer.name + " has some completed work"))
    #         elif 'repair_status_id' in vals:
    #             if rec.qa_flag == False:
    #                 state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
    #                 if state.sequence > ready_for_qc_state.sequence:
    #                     raise ValidationError(
    #                         _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))
    #         res = super(DiagnosisRepair, self).write(vals)
    #         get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
    #             [('order_id', '=', rec.order_id.id)])
    #         highest_rep_status = -1
    #         get_highest_diagnosis_data = self.env['diagnosis.repair']
    #         for d_data in get_all_diagnosis_data_of_so:
    #             if d_data.repair_status_seq > highest_rep_status:
    #                 get_highest_diagnosis_data = d_data
    #                 highest_rep_status = d_data.repair_status_seq
    #         rec.order_id.repair_status1 = get_highest_diagnosis_data.repair_status_id.id
    #
    #         # get_data = self.env['repair.status'].sudo().search([('transection_type', 'in',
    #         #                                                      self.env[
    #         #                                                          'transection.type'].sudo().search(
    #         #                                                          ['|', '|', '|', '|','|'
    #         #                                                           ('name', 'ilike', 'assigned%'),
    #         #                                                           ('name', 'ilike','Under Diagnosis%'),
    #         #                                                               ('name', 'ilike','Under repair%'),
    #         #                                                           ('name', 'ilike','ready for replacement%'),
    #         #                                                               ('name', 'ilike','Part In Transit%')
    #         #                                                           ('name', 'ilike','ready for qc%')]).ids)]).ids
    #         get_data = self.env['repair.status'].sudo().search([('transection_type', 'not in',
    #                                                              self.env['transection.type'].sudo().search(
    #                                                                  [('name', 'ilike', 'assigned%')]).ids)]).ids
    #         if 'repair_status_id' in vals and rec.repair_status_id.id in get_data:
    #             for data in get_all_diagnosis_data_of_so:
    #                 if data.repair_status_id.id != get_highest_diagnosis_data.repair_status_id.id:
    #                     data.repair_status_id = get_highest_diagnosis_data.repair_status_id.id
    #         return res


class AdditionalItemQa(models.Model):
    _name = 'additional.items.qa'

    qa_id = fields.Many2one('quality.assurance')
    item_id = fields.Many2one('product.product', string='Item')
    qty = fields.Float(string='Quantity')
    remarks = fields.Text(string='Remarks')
    order_id = fields.Many2one('field.service',string="Order")


class SpecialItemQa(models.Model):
    _name = 'special.items.qa'

    qa_id = fields.Many2one('quality.assurance')
    wui = fields.Char(string="Windows User Id")
    wup = fields.Char(string="Windows Password")
    bui = fields.Char(string="BIOS User Id")
    bup = fields.Char(string="BIOS Password")
    order_id = fields.Many2one('field.service', string="Order")









