from collections import defaultdict

#from Tools.scripts.dutree import store

from odoo import api, fields, models, _
from datetime import date
from datetime import datetime

from odoo.addons.test_convert.tests.test_env import record
from odoo.exceptions import ValidationError,UserError
from odoo.fields import first

STATUS_SEQUENCE = {
    'pending': 1,
    'progress': 2,
    'diagnosis_complete': 3,
    'repair_progress': 4,
    'complete': 5,
    'forwarded': 6,
    'cancel': 7,
    'not_possible': 8,
    'product_not_available': 9,
    'cancel_completed': 10,
}


class DiagnosisRepair(models.Model):
    _name = 'diagnosis.repair'
    _description = 'Diagnosis Repair'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name desc'

    x = fields.Many2one('assign.engineer.lines', string='Engineer Lines')
    assign_engineer_id = fields.Many2one('assign.engineer.details')
    userid = fields.Many2one("res.users", default=lambda self: self.env.user.id)


    name = fields.Char(string='Assign No', required=True, copy=False, readonly=True,
                       default=lambda self: _('New'))
    diagnosis_repair_lines_ids = fields.One2many('diagnosis.repair.lines', 'diagnosis_repair',
                                                 string="Diagnosis Repair", domain=lambda self: self._set_line_domain())
    price_query_chat_ids = fields.One2many('price.query.chat', 'diagnosis_repair_id',
                                                 string="Price Query Chat")
    order_id = fields.Many2one('field.service', string="Service Order", readonly=True, tracking=True)
    imei_no = fields.Char(related="order_id.imei_no", string='IMEI/Serial No')
    warranty = fields.Many2one('warranty.status',related='order_id.warranty_status', store=True)
    customer = fields.Many2one(related='order_id.customer_id', string='Customer')
    contact = fields.Char(related="order_id.phone", string='Contact No', readonly=True)
    item = fields.Many2one(related="order_id.product_id", string="Item")
    priority = fields.Selection(related="order_id.priority", string="Priority", store = True,index=True)
    priority_int = fields.Integer(string="Priority Int", compute="_compute_priority", store=True, index=True)
    show_all_parts_lines = fields.Boolean(string="Show All Parts Lines", default=False,compute='_compute_show_all_parts_lines')
    all_quotation_lines = fields.One2many('competitive.statement.line', 'diagnosis_repair_id',
                                          string="Competitive Statement Quotation Lines",  domain=lambda self: self._compute_all_quotation_lines())
    is_st_action_approval_show = fields.Boolean(string="Is ST Submit For Approval Show",default=False, compute= "_compute_st_action_approval_show", store=True)
    is_st_action_approved_show = fields.Boolean(string="Is ST Approved Show",default=False, compute= "_compute_st_action_approved_show", store=True)
    is_st_action_cancel_show = fields.Boolean(string="Is ST Cancel Show",default=False, compute= "_compute_st_action_cancel_show", store=True)
    p_date = fields.Date(string='POP Date', related='order_id.p_date')
    required_p_date = fields.Boolean(string='POP Date', compute="_compute_pop_date_required")
    warehouse_id = fields.Many2one('stock.warehouse', string="Warehouse", compute ='compute_warehouse_id')
    hide_resolve_location = fields.Boolean(string="Hide Resolve Location", compute ='_compute_hide_resolve_location')

    @api.depends('warranty', 'company_id')
    def _compute_pop_date_required(self):
        for rec in self:
            if rec.warranty.is_warranty == True:
                rec.required_p_date = True
                # line_ids = tuple(self.ids)
                # query = """ UPDATE diagnosis_repair_lines
                #                 SET customer_confirmation = %s,
                #                 confirmation_date = NOW(),
                #                 confirmation_by = %s
                #                 WHERE diagnosis_repair IN %s"""
                # self.env.cr.execute(query, ('confirmed', self.env.user.id, line_ids))
                if rec.diagnosis_repair_lines_ids:
                    rec.diagnosis_repair_lines_ids.write({
                        'customer_confirmation': 'confirmed',
                        'confirmation_date': fields.Datetime.now(),
                        'confirmation_by': self.env.user.id,
                    })
            else:
                rec.required_p_date = False

    @api.depends('warranty', 'department_id')
    def compute_warehouse_id(self):
        """ Compute the appropriate warehouse based on warranty status and department.For warranty repairs, use warranty engineering warehouse; for non-warranty, use regular engineering warehouse."""
        for rec in self:
            rec.warehouse_id = False
            if rec.warranty.is_warranty == True:
                record = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.is_engineering_warehouse==True and x.branch_id.id == self.branch_location_id.id)
                rec.warehouse_id = record.ids[0] if record else False
            else:
                record = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_engineering_warehouse==True and x.is_returnable_warehouse==False and x.is_non_saleable_warehouse==False and x.branch_id.id == self.branch_location_id.id)
                rec.warehouse_id = record.ids[0] if record else False

    show_qa_previous_button = fields.Boolean(compute="_compute_show_qa_or_diagnosis")
    show_diagnosis_previous_button = fields.Boolean(compute="_compute_show_qa_or_diagnosis")

    @api.depends('repair_status_id')
    def _compute_show_qa_or_diagnosis(self):
        """Compute whether to show previous QA or Diagnosis buttons based on current repair status and existence of previous QA Return records."""
        for rec in self:
            rec.show_diagnosis_previous_button = True
            rec.show_qa_previous_button == True
            diagnosis_record = self.env['diagnosis.repair'].search([('order_id','=',rec.order_id.id),('repair_status_id.repair_status','=','QA Return')])
            qa_record = self.env['quality.assurance'].search([('order_id','=',rec.order_id.id),('repair_status_id.repair_status','=','QA Return')])
            if rec.repair_status_id.repair_status != 'QA Return' and diagnosis_record and rec.repair_status_id.repair_status != 'QA Return':
                rec.show_diagnosis_previous_button == True
            if rec.repair_status_id.repair_status != 'QA Return' and qa_record and rec.repair_status_id.repair_status != 'QA Return':
                rec.show_qa_previous_button == True


    def action_redirect_previous_diagnosis(self):
        """ Redirect to previous diagnosis repair records that are in QA Return status. Opens list view if multiple records, form view if single record."""
        for rec in self:
            diagnosis_record = self.env['diagnosis.repair'].search([('order_id','=',rec.order_id.id),('repair_status_id.repair_status','=','QA Return')])
            if diagnosis_record:
                if len(diagnosis_record) > 1:
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Quality Assurance (List)',
                        'res_model': 'diagnosis.repair',
                        'view_mode': 'list,form',
                        'domain': [('id', 'in', diagnosis_record.ids)],
                        #'context': {'default_diagnosis_repair_id': self.id}
                    }
                else:
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Quality Assurance (Form)',
                        'res_model': 'diagnosis.repair',
                        'view_mode': 'form',
                        'res_id': diagnosis_record.id,  # <- Open single record directly
                        #'context': {'default_diagnosis_repair_id': self.id}
                    }
            else:
                raise UserError(_("No Diagnosis Repair Found"))

    def action_redirect_previous_qa(self):
        """Redirect to previous quality assurance records that are in QA Return status.Opens list view if multiple records, form view if single record."""
        for rec in self:
            qa_record = self.env['quality.assurance'].search([('order_id','=',rec.order_id.order_no),('repair_status_id.repair_status','=','QA Return')])
            if qa_record:
                if len(qa_record) > 1:
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Quality Assurance (List)',
                        'res_model': 'quality.assurance',
                        'view_mode': 'list,form',
                        'domain': [('id', 'in', qa_record.ids)],
                        #'context': {'default_diagnosis_repair_id': self.id}
                    }
                else:
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Quality Assurance (Form)',
                        'res_model': 'quality.assurance',
                        'view_mode': 'form',
                        'res_id': qa_record.id,  # <- Open single record directly
                        #'context': {'default_diagnosis_repair_id': self.id}
                    }
            else:
                raise UserError(_("No QA Record Found IN QA Return Stage For This SO"))

    @api.onchange('diagnosis_repair_lines_ids')
    def _onchange_diagnosis_repair_lines_ids(self):
        """ Update service transaction log with combined engineer observations from all diagnosis lines. Combines all engineer observations into a single string separated by commas."""
        for rec in self:
            log_data = self.env['service.transaction.log'].sudo().search([
                ('diagnosis_id', '=', rec.ids[0]),('service_type','=',rec.order_id.service_type.ids[0])
            ])
            all_observations = [
                line.engineer_observation.engineer_observation
                for line in rec.diagnosis_repair_lines_ids
                if line.engineer_observation
            ]
            combined_observations = ", ".join(all_observations)
            for log in log_data:
                log.engineer_observation = combined_observations


    @api.depends('add_part_line.st_state','warranty','add_part_line')
    def _compute_st_action_approval_show(self):
        """Compute whether to show the ST approval button.Shows for non-warranty cases with warranty stock type lines in draft state. """
        for rec in self:
            if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == False:
                if any(line.st_state == 'draft' and line.stock_type=='warranty' for line in rec.add_part_line):
                    rec.is_st_action_approval_show = True
                else:
                    rec.is_st_action_approval_show = False
            else:
                rec.is_st_action_approval_show = False

    @api.depends('add_part_line.st_state', 'warranty','add_part_line')
    def _compute_st_action_approved_show(self):
        """Compute whether to show the ST approved button.Shows for users with approval group when lines are in approval state."""

        for rec in self:
            if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == False:
                if any(line.st_state == 'approval' and line.stock_type=='warranty' for line in rec.add_part_line):
                    # if self.env.user.has_group('usl_service_erp.group_diagnosis_approval'):
                    rec.is_st_action_approved_show = True
                else:
                    rec.is_st_action_approved_show = False
            else:
                if any(line.st_state == 'approval' and line.stock_type=='none' for line in rec.add_part_line):
                    # if self.env.user.has_group('usl_service_erp.group_diagnosis_approval'):
                    rec.is_st_action_approved_show = True
                else:
                    rec.is_st_action_approved_show = False


    @api.depends('add_part_line.st_state', 'warranty','add_part_line')
    def _compute_st_action_cancel_show(self):
        """ Compute whether to show the ST cancel button.Shows for non-warranty warranty stock lines in approval state."""
        for rec in self:
            if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == False:
                if any(line.st_state == 'approval' and line.stock_type=='warranty' for line in rec.add_part_line):
                    rec.is_st_action_cancel_show = True
                if any(line.st_state == 'approved' and line.stock_type=='warranty' for line in rec.add_part_line):
                    rec.is_st_action_cancel_show = False
            # elif rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
            #     if any(line.st_state == 'draft' and line.stock_type=='none' for line in rec.add_part_line):
            #         rec.is_st_action_cancel_show = True
            else:
                rec.is_st_action_cancel_show = False

    def st_action_approval(self):
        """ Submit warranty stock type lines for approval by changing their state from draft to approval."""
        for rec in self:
            if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == False:
                for line in rec.add_part_line:
                    if line.stock_type == 'warranty' and line.st_state == 'draft':
                        line.st_state = 'approval'
            # if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
            #     for line in rec.add_part_line:
            #         if line.stock_type == 'none' and line.st_state == 'draft':
            #             line.st_state = 'approval'

    def st_action_approved(self):
        """Approve warranty stock type lines by changing their state from approval to approved."""
        for rec in self:
            if rec.add_part_line and rec.warranty and  rec.warranty.is_warranty == False:
                for line in rec.add_part_line:
                    if line.stock_type == 'warranty' and line.st_state == 'approval':
                        line.st_state = 'approved'
            # if rec.add_part_line and rec.warranty and  rec.warranty.is_warranty == True:
            #     for line in rec.add_part_line:
            #         if line.stock_type == 'none' and line.st_state == 'approval':
            #             line.st_state = 'approved'

    def st_action_cancel(self):
        """ Cancel approval for warranty stock type lines by deleting lines in approval state."""
        for rec in self:
            if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == False:
                for line in rec.add_part_line:
                    if line.stock_type == 'warranty' and line.st_state == 'approval':
                        # line.st_state = 'cancel'
                        # line.flush()
                        line.unlink()


            # if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
            #     for line in rec.add_part_line:
            #         if line.stock_type == 'none' and line.st_state == 'draft':
            #             line.st_state = 'cancel'

    # compute = '_compute_all_quotation_lines',
    # @api.depends("all_quotation_lines")
    def _compute_all_quotation_lines(self):
        """Compute domain for all quotation lines to show only approved competitive statement lines related to the current diagnosis repair's part lines."""
        for record in self:
            record.all_quotation_lines = self.env["competitive.statement.line"].search([("approve_button", "=", True), ("competitive_statement_id.requisition_id.part_line_id", "in", record.add_part_line.ids)])
    def action_after_denied(self):
        """Placeholder method for actions to perform after denial. Currently does nothing."""
        pass

    @api.onchange('price_query_chat_ids')
    def _onchange_price_query_chat_ids(self):
        """Set diagnosis repair ID and state for price query chat lines when they are added."""
        for rec in self:
            price_query_chats = rec.price_query_chat_ids
            price_query_chats.write({
                'diagnosis_repair_id': rec.id,
                'state': 'open'
            })

    @api.depends('diagnosis_repair_lines_ids', 'diagnosis_repair_lines_ids.diagnosis_status', 'repair_status_id')
    def _compute_show_all_parts_lines(self):
        """Compute whether to show all parts lines based on whether any diagnosis line requires parts."""
        for rec in self:
            if rec.diagnosis_repair_lines_ids:
                rec.show_all_parts_lines = any(line.is_part_required for line in rec.diagnosis_repair_lines_ids)
            else:
                rec.show_all_parts_lines = False

    @api.depends('priority')
    def _compute_priority(self):
        """Convert string priority to integer for sorting and comparison purposes."""
        priority_map = {'0': 0, '1': 1, '2': 2, '3': 3, '4':4}
        for rec in self:
            rec.priority_int = priority_map.get(rec.priority, 0)

    priority_lavel_duration = fields.Char(related="order_id.priority_lavel_duration", string='Priority Level Duration')

    possible_solution = fields.Char(string="Possible Solution")
    service_charge = fields.Integer(string="Service Charge")
    qa_status = fields.Char(string="QA Status")
    qa_comments = fields.Char(string="QA Comments")
    engineer = fields.Many2one('res.users', string="Engineer", domain=lambda self: self._get_user_domain(),
                               readonly=True)
    approval = fields.Boolean(compute='_approval', default=False)
    permission = fields.Boolean(compute='_permission', default=False)
    requisition = fields.Boolean(compute='_requisition', string='requisition', default=False)
    test = fields.Boolean(compute='set_status_function', string="test", default=False)
    current_repair_status = fields.Many2one('repair.status', related='order_id.repair_status1',
                                            string='Current Repair Status',
                                            readonly=True)
    repair_status_id = fields.Many2one('repair.status', domain="[('id','in',compute_current_repair_status)]")
    repair_status_seq = fields.Integer(related="repair_status_id.sequence")
    transection_type = fields.Many2one('transection.type', related="repair_status_id.transection_type")
    compute_current_repair_status = fields.Many2many('repair.status', compute="_set_current_repair_status")
    test1 = fields.Boolean(string="test", default=False)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)

    add_part_line = fields.One2many('add.part', 'diagnosis_id', string="Parts",
                                    domain=lambda self: self._set_add_part_domain())
    stock_request_item_ids = fields.One2many('stock.request.item', 'request_diagnosis_id', string='Stock Request Item',
                                             domain=lambda self: self._set_stock_request_domain())
    pending_stock_request_item_ids = fields.One2many('stock.request.item', 'request_diagnosis_id',
                                                     string='Stock Request Item',
                                                     domain=lambda self: self._set_old_stock_request_domain())
    received_stock_request_item_ids = fields.One2many('stock.request.item', 'request_diagnosis_id',
                                                      string='Stock Request Item',
                                                      domain=lambda self: self._set_old_received_stock_request_domain())
    return_stock_request_item_ids = fields.One2many('stock.request.item', 'request_diagnosis_id',
                                                    string='Stock Request Item',
                                                    domain=lambda self: self._set_old_return_stock_request_domain())

    manual_consume_item_ids = fields.One2many('so.item.consumption', 'diagnosis_id', string="Manual Consume Item")
    addons_ids = fields.One2many('additional.items.qc', 'qc_id', string="Addons")
    special_notes_ids = fields.One2many('special.items.qc', 'qc_id', string="Special Note")
    consume_item_ids = fields.One2many('so.item.consumption', 'diagnosis_id', string="Consume Item",
                                       domain=lambda self: self._set_consume_domain())
    unconsume_item_ids = fields.One2many('so.item.consumption', 'diagnosis_id', string="Consume Item",
                                         domain=lambda self: self._set_unconsume_domain())
    # below fields for Unconsume parts history
    unconsume_item_history_ids = fields.One2many('so.item.consumption', 'diagnosis_id', string="Re Consume Item",
                                         domain=lambda self: self._set_unconsume_history_domain())
    location_dest_id = fields.Many2one(
        'stock.location', "Destination Location",
        domain=lambda self: [('id', 'in', self.env.user.allowed_warehouse_ids.lot_stock_id.ids)], store=False
    )

    stock_request_item_count = fields.Integer(compute='_compute_stock_request_item_count')

    show_receive_button = fields.Boolean(compute="set_permission_show_receive_button")
    show_requisition_button = fields.Boolean(compute="_set_show_requisition_button")

    price_query_line = fields.One2many('price.query', 'diagnosis_id', string="Price Query Lines",
                                       domain=lambda self: self._set_price_query_domain())
    department_id = fields.Many2one(related="order_id.departments", string="Department", store=True)
    is_agree_customer = fields.Boolean(default=False, compute='_compute_is_agree_customer', string='Is Agree Customer',store=True)
    is_customer_consent = fields.Boolean(default=False, compute='_compute_is_customer_consent', string='Is Customer Consent',store=True)
    is_onsite_service = fields.Boolean(default=False)
    is_diagnosis_complete = fields.Boolean()
    diagnosis_not_possible = fields.Boolean()
    is_cancel_diagnosis = fields.Boolean(default=False, compute="_compute_is_cancel_diagnosis", store=True)
    is_cancel_completed_diagnosis = fields.Boolean(default=False, compute="_compute_is_cancel_completed_diagnosis", store=True)
    is_return_stbl = fields.Boolean(default=False, compute="_compute_is_return_to_stbl", store=True)
    diagnosis_cancel_reason = fields.Text(tracking=True)
    branch_location_id = fields.Many2one('res.branch', string='Branch')
    show_onsite_complete_button = fields.Boolean(default=False, compute='_compute_show_onsite_complete_button')
    complete_job = fields.Integer(default=0, compute="_compute_complete_job", store=True)
    total_job = fields.Integer(default=0, compute="_compute_total_job", store= True)
    job_progress = fields.Char(string="Jobs Progress", compute="_compute_job_progress", store=False)
    is_repair_status_readonly = fields.Boolean(compute='_compute_is_repair_status_readonly')
    hide_pickup_button = fields.Boolean(string='Hide Pickup Button', compute='_compute_hide_pickup_button')
    hide_skip_qc_button = fields.Boolean(string='Hide skip QC Button', default=False)
    hide_transfer_button = fields.Boolean(string='Hide skip QC Button', default=False, help="Hide Delivery Dept Button when skip QC button")
    hide_forward_button = fields.Boolean(string='Hide Forward Button', default=False)

    @api.depends('is_onsite_service', 'diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_hide_pickup_button(self):
        """ Compute whether to hide the pickup button based on service type and diagnosis status.Hides pickup button for onsite services when any line is forwarded."""
        pickup_service_type = self.env['service.type'].search(
            [('name', 'ilike', 'Onsite')],
            limit=1
        )
        for rec in self:
            if rec.order_id.service_type.id == pickup_service_type.id:
                rec.hide_pickup_button = (rec.is_onsite_service and any(line.diagnosis_status == 'forwarded' for line in rec.diagnosis_repair_lines_ids))
            else:
                rec.hide_pickup_button = False

    def forward_request(self):
        """ Compute whether to hide the pickup button based on service type and diagnosis status.Hides pickup button for onsite services when any line is forwarded."""
        for rec in self:
            rec.hide_forward_button = True


    def pickup_request(self):
        """Create a pickup delivery request and convert service order to pickup & delivery type.Updates all diagnosis repairs for the service order to initial status."""
        if any(line.diagnosis_status == 'forwarded' for line in self.diagnosis_repair_lines_ids):
            pickup_delivery_req = self.env['pickup.delivery.req'].create({
                'service_order': self.order_id.id,
                'branch_id': self.order_id.branch_name.id,
                'job_type': 'pickup',
                'product_group_id': self.order_id.product_group_id.id,
                'qty': 1,
                'customer_id': self.order_id.customer_id.id,
                'mobile': self.order_id.customer_id.mobile,
                'pickup_street': self.order_id.pickup_street,
                'pickup_district': self.order_id.pickup_district.id,
                'pickup_area': self.order_id.pickup_area.id,
                'pickup_country': 19,
            })
            field_service = self.order_id

            pickup_service_type = self.env['service.type'].search(
                [('name', 'ilike', 'Pickup & Delivery')],
                limit=1
            )
            repair_status = self.env['repair.status'].search([('repair_status', 'ilike', 'Initial')],limit=1).id
            # Find all diagnosis repairs for the same service order
            all_diagnosis_repairs = self.env['diagnosis.repair'].search([('order_id', '=', self.order_id.id)])
            # Update all of them to the 'Initial' status
            # repair_status = self.env['repair.status'].search([('repair_status', 'ilike', 'Initial')], limit=1)
            all_diagnosis_repairs.write({
                'is_onsite_service': False,
                'repair_status_id': repair_status
            })

            field_service.write({
                'previous_service_type': self.order_id.service_type.id,
                'service_type': pickup_service_type.id,
                'is_onsite_delivery': False,
                'pick_delivery_bool': True,
                'repair_status1': repair_status,
                'is_transferable': True,
                'converted_pickup_delivery_via_forwarded': True,
                'state': 'draft',
            })

    @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_is_cancel_diagnosis(self):
        """Compute whether diagnosis is cancelled based on diagnosis status of all lines.Different logic for warranty vs non-warranty cases."""
        for rec in self:
            if rec.warranty.is_warranty == True:
                rec.is_cancel_diagnosis = all(line.diagnosis_status in ('not_possible', 'product_not_available') for line in rec.diagnosis_repair_lines_ids)
                if rec.is_cancel_diagnosis == True:
                    rec.is_cancel_completed_diagnosis = True
            elif rec.warranty.is_warranty == False:
                rec.is_cancel_completed_diagnosis = all(line.diagnosis_status in ('not_possible', 'product_not_available') for line in rec.diagnosis_repair_lines_ids)
            else:
                rec.is_cancel_diagnosis == False



    @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_is_cancel_completed_diagnosis(self):
        """ Compute whether diagnosis cancellation is completed based on all lines being in cancel_completed status."""
        for rec in self:
            for line in rec.diagnosis_repair_lines_ids:
                if line.diagnosis_status in ('cancel_completed', 'product_not_available', 'not_possible'):
                    rec.repair_date_end = datetime.now()
            cancel_completed_diagnosis = all(line.diagnosis_status == 'cancel_completed' for line in rec.diagnosis_repair_lines_ids)
            if cancel_completed_diagnosis:
                rec.is_cancel_completed_diagnosis = True
                if rec.warranty.is_warranty == True:
                    if rec.is_cancel_completed_diagnosis == True:
                        rec.is_cancel_diagnosis = True



    @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_is_return_to_stbl(self):
        """ Compute whether to return to STBL.Currently a placeholder method."""
        pass

    @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_is_repair_status_readonly(self):
        """ Compute whether repair status field should be readonly based on diagnosis line statuses.Makes field readonly if any line is in certain statuses."""
        for record in self:
            statuses = record.diagnosis_repair_lines_ids.mapped('diagnosis_status')
            readonly_statuses = {'pending', 'progress', 'diagnosis_complete', 'forwarded', 'repair_progress',
                                 'complete', 'cancel'}
            record.is_repair_status_readonly = any(status in readonly_statuses for status in statuses)

    @api.depends("complete_job", "total_job")
    def _compute_job_progress(self):
        """ Compute job progress string in format "complete/total"."""
        for rec in self:
            if rec.total_job:
                rec.job_progress = f"{rec.complete_job}/{rec.total_job}"
            else:
                rec.job_progress = "0/0"

    @api.depends("diagnosis_repair_lines_ids.diagnosis_status")
    def _compute_complete_job(self):
        """ Compute number of completed jobs based on diagnosis status.Counts lines with complete, not_possible, or product_not_available status."""
        for rec in self:
            rec.complete_job = sum(1
                for line in rec.diagnosis_repair_lines_ids if line.diagnosis_status in ('complete', 'not_possible', 'product_not_available'))

    @api.depends("order_id")
    def _compute_total_job(self):
        """Compute total number of jobs from the related service order's symptoms lines. """
        for rec in self:
            if rec.order_id:
                rec.total_job = self.env["symptoms.lines"].sudo().search_count([ ("order_id", "=", rec.order_id.id)])
            else:
                rec.total_job = 0

    @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    def _compute_show_onsite_complete_button(self):
        """Compute whether to show onsite complete button.Shows when all symptoms are diagnosed as complete and not in onsite complete state. """
        for rec in self:
            onsite_complete_state = rec.env['repair.status'].search([
                ('repair_status', '=like', 'Onsite Support Complete%'),
                ('transection_type', '=', rec.env['transection.type'].search([
                    ('name', '=like', 'Onsite Support Complete%')
                ]).id)
            ], limit=1)

            if rec.is_onsite_service and rec.diagnosis_repair_lines_ids and rec.repair_status_id != onsite_complete_state:
                symptoms = rec.order_id.symptoms_lines_ids.mapped('symptoms')

                diagnosed_complete_symptom_ids = {
                    line.symptoms.id
                    for line in rec.diagnosis_repair_lines_ids
                    if line.symptoms and line.diagnosis_status == 'complete'
                }

                rec.show_onsite_complete_button = all(
                    symptom.id in diagnosed_complete_symptom_ids for symptom in symptoms)
            else:
                rec.show_onsite_complete_button = False

    # @api.depends('diagnosis_repair_lines_ids.diagnosis_status')
    # def _compute_show_onsite_complete_button(self):
    #     for rec in self:
    #         onsite_complete_state = rec.env['repair.status'].search([('repair_status', '=like', 'Onsite Support Complete%'),
    #              ('transection_type', '=', rec.env['transection.type'].search([('name', '=like', 'Onsite Support Complete%')]).id)])
    #         if rec.is_onsite_service and rec.diagnosis_repair_lines_ids and rec.repair_status_id != onsite_complete_state:
    #             rec.show_onsite_complete_button = all(
    #                 line.diagnosis_status == 'complete' for line in rec.diagnosis_repair_lines_ids
    #             )
    #         else:
    #             rec.show_onsite_complete_button = False

    @api.onchange('repair_status_id')
    def _onchange_repair_status_id(self):
        """Validate repair status change to 'Ready For QC' - all lines must be complete."""
        for rec in self:
            if rec.repair_status_id.repair_status == 'Ready For QC':
                if rec.diagnosis_repair_lines_ids:
                    if not all(line.diagnosis_status != 'complete' for line in rec.diagnosis_repair_lines_ids):
                        raise UserError(_("All lines must be in status Repair Complete State"))

    # @api.depends('diagnosis_repair_lines_ids.diagnosis_status','add_part_line.stock_type','diagnosis_repair_lines_ids.symptoms',)
    # def _compute_is_agree_customer(self):
    #     for rec in self:
    #         # confirm_diagnosis_line = list(line for line in rec.diagnosis_repair_lines_ids if line.diagnosis_status == 'diagnosis_complete')
    #         active_job_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status not in ('not_possible','product_not_available','cancel_completed'))
    #         all_lines_complete = all(line.diagnosis_status in ('diagnosis_complete','cancel_completed','repair_progress','complete','forwarded','cancel') for line in rec.diagnosis_repair_lines_ids)
    #         if all_lines_complete:
    #             if rec.warranty.is_warranty == False:
    #                 if rec.warranty and rec.warranty.is_warranty == False:
    #                     if rec.add_part_line and any(line.st_state == 'approved' and line.stock_type == 'warranty' for line in rec.add_part_line):
    #                         if rec.is_st_action_approval_show == True:
    #                             rec.is_agree_customer = True
    #                     else:
    #                         rec.is_agree_customer = True
    #             else:
    #                 if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
    #                     if any(line.st_state == 'draft' and line.stock_type == 'none' for line in rec.add_part_line):
    #                         rec.is_agree_customer = True
    #                 else:
    #                     rec.is_agree_customer = False
    @api.depends('diagnosis_repair_lines_ids.diagnosis_status', 'add_part_line.stock_type', 'add_part_line.st_state')
    def _compute_is_agree_customer(self):
        """ Compute whether customer agreement is needed based on diagnosis status and part requirements. Complex logic considering warranty status, part approval states, and diagnosis completion."""
        for rec in self:
            # Separate lines by status
            forwarded_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status == 'forwarded')
            cancelled_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status =='cancel')
            complete_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status =='complete')

            # Logic:
            # 1. All non-forwarded, non-cancelled lines must be diagnosis_complete
            # 2. Forwarded lines or Cancelled lines are handled separately in new diagnosis records
            active_lines = rec.diagnosis_repair_lines_ids - forwarded_lines - cancelled_lines - complete_lines
            all_active_complete = all(line.diagnosis_status in ( 'diagnosis_complete','cancel_completed') for line in active_lines) if active_lines else False

            if all_active_complete:
                if rec.warranty.is_warranty == False:
                                if rec.warranty and rec.warranty.is_warranty == False:
                                    if rec.add_part_line and any(line.st_state == 'approved' and line.stock_type == 'warranty' for line in rec.add_part_line):
                                        if rec.is_st_action_approval_show == True:
                                            rec.is_agree_customer = True
                                    else:
                                        rec.is_agree_customer = True
                else:
                    if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
                        if any(line.st_state == 'draft' and line.stock_type == 'none' for line in rec.add_part_line):
                            rec.is_agree_customer = True
                    else:
                        rec.is_agree_customer = False

            # Additional check: if all lines are forwarded/cancelled, no agreement needed
            if not active_lines and (forwarded_lines or cancelled_lines):
                rec.is_agree_customer = False

    # For customer consent
    @api.depends('diagnosis_repair_lines_ids.diagnosis_status', 'add_part_line.stock_type', 'add_part_line.st_state')
    def _compute_is_customer_consent(self):
        """ Compute whether customer agreement is needed based on diagnosis status and part requirements. Complex logic considering warranty status, part approval states, and diagnosis completion."""
        for rec in self:
            # Separate lines by status
            forwarded_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status == 'forwarded')
            cancelled_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status == 'cancel')
            complete_lines = rec.diagnosis_repair_lines_ids.filtered(lambda line: line.diagnosis_status == 'complete')

            # Logic:
            # 1. All non-forwarded, non-cancelled lines must be diagnosis_complete
            # 2. Forwarded lines or Cancelled lines are handled separately in new diagnosis records
            active_lines = rec.diagnosis_repair_lines_ids - forwarded_lines - cancelled_lines - complete_lines
            all_active_complete = all(line.diagnosis_status in ('diagnosis_complete', 'cancel_completed') for line in
                                      active_lines) if active_lines else False

            if all_active_complete:
                if rec.warranty.is_warranty == False:
                    if rec.warranty and rec.warranty.is_warranty == False:
                        if rec.add_part_line and any(
                                line.st_state == 'approved' and line.stock_type == 'warranty' for line in
                                rec.add_part_line):
                            if rec.is_st_action_approval_show == True:
                                rec.is_customer_consent = True
                        else:
                            rec.is_customer_consent = True
                else:
                    if rec.add_part_line and rec.warranty and rec.warranty.is_warranty == True:
                        if any(line.st_state == 'draft' and line.stock_type == 'none' for line in rec.add_part_line):
                            rec.is_customer_consent = True
                    else:
                        rec.is_customer_consent = False

            # Additional check: if all lines are forwarded/cancelled, no agreement needed
            if not active_lines and (forwarded_lines or cancelled_lines):
                rec.is_customer_consent = False


    @api.depends('stock_request_item_ids')
    def _set_show_requisition_button(self):
        """Compute whether to show requisition button based on stock request items.Hides button if there are items with prepare stock remove button shown."""
        for rec in self:
            rec.show_requisition_button = True
            is_remove_exists = rec.stock_request_item_ids.filtered(lambda x: x.show_prepare_stock_remove_button == True)
            if is_remove_exists:
                rec.show_requisition_button = False

    @api.depends('pending_stock_request_item_ids')
    def set_permission_show_receive_button(self):
        """ Compute whether to show receive button based on pending stock request items with assigned picking state. """
        for rec in self:
            rec.show_receive_button = False
            if len(rec.pending_stock_request_item_ids.filtered(lambda x: x.dr_picking_state == 'assigned')) > 0:
                rec.show_receive_button = True

    @api.depends('stock_request_item_ids')
    def _compute_stock_request_item_count(self):
        """Compute count of stock request items for display purposes."""
        for rec in self:
            rec.stock_request_item_count = len(rec.stock_request_item_ids)

    @api.onchange('location_dest_id')
    def set_stock_request_line_destination(self):
        """ Update destination location for all stock request items when main destination location changes."""
        for rec in self:
            for line in rec.stock_request_item_ids:
                line.location_dest_id = rec.location_dest_id.id

    def action_complete_onsite(self):
        """Complete onsite service by updating repair status and marking onsite jobs as delivered."""
        onsite_complete_state = self.env['repair.status'].search([('repair_status', '=like', 'Onsite Support Complete%'),
                                          ('transection_type', '=', self.env['transection.type'].search(
                                              [('name', '=like', 'Onsite Support Complete%')]).id)])
        completed_onsite_jobs = self.diagnosis_repair_lines_ids.filtered(lambda l: l.diagnosis_status == 'complete').mapped('onsite_job_id')
        for job in completed_onsite_jobs:
            job.state = 'delivered'
        self.repair_status_id = onsite_complete_state
        self.order_id.repair_status1 = onsite_complete_state
        consumed_ids = self.env['so.item.consumption'].sudo().search(
            [('so_id', '=', self.order_id.id), ('consumed_status', '=', 'consumed')])
        if consumed_ids:
            for consu in consumed_ids:
                consu.consumed_picking_id.button_validate()
        self.order_id.delivery_date = datetime.now()
        self.order_id.delivery_by = self.env.user.id

    def action_create_requisition(self):
        """Create stock requisitions (internal transfers) grouped by:
           - location_id
           - location_dest_id
           - stock_type

           Same location => Same picking
           Different location => Different picking
        """

        StockPicking = self.env['stock.picking']
        StockMove = self.env['stock.move']

        location_groups = defaultdict(list)

        # ----------------------------
        # 1️⃣ Group items properly
        # ----------------------------
        for item in self.stock_request_item_ids:

            if not item.location_dest_id:
                raise UserError(_("Requested stock destination location mandatory."))

            key = (
                item.location_id.id,
                item.location_dest_id.id,
                item.stock_type
            )

            location_groups[key].append(item)

        requisitions = []

        # ----------------------------
        # 2️⃣ Process each group
        # ----------------------------
        for (location_id, location_dest_id, stock_type), items in location_groups.items():

            move_lines = []
            pending_picking = False

            # -----------------------------------
            # 3️⃣ Check if pending picking exists
            # -----------------------------------
            pending_line = self.pending_stock_request_item_ids.filtered(
                lambda x:
                x.dr_picking_state not in ('done', 'cancel') and
                x.location_id.id == location_id and
                x.location_dest_id.id == location_dest_id and
                x.stock_type == stock_type
            )

            if pending_line:
                pending_picking = pending_line[0].dr_picking_id

            # -----------------------------------
            # 4️⃣ Process items inside group
            # -----------------------------------
            for item in items:

                if pending_picking:
                    # Add move to existing picking
                    StockMove.sudo().create({
                        'product_id': item.product_id.id,
                        'name': item.product_id.display_name,
                        'product_uom': item.product_id.uom_id.id,
                        'product_uom_qty': item.demand_qty,
                        'location_id': location_id,
                        'location_dest_id': location_dest_id,
                        'picking_id': pending_picking.id,
                        'partner_id': self.env.user.partner_id.id,
                        'ref': item.reference,
                    })

                    item.state = 'old'
                    item.dr_picking_id = pending_picking.id

                else:
                    # Prepare move line for new picking
                    move_lines.append((0, 0, {
                        'product_id': item.product_id.id,
                        'name': item.product_id.display_name,
                        'product_uom': item.product_id.uom_id.id,
                        'product_uom_qty': item.demand_qty,
                        'location_id': location_id,
                        'location_dest_id': location_dest_id,
                        'partner_id': self.env.user.partner_id.id,
                        'ref': item.reference,
                    }))

            # -----------------------------------
            # 5️⃣ Create new picking if needed
            # -----------------------------------
            if move_lines:

                warehouse = self.env['stock.warehouse'].sudo().search(
                    [('lot_stock_id', '=', location_id)], limit=1)

                picking_type = self.env['stock.picking.type'].sudo().search([
                    ('warehouse_id', '=', warehouse.id),
                    ('code', '=', 'internal')
                ], limit=1)

                requisition = StockPicking.create({
                    'partner_id': self.env.user.partner_id.id,
                    'branch_id': self.env.user.branch_id.id,
                    'location_id': location_id,
                    'location_dest_id': location_dest_id,
                    'picking_type_id': picking_type.id,
                    'move_ids_without_package': move_lines,
                    'is_request_requisition': True,
                    'item_type': 'warranty' if stock_type == 'warranty' else 'non_warranty',
                    'origin': items[0].request_diagnosis_id.name,
                    'so_reference': items[0].request_diagnosis_id.order_id.order_no,
                })

                # if requisition.is_nonwarranty_so_to_warranty_part:
                #     requisition.state = 'submitted_for_approval'
                #     # for line in requisition.move_ids_without_package:
                #     #     line.state = 'submitted_for_approval'
                # else:
                #     requisition.state = 'confirmed'
                #     for line in requisition.move_ids_without_package:
                #         line.state = 'confirmed'
                # requisitions.append(requisition)

                requisition.state = 'confirmed'

                requisitions.append(requisition)

                for item in items:
                    if not item.dr_picking_id:
                        item.state = 'old'
                        item.dr_picking_id = requisition.id

        # ----------------------------
        # 6️⃣ Update repair status
        # ----------------------------
        repair_status = self.env['repair.status'].search(
            [('repair_status', '=ilike', 'Part In Transit%')],
            limit=1
        )

        self.repair_status_id = repair_status.id

        return True

    # def action_create_requisition(self):
    #     """Create stock requisitions (internal transfers) for requested stock items.Groups items by location, destination, and stock type to create efficient transfers.
    #          Handles merging with existing pending requisitions where possible."""
    #     # if not self.location_dest_id:
    #     #     raise ValidationError(_("Requested stock destination location mandatory."))
    #     requisition_model = self.env['stock.picking']
    #     location_groups = defaultdict(list)
    #     for item in self.stock_request_item_ids:
    #         if not item.location_dest_id:
    #             raise ValidationError(_("Requested stock destination location mandatory."))
    #         location_key = (item.location_id.id, item.location_dest_id.id, item.stock_type)
    #         location_groups[location_key].append(item)
    #
    #     requisitions = []
    #     for (location_id, location_dest_id, stock_type), items in location_groups.items():
    #         move_lines = []
    #
    #         for item in items:
    #             # find existing prepare line in can go with a existing requisition
    #             get_pending_requisition = self.pending_stock_request_item_ids.filtered(
    #                 lambda x: x.part_line_id.id == item.part_line_id.id and x.dr_picking_state not in ('done',
    #                                                                                                    'cancel') and x.location_id.id == item.location_id.id and x.location_dest_id.id == item.location_dest_id.id)
    #             if get_pending_requisition:
    #                 get_pending_requisition.demand_qty += item.demand_qty
    #                 get_pending_requisition.receive_qty += item.receive_qty
    #                 # get stock_move of existing picking
    #                 stock_move = get_pending_requisition.dr_picking_id.move_ids_without_package.filtered(
    #                     lambda x: x.product_id.id == item.product_id.id)
    #                 if stock_move:
    #                     stock_move.product_uom_qty += item.demand_qty
    #                 # item line need to delete here
    #                 item.unlink()
    #             # if not find any line check any picking pending allocation from same location and destination
    #             else:
    #                 get_pending_requisition = self.pending_stock_request_item_ids.filtered(lambda
    #                                                                                            x: x.dr_picking_state not in (
    #                     'done',
    #                     'cancel') and x.location_id.id == item.location_id.id and x.location_dest_id.id == item.location_dest_id.id
    #                                                                                               and x.product_id.id != item.product_id.id and x.stock_type == item.stock_type)
    #                 if get_pending_requisition:
    #                     get_pending_picking = get_pending_requisition.dr_picking_id
    #                     create_stock_move = self.env['stock.move'].sudo().create({
    #                         'product_id': item.product_id.id,
    #                         'description_picking': item.product_id.product_tmpl_id.name,
    #                         'name': item.product_id.product_tmpl_id.name,
    #                         'product_uom': item.product_id.product_tmpl_id.uom_id.id,
    #                         'product_uom_qty': item.demand_qty,
    #                         'location_id': item.location_id.id,
    #                         'location_dest_id': item.location_dest_id.id,
    #                         'partner_id': self.env.user.partner_id.id,
    #                         'ref': item.reference,
    #                         'picking_id': get_pending_picking.id
    #                     })
    #                     item.state = 'old'
    #                     item.dr_picking_id = get_pending_picking.id
    #                 # if no condition match create new picking
    #                 else:
    #                     move_lines.append((0, 0, {
    #                         'product_id': item.product_id.id,
    #                         'description_picking': item.product_id.product_tmpl_id.name,
    #                         'name': item.product_id.product_tmpl_id.name,
    #                         'product_uom': item.product_id.product_tmpl_id.uom_id.id,
    #                         'product_uom_qty': item.demand_qty,
    #                         'location_id': item.location_id.id,
    #                         'location_dest_id': item.location_dest_id.id,
    #                         'partner_id': self.env.user.partner_id.id,
    #                         'ref': item.reference,
    #                     }))
    #
    #                     if move_lines:
    #                         requisition = requisition_model.create({
    #                             'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
    #                                                                                          limit=1).id if item.part_line_id.stock_type == 'warranty' else
    #                             self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
    #                             'item_type': stock_type if stock_type == 'warranty' else 'non_warranty',
    #                             'partner_id': self.env.user.partner_id.id,
    #                             'branch_id': self.env.user.branch_id.id,
    #                             'location_id': location_id,
    #                             'location_dest_id': location_dest_id,
    #                             'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id', '=', self.env[
    #                                 'stock.warehouse'].sudo().search([('lot_stock_id', '=', location_id)], limit=1).id),
    #                                                                                              ('code', '=', 'internal')],
    #                                                                                             limit=1).id,
    #                             'move_ids_without_package': move_lines,
    #                             'is_request_requisition': True,
    #                             'is_nonwarranty_so_to_warranty_part': True if (
    #                                     item.request_diagnosis_id.warranty.id in self.env['warranty.status'].sudo().search(
    #                                 [('name', '=ilike', 'Non-Warranty%')]).ids and item.stock_type == 'warranty') else False,
    #                             # 'operating_unit_dest_id':item.request_diagnosis_id.order_id.departments.id,
    #                             'operating_unit_dest_id': item.request_diagnosis_id.department_id.id,
    #                             'origin': item.request_diagnosis_id.name,
    #                             'so_reference': item.request_diagnosis_id.order_id.order_no,
    #                         })
    #                         # requisition.action_confirm()
    #                         if requisition.is_nonwarranty_so_to_warranty_part:
    #                             requisition.state = 'submitted_for_approval'
    #                             # for line in requisition.move_ids_without_package:
    #                             #     line.state = 'submitted_for_approval'
    #                         else:
    #                             requisition.state = 'confirmed'
    #                             for line in requisition.move_ids_without_package:
    #                                 line.state = 'confirmed'
    #                         requisitions.append(requisition)
    #                         item.state = 'old'
    #                         item.dr_picking_id = requisition.id
    #     for rec in self:
    #         repair_status = self.env['repair.status'].search(
    #             [('repair_status', '=ilike', 'Part In Transit%'), ('transection_type', '=',
    #                                                                           self.env['transection.type'].search([(
    #                                                                                                                'name',
    #                                                                                                                '=ilike',
    #                                                                                                                'Part In Transit%')]).id)])
    #         rec.repair_status_id = repair_status.id
    #     return True
    #     # return {
    #     #     'type': 'ir.actions.act_window',
    #     #     'name': 'Requisition',
    #     #     'view_mode': 'form',
    #     #     'res_model': 'stock.picking',
    #     #     'res_id': requisitions[0].id,
    #     #     'view_id': self.env.ref('usl_service_erp.stock_picking_inherit_form_view').id,
    #     #     'target': 'current',
    #     # }

    def action_create_return(self, return_data):
        """Create return requisitions for items that need to be returned.Groups return items by location and destination."""
        # if not self.location_dest_id:
        #     raise ValidationError(_("Requested stock destination location mandatory."))
        requisition_model = self.env['stock.picking']
        location_groups = defaultdict(list)
        for item in return_data:
            if not item.location_dest_id:
                raise UserError(_("Return destination location missing."))
            location_key = (item.location_id.id, item.location_dest_id.id)
            location_groups[location_key].append(item)

        requisitions = []
        for (location_id, location_dest_id), items in location_groups.items():
            move_lines = []

            for item in items:
                stock_move_lines = []
                transferred_serial_lot = ""
                if item.product_id.tracking == 'serial':
                    for lot in item.lot_id:
                        if transferred_serial_lot != '':
                            transferred_serial_lot += '\n' + lot.name
                        else:
                            transferred_serial_lot = lot.name

                move_lines.append((0, 0, {
                    'product_id': item.product_id.id,
                    'description_picking': item.product_id.product_tmpl_id.name,
                    'name': item.product_id.product_tmpl_id.name,
                    'product_uom': item.product_id.product_tmpl_id.uom_id.id,
                    'product_uom_qty': item.return_qty,
                    'location_id': item.location_id.id,
                    'location_dest_id': item.location_dest_id.id,
                    'partner_id': item.dr_picking_id.allocate_by.id,
                    'ref': item.reference,
                    'move_line_ids': stock_move_lines,
                    'transferred_serial_field': transferred_serial_lot,
                    # 'operating_unit_id': self.order_id.departments.id,
                    'operating_unit_id': self.department_id.id,
                }))
            requisition = requisition_model.create({
                'partner_id': item.received_picking_id.allocate_by.id,
                'branch_id': self.env['res.users'].sudo().search(
                    [('partner_id', '=', item.received_picking_id.allocate_by.id)], limit=1).branch_id.id,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
                'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id', '=', self.env[
                    'stock.warehouse'].sudo().search([('lot_stock_id', '=', location_id)], limit=1).id),
                                                                                 ('code', '=', 'internal')],
                                                                                limit=1).id,
                'move_ids_without_package': move_lines,
                'is_return_requisition': True,
                'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
                                                                             limit=1).id if item.part_line_id.stock_type == 'warranty' else
                self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
                # 'operating_unit_id': self.order_id.departments.id,
                'operating_unit_id': self.department_id.id,
                'origin': self.repair_no
            })
            # requisition.action_set_quantities_to_reservation()
            requisition.action_assign()
            requisition.action_confirm()
            for stock_move in requisition.move_ids_without_package:
                if stock_move.product_id.tracking == 'serial':
                    stock_move.clear_previous_lot()
                    stock_move.get_lot_serial()

            requisition.button_submit_approval()
            for line in requisition.move_ids_without_package.move_line_ids:
                line.picking_id = requisition.id
            for item in items:
                item.dr_picking_id = requisition.id
        return True

    def action_create_consumption(self, get_executable_line):
        """Create consumption records and delivery transfers for consumed items. Handles both serial and non-serial tracked products."""
        for rec in self:
            location_groups = defaultdict(list)
            requisition_model = self.env['stock.picking']
            for item in get_executable_line:
                if item.demand_qty - item.return_qty > 0:
                    location_key = (item.location_dest_id.id, 5)
                    location_groups[location_key].append(item)
            for (location_id, location_dest_id), items in location_groups.items():
                move_lines = []
                consumption_data = self.env['so.item.consumption']
                for item in items:
                    stock_move_lines = []
                    # Determine stock type name for searching
                    stock_type_name = 'Warranty' if item.stock_type == 'warranty' else 'Non-Warranty'
                    # Search for cost price line
                    cost_price_line = self.env['stock.type.cost.price'].sudo().search([
                        ('product_product_id', '=', item.product_id.id),
                        ('stock_type_id.name', '=', stock_type_name), ], limit=1)

                    if cost_price_line:
                        unit_price = cost_price_line.cost_price
                    else:
                        # Fallback to product's standard price if no cost price line found
                        unit_price = 0
                    transferred_serial_lot = ""
                    if item.product_id.tracking == 'serial':
                        for lot in item.allocated_lot - item.lot_id:
                            if transferred_serial_lot != '':
                                transferred_serial_lot += '\n' + lot.name
                            else:
                                transferred_serial_lot = lot.name

                    if item.product_id.tracking == 'none':
                        consumption_data += self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.order_id.id,
                            'diagnosis_id': rec.id,
                            'location_id': item.location_dest_id.id,
                            'branch_id': self.env.user.branch_id.id,
                            'part_line_id': item.part_line_id.id,
                            'product_id': item.product_id.id,
                            'new_serial': item.part_line_id.new_serial,
                            'consume_quantity': item.demand_qty - item.return_qty,
                            'consumed_status': 'consumed',
                            'stock_type': item.part_line_id.stock_type,
                            'unit_price': unit_price,

                        })

                    if item.product_id.tracking == 'serial':
                        allocated_lots = self.env['stock.lot']
                        for lot in item.allocated_lot - item.lot_id:
                            # stock_move_lines.append((0, 0, {
                            #     'product_id': item.product_id.id,
                            #     'product_uom_id': item.product_id.product_tmpl_id.uom_id.id,
                            #     'qty_done': 1,
                            #     'location_id': item.location_dest_id,
                            #     'location_dest_id': 5,
                            #     'lot_id': lot.id,
                            #     'lot_name': lot.name
                            # }))
                            allocated_lots += lot
                        consumption_data += self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.order_id.id,
                            'diagnosis_id': rec.id,
                            'location_id': item.location_dest_id.id,
                            'branch_id': self.env.user.branch_id.id,
                            'part_line_id': item.part_line_id.id,
                            'product_id': item.product_id.id,
                            'consume_quantity': item.demand_qty - item.return_qty,
                            'consumed_status': 'consumed',
                            'allocated_lot': allocated_lots.ids,
                            'stock_type': item.part_line_id.stock_type,
                            'unit_price':unit_price,
                        })

                    move_lines.append((0, 0, {
                        'product_id': item.product_id.id,
                        'description_picking': item.product_id.product_tmpl_id.name,
                        'name': item.product_id.product_tmpl_id.name,
                        'product_uom': item.product_id.product_tmpl_id.uom_id.id,
                        'product_uom_qty': item.demand_qty,
                        'location_id': item.location_id.id,
                        'location_dest_id': item.location_dest_id.id,
                        'partner_id': self.env.user.partner_id.id,
                        'ref': item.reference,
                        # 'operating_unit_id': rec.order_id.departments.id,
                        'operating_unit_id': rec.department_id.id,
                        'transferred_serial_field_for_delivery': transferred_serial_lot,
                    }))
                consumption = requisition_model.create({
                    'partner_id': self.env.user.partner_id.id,
                    'branch_id': self.env.user.branch_id.id,
                    'location_id': location_id,
                    'location_dest_id': location_dest_id,
                    'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id', '=', self.env[
                        'stock.warehouse'].sudo().search([('lot_stock_id', '=', location_id)], limit=1).id),
                                                                                     ('code', '=', 'outgoing')],
                                                                                    limit=1).id,
                    'move_ids_without_package': move_lines,
                    'is_so_consumption_delivery': True,
                    'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
                                                                                 limit=1).id if item.part_line_id.stock_type == 'warranty' else
                    self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
                    # 'operating_unit_id': rec.order_id.departments.id,
                    'operating_unit_id': rec.department_id.id,
                    'origin': rec.name

                })

                # for line in consumption_data:
                #     line.consumed_picking_id = consumption.id
                consumption_data.write({
                    'consumed_picking_id': consumption.id
                })

                consumption.action_assign()
                consumption.action_confirm()
                consumption.state = 'assigned'
                # consumption.action_set_quantities_to_reservation()

                for stock_move in consumption.move_ids_without_package:
                    if stock_move.product_id.tracking == 'serial':
                        stock_move.clear_all_line()
                        stock_move.onchange_transferred_serial_field_for_delivery()
                for line in consumption.move_ids_without_package.move_line_ids:
                    line.picking_id = consumption.id
        return True

    def action_create_extra_consumption(self, get_executable_line):
        """Create extra consumption records when consumed quantity exceeds requested quantity.Only creates extra consumption for the difference beyond what was originally requested."""
        for rec in self:
            for add_part in rec.add_part_line:
                # chk extra consumption need to create or not
                if add_part.total_consume_qty - add_part.quantity > 0 and add_part.total_consume_qty > add_part.stock_availability:
                    # get all consume and unconsume line to chk existing created extra line
                    all_consume_unconsume_line = rec.consume_item_ids + rec.unconsume_item_ids
                    total_extra_for_part_line = sum(all_consume_unconsume_line.filtered(
                        lambda x: x.part_line_id.id == add_part.id and x.extra_consumption == True).mapped(
                        'consume_quantity'))
                    # chk created extra consume line is less then need to be created extra consumption
                    if add_part.total_consume_qty - add_part.quantity > total_extra_for_part_line:
                        get_need_to_create_extra = (
                                                           add_part.total_consume_qty - add_part.quantity) - total_extra_for_part_line
                        # if extra consumption find to be created create it
                        if get_need_to_create_extra > 0:
                            stock_type_name = 'Warranty' if add_part.stock_type == 'warranty' else 'Non-Warranty'
                            # Search for cost price line
                            cost_price_line = self.env['stock.type.cost.price'].sudo().search([
                                ('product_product_id', '=', add_part.part_id.id),
                                ('stock_type_id.name', '=', stock_type_name), ], limit=1)

                            if cost_price_line:
                                unit_price = cost_price_line.cost_price
                            else:
                                # Fallback to product's standard price if no cost price line found
                                unit_price = 0
                            extra_consumption_data = self.env['so.item.consumption'].sudo().create({
                                'so_id': rec.order_id.id,
                                'diagnosis_id': rec.id,
                                'branch_id': self.env.user.branch_id.id,
                                'part_line_id': add_part.id,
                                'product_id': add_part.part_id.id,
                                'consume_quantity': get_need_to_create_extra,
                                'consumed_status': 'pending',
                                'extra_consumption': True,
                                'stock_type': add_part.stock_type,
                                'unit_price': unit_price,
                            })

    def action_receive_requsition(self):
        """Process received requisitions by validating pickings, creating returns for excess items,and creating consumption records. Handles the complete receipt workflow."""

        for rec in self:
            repair_status = self.env['repair.status'].search(
                [('repair_status', '=ilike', 'Under Repair%'), ('transection_type', '=',
                                                                              self.env['transection.type'].search([(
                                                                                                                   'name',
                                                                                                                   '=ilike',
                                                                                                                   'Under Repair%')]).id)])
            rec.repair_status_id = repair_status.id
            get_executable_line = self.env['stock.request.item']
            get_returnable_line = self.env['stock.request.item']
            get_pickings = rec.pending_stock_request_item_ids.filtered(
                lambda x: x.dr_picking_state == 'assigned').dr_picking_id
            for line in rec.pending_stock_request_item_ids.filtered(lambda x: x.dr_picking_state == 'assigned'):
                for picking in get_pickings:
                    if line.dr_picking_id.id == picking.id:
                        if line.return_qty > 0:
                            get_returnable_line += line
                        get_executable_line += line
                        picking.button_validate()
                        line.receive_status = 'received'
            returnable_stock_request_item_line = self.env['stock.request.item']
            for line in get_returnable_line:
                returnable_stock_request_item_line += self.env['stock.request.item'].create({
                    'request_picking_id': None,
                    'request_diagnosis_id': line.request_diagnosis_id.id,
                    'product_id': line.product_id.id,
                    'demand_qty': line.demand_qty,
                    'receive_qty': line.demand_qty,
                    'return_qty': line.return_qty,
                    'location_id': line.location_dest_id.id,
                    'location_dest_id': line.location_id.id,
                    'reference': picking.name or line.request_diagnosis_id.repair_no,
                    'part_line_id': line.part_line_id.id,
                    'state': 'new',
                    'receive_status': 'return',
                    'lot_id': line.lot_id.ids,
                    'received_picking_id': line.dr_picking_id.id
                })
                line.part_line_id.request_qty -= line.return_qty

            # For Consume Quantity Update
            for result in self.pending_stock_request_item_ids:
                qty = result.demand_qty
                record = self.env['add.part'].search([('id', '=', result.part_line_id.id)])
                record.write({
                    'consume_qty': record.consume_qty + qty,
                })

            create_return_stock_return_picking = rec.action_create_return(returnable_stock_request_item_line)
            create_consumption = rec.action_create_consumption(get_executable_line)
            create_extra_consumption = rec.action_create_extra_consumption(get_executable_line)

            # location_groups = defaultdict(list)
            # requisition_model=self.env['stock.picking']
            # for item in get_executable_line:
            # # for item in rec.pending_stock_request_item_ids:
            #     location_key = (item.location_dest_id.id,5)
            #     location_groups[location_key].append(item)
            # requisitions = []
            # for (location_id, location_dest_id), items in location_groups.items():
            #     move_lines = []
            #
            # for item in items:
            #     stock_move_lines = []
            #     if item.product_id.tracking=='none':
            #         stock_move_lines.append((0,0,{
            #             'product_id': item.product_id.id,
            #             'product_uom_id': item.product_id.product_tmpl_id.uom_id.id,
            #             'qty_done': item.demand_qty,
            #             'location_id': item.location_dest_id,
            #             'location_dest_id': 5
            #         }))
            #     if item.product_id.tracking=='serial':
            #         for move in item.dr_picking_id.move_ids.without_package.filtered(lambda x:x.product_id.id==item.product_id.id):
            #             for line in move.move_line_ids:
            #                 stock_move_lines.append((0, 0, {
            #                     'product_id': item.product_id.id,
            #                     'product_uom_id': item.product_id.product_tmpl_id.uom_id.id,
            #                     'qty_done': 1,
            #                     'location_id': item.location_dest_id,
            #                     'location_dest_id': 5,
            #                     'lot_id':line.lot_id.id,
            #                     'lot_name':line.lot_id.name
            #                 }))
            #
            #
            #     move_lines.append((0, 0, {
            #         'product_id': item.product_id.id,
            #         'description_picking': item.product_id.product_tmpl_id.name,
            #         'name': item.product_id.product_tmpl_id.name,
            #         'product_uom': item.product_id.product_tmpl_id.uom_id.id,
            #         'product_uom_qty': item.demand_qty,
            #         'location_id': item.location_id.id,
            #         'location_dest_id': item.location_dest_id.id,
            #         'partner_id': self.env.user.partner_id.id,
            #         'ref': item.reference,
            #         'move_line_ids':stock_move_lines,
            #         'operating_unit_id': rec.order_id.departments.id
            #     }))
            # requisition = requisition_model.create({
            #     'partner_id': self.env.user.partner_id.id,
            #     'branch_id': self.env.user.branch_id.id,
            #     'location_id': location_id,
            #     'location_dest_id': location_dest_id,
            #     'picking_type_id': self.env.ref('stock.picking_type_out').id,
            #     'move_ids_without_package': move_lines,
            #     'is_consumption_delivery': True,
            #     'stock_type_id': self.env['stock.type.config'].sudo().search([('name','=','Warranty')],limit=1).id  if item.part_line_id.stock_type=='warranty' else self.env['stock.type.config'].sudo().search([('name','=','Non-Warranty')],limit=1).id,
            #     'operating_unit_id': rec.order_id.departments.id,
            #     'orgin':rec.repair_no
            #
            # })
            # requisition.action_confirm()
            # for line in requisition.move_ids_without_package.move_line_ids:
            #     line.picking_id=requisition.id

    def _set_line_domain(self):
        """Set domain for diagnosis repair lines based on user permissions.Service managers see all lines, engineers see only their assigned lines."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            return []
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            return [('id', 'in',
                     self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)]).ids)]
        else:
            return [('id', '=', 0)]

    def _set_add_part_domain(self):
        """Set domain for add part lines based on user permissions and assigned symptoms.Service managers see all parts, engineers see only parts for their assigned symptoms."""
        get_dr_wise_line = self.env['diagnosis.repair.lines']
        if self.env.user.has_group('usl_service_erp.group_service_manager') or self.env.user.has_group('usl_service_erp.group_so_executive'):
            return []
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            get_diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)])
            # get_all_add_part_line=self.env['diagnosis.repair.line'].sudo().search([])
            get_diagnosis_repair = get_diagnosis_line.diagnosis_repair
            for dr in get_diagnosis_repair:
                get_dr_wise_line = get_diagnosis_line.filtered(lambda x: x.diagnosis_repair == dr).symptoms
                # get_dr_wise_add_part=self.env['add.part'].sudo().search([('symptom_id','in',)])

            return [('symptom_id', 'in', get_dr_wise_line.ids)]

            # return [('id', 'in',self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)]).ids)]
        else:
            return [('symptom_id', '=', 0)]

    def _set_stock_request_domain(self):
        """Set domain for stock request items based on user permissions and assigned parts.Shows only new stock requests that haven't been received or returned."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'new'),
                    ('receive_status', '!=', 'return')]

        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            # get_diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)])
            # # get_all_add_part_line=self.env['diagnosis.repair.line'].sudo().search([])
            # get_diagnosis_repair = get_diagnosis_line.diagnosis_repair
            # for dr in get_diagnosis_repair:
            #     get_dr_wise_line = get_diagnosis_line.filtered(lambda x: x.diagnosis_repair == dr).symptoms
            #     get_dr_wise_add_part=self.env['add.part'].sudo().search([('symptom_id','in',get_dr_wise_line.ids)])
            #
            # return [('part_line_id', 'in', get_dr_wise_add_part.ids),('state','=','new')]
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'new'),
                    ('receive_status', '!=', 'return')]
        else:
            return [('part_line_id', '=', 0)]

    def _set_old_stock_request_domain(self):
        """ Set domain for pending stock request items (state='old', receive_status='pending').These are requests that have been processed but not yet received."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),
                    ('receive_status', '=', 'pending')]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            # get_diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)])
            # get_diagnosis_repair = get_diagnosis_line.diagnosis_repair
            # for dr in get_diagnosis_repair:
            #     get_dr_wise_line = get_diagnosis_line.filtered(lambda x: x.diagnosis_repair == dr).symptoms
            #     get_dr_wise_add_part = self.env['add.part'].sudo().search([('symptom_id', 'in', get_dr_wise_line.ids)])
            # return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),('receive_status','=','pending')]
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),
                    ('receive_status', '=', 'pending')]
        else:
            return [('part_line_id', '=', 0)]

    def _set_old_received_stock_request_domain(self):
        """Set domain for received stock request items (state='old', receive_status='received').These are requests that have been fully received."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),
                    ('receive_status', '=', 'received')]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            # get_diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)])
            # get_diagnosis_repair = get_diagnosis_line.diagnosis_repair
            # for dr in get_diagnosis_repair:
            #     get_dr_wise_line = get_diagnosis_line.filtered(lambda x: x.diagnosis_repair == dr).symptoms
            #     get_dr_wise_add_part = self.env['add.part'].sudo().search([('symptom_id', 'in', get_dr_wise_line.ids)])
            # return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),('receive_status','=','pending')]
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),
                    ('receive_status', '=', 'received')]
        else:
            return [('part_line_id', '=', 0)]

    def _set_old_return_stock_request_domain(self):
        """Set domain for returned stock request items (state='new', receive_status='return').These are items that need to be returned."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'new'),
                    ('receive_status', '=', 'return')]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            # get_diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('engineer', '=', self.env.user.id)])
            # get_diagnosis_repair = get_diagnosis_line.diagnosis_repair
            # for dr in get_diagnosis_repair:
            #     get_dr_wise_line = get_diagnosis_line.filtered(lambda x: x.diagnosis_repair == dr).symptoms
            #     get_dr_wise_add_part = self.env['add.part'].sudo().search([('symptom_id', 'in', get_dr_wise_line.ids)])
            # return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'old'),('receive_status','=','pending')]
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('state', '=', 'new'),
                    ('receive_status', '=', 'return')]
        else:
            return [('part_line_id', '=', 0)]

    # def _set_manual_consume_domain(self):
    #     if self.env.user.has_group('usl_service_erp.group_service_manager'):
    #         get_diagnosis_line = self.diagnosis_repair_lines_ids
    #         get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
    #
    #         return [('part_line_id', 'in', get_dr_wise_add_part.ids),
    #                 ('consumed_status', '=', 'consumed')]
    #     elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
    #         get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
    #         get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
    #         return [('part_line_id', 'in', get_dr_wise_add_part.ids),('consumed_status', '=', 'consumed')]
    #     else:
    #         return [('part_line_id', '=', 0)]

    def _set_consume_domain(self):
        """Set domain for consumed items (consumed_status in consumed, pending, in_approval).Shows items that are either consumed or in process of consumption."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids),
                    ('consumed_status', 'in', ('consumed', 'pending', 'in_approval'))]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids),
                    ('consumed_status', 'in', ('consumed', 'pending', 'in_approval'))]
        else:
            return [('part_line_id', '=', 0)]

    def _set_unconsume_domain(self):
        """Set domain for unconsumed items (consumed_status='unconsumed').Shows items that were not consumed."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids),
                    ('consumed_status', '=', 'unconsumed')]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('consumed_status', '=', 'unconsumed')]
        else:
            return [('part_line_id', '=', 0)]

    """
    1. Set domain for unconsumed parts history
    2. move unconsumed parts from Unconsumed Parts
    """
    def _set_unconsume_history_domain(self):
        """Set domain for unconsumed items (consumed_status='unconsumed').Shows items that were not consumed."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids),
                    ('consumed_status', '=', 'reconsumed')]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids), ('consumed_status', '=', 'reconsumed')]
        else:
            return [('part_line_id', '=', 0)]

    def _set_price_query_domain(self):
        """Set domain for price query lines based on user permissions and assigned parts."""
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)

            return [('part_line_id', 'in', get_dr_wise_add_part.ids)]
        elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
            get_diagnosis_line = self.diagnosis_repair_lines_ids.filtered(lambda x: x.engineer.id == self.env.user.id)
            get_dr_wise_add_part = self.add_part_line.filtered(lambda x: x.symptom_id in get_diagnosis_line.symptoms)
            return [('part_line_id', 'in', get_dr_wise_add_part.ids)]
        else:
            return [('part_line_id', '=', 0)]

    def customer_consent(self):
        for rec in self:
            rec.is_customer_consent = False
            repair_status = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Waiting for Customer Consent%')
            ])
            rec.repair_status_id = repair_status.id

    @api.depends('company_id')
    def _compute_hide_resolve_location(self):
        for rec in self:
            if rec.branch_location_id.id == rec.order_id.branch_name.id:
                rec.hide_resolve_location = True
            else:
                rec.hide_resolve_location = False

    def resolve_location(self):
        for rec in self:
            rec.branch_location_id = rec.order_id.branch_name.id

    def action_agree(self):
        """Mark all diagnosis repair lines as confirmed by customer with current timestamp and user.Uses SQL for performance with large datasets"""
        for rec in self:
            rec.is_agree_customer = False
            # Use SQL to update all diagnosis_repair_lines_ids
            # if rec.diagnosis_repair_lines_ids:
                # line_ids = tuple(rec.diagnosis_repair_lines_ids.ids)
            line_ids = tuple(self.ids)
            query = """
                UPDATE diagnosis_repair_lines
                SET customer_confirmation = %s,
                    confirmation_date = NOW(),
                    confirmation_by = %s
                WHERE diagnosis_repair IN %s
            """
            self.env.cr.execute(query, ('confirmed', self.env.user.id, line_ids))
            repair_status = self.env['repair.status'].search(
                [('repair_status', '=ilike', 'Part In Transit%'), ('transection_type', '=',
                                                                   self.env['transection.type'].search([(
                                                                       'name',
                                                                       '=ilike',
                                                                       'Part In Transit%')]).id)])
            rec.repair_status_id = repair_status.id

    def action_disagree(self):
        """Mark diagnosis repair lines as cancelled by customer with current timestamp and user. Handles warranty and non-warranty cases differently, including part cleanup for warranty cases."""
        for rec in self:
            rec.is_agree_customer = False
            rec.is_cancel_completed_diagnosis = True
            if rec.warranty.is_warranty == True:
                rec.is_cancel_diagnosis = True

                # Get diagnosis repair line IDs that have add_part_lines with stock_type = 'none'
                diagnosis_line_ids = []
                for diagnosis_line in rec.diagnosis_repair_lines_ids:
                    # Check if this diagnosis line has any add_part_lines with stock_type = 'none'
                    has_none_stock_parts = self.env['add.part'].search([('diagnosis_id', '=', rec.id),('symptom_id', '=', diagnosis_line.symptoms.id),('stock_type', '=', 'none')
                    ], limit=1)

                    if has_none_stock_parts:
                        diagnosis_line_ids.append(diagnosis_line.id)

                if diagnosis_line_ids:
                    line_ids = tuple(diagnosis_line_ids)
                    query = """
                        UPDATE diagnosis_repair_lines
                        SET customer_confirmation = 'confirmed',
                            confirmation_date = NOW(),
                            confirmation_by = %s
                        WHERE id IN %s
                    """
                    self.env.cr.execute(query, (self.env.user.id, line_ids))
                    has_none_stock_parts.unlink()

            else:
                # For non-warranty cases, update all lines (original behavior)
                line_ids = tuple(rec.diagnosis_repair_lines_ids.ids)
                if line_ids:
                    query = """
                        UPDATE diagnosis_repair_lines
                        SET customer_confirmation = 'cancelled',
                            confirmation_date = NOW(),
                            confirmation_by = %s,
                            diagnosis_status = 'cancel_completed'
                        WHERE id IN %s
                    """
                    self.env.cr.execute(query, (self.env.user.id, line_ids))

    # def action_disagree(self):
    #     for rec in self:
    #         rec.is_agree_customer = False
    #         rec.is_cancel_completed_diagnosis = True
    #         if rec.warranty.is_warranty == True:
    #             rec.is_cancel_diagnosis = True
    #
    #         # if rec.diagnosis_repair_lines_ids:
    #             # line_ids = tuple(rec.diagnosis_repair_lines_ids.ids)
    #         line_ids = tuple(self.ids)
    #         query = """
    #             UPDATE diagnosis_repair_lines
    #             SET customer_confirmation = 'cancelled',
    #                 confirmation_date = NOW(),
    #                 confirmation_by = %s
    #             WHERE diagnosis_repair IN %s
    #         """
    #         self.env.cr.execute(query, (self.env.user.id, line_ids))

    # def action_agree(self):
    #     for rec in self:
    #         repair_status = self.env['repair.status'].search([
    #             ('repair_status', '=ilike', 'Under Repair%'),
    #             ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Under Repair%')]).id)
    #         ])
    #         rec.repair_status_id = repair_status.id
    #         for line in self.diagnosis_repair_lines_ids:
    #             line.sudo().write({
    #                 'customer_confirmation': 'confirmed',
    #                 'confirmation_date': fields.datetime.now(),
    #                 'confirmation_by': self.env.user.id,
    #             })
    #
    # def action_disagree(self):
    #     for rec in self:
    #         rec.is_cancel_diagnosis = True
    #         for line in self.diagnosis_repair_lines_ids:
    #             line.sudo().write({
    #                 'customer_confirmation': 'cancelled',
    #                 'confirmation_date': fields.datetime.now(),
    #                 'confirmation_by': self.env.user.id
    #             })

    def action_send_to_customer(self):
        """Update repair status to 'Product Return To Customer' and update transaction logs.Resets cancellation flags when product is returned to customer."""
        for rec in self:
            repair_status = self.env['repair.status'].search([ ('repair_status', '=ilike', 'Product Return To Customer%'), ('transection_type', '=',
                 self.env['transection.type'].search([('name', '=ilike', 'Product Return To Customer%')]).id)])
            rec.repair_status_id = repair_status.id
            rec.is_cancel_completed_diagnosis = False
            if rec.warranty.is_warranty == True:
                rec.is_cancel_diagnosis = False
            log_ids = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            if log_ids:
                log_ids.write({
                    'product_return_to_customer_date': datetime.now(),
                    'product_return_to_customer_by': self.env.user.id,
                    'product_return_to_customer_by_name': self.env.user.partner_id.name,
                })
            rec.repair_date_end = datetime.now()

    def action_send_to_stbl(self):
        """Update repair status to 'Sales Return(STBL)' and reset cancellation flags.Used when products need to be returned to STBL (Sales Team/Back to Location)."""
        for rec in self:
            repair_status = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Sales Return(STBL)%')
            ])
            rec.repair_status_id = repair_status.id
            rec.is_cancel_diagnosis = False
            rec.is_cancel_completed_diagnosis = False
            rec.repair_date_end = datetime.now()

    def action_diagnosis_cancel(self):
        """Cancel diagnosis by updating repair status and setting all diagnosis lines to cancel status."""
        for rec in self:
            #
            repair_status = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Canceled/Delivered%'),
                ('transection_type', '=',
                 self.env['transection.type'].search([('name', '=ilike', 'Canceled/Delivered%')]).id)
            ])
            rec.repair_status_id = repair_status.id
            rec.is_cancel_diagnosis = False
            for line in self.diagnosis_repair_lines_ids:
                line.write({
                    'diagnosis_status': 'cancel',
                })
            rec.repair_date_end = datetime.now()
    def action_transfer_to_dept(self):
        """ Create or show transfer to delivery department picking.Returns appropriate action based on whether transfers already exist."""
        global pickings
        for rec in self:
            destination_type = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Transfer To Delivery Department%'),
                ('transection_type', '=',
                 self.env['transection.type'].search([('name', '=ilike', 'Transfer To Delivery%')]).id)
            ])
            order_transfer_id = self.env['service.transaction.log'].search(
                [('service_order_id', '=', rec.order_id.id)]).order_transfer_id
            # picking_id = self.env['stock.warehouse'].search([
            #     ('branch_id', '=', order_transfer_id.transfer_to_branch.id),
            #     ('is_returnable_warehouse', '=', True)
            # ]).int_type_id
            # warehouse = self.env['stock.warehouse'].search([
            #     ('branch_id', '=', order_transfer_id.transfer_to_branch.id),
            #     ('is_returnable_warehouse', '=', True),
            #     # Add more specific criteria if available
            #     # ('code', '=', 'RETURN'),  # Example if you have a specific code
            # ], limit=1)
            warehouse = self.env['stock.warehouse'].search([
                ('branch_id', '=', self.branch_location_id.id),
                ('is_returnable_warehouse', '=', True),
                # Add more specific criteria if available
                # ('code', '=', 'RETURN'),  # Example if you have a specific code
            ], limit=1)
            picking_type_id = warehouse.int_type_id.id if warehouse and warehouse.int_type_id else False

            result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_cancel_order_transfer')
            exist_picking_id = self.env['stock.picking'].search([
                ('service_order_id', 'in', rec.order_id.ids),
                ('origin', '=', rec.name),
                ('is_cancel_diagnosis_transfer', '=', True)
            ])

            if exist_picking_id:
                result['domain'] = [('id', 'in', exist_picking_id.ids)]
            else:
                result['context'] = {'default_service_order_id': rec.order_id.ids,
                                     'default_operating_unit_id': order_transfer_id.operating_unit_dest_id.id if order_transfer_id else self.department_id.id,
                                     'default_operating_unit_dest_id': order_transfer_id.operating_unit_id.id,
                                     'default_branch_id': order_transfer_id.transfer_to_branch.id if order_transfer_id else self.branch_location_id.id,
                                     'default_transfer_to_branch': order_transfer_id.branch_id.id if order_transfer_id else self.branch_location_id.id,
                                     'default_origin': rec.name,
                                     'default_destination_type': destination_type.id,
                                     'default_location_dest_id': order_transfer_id.location_id.id,
                                     'default_is_cancel_diagnosis_transfer': True,
                                     # 'default_picking_type_id': picking_type_id.ids[0]}
                                     'default_picking_type_id':  picking_type_id}

                res = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer', False)
                form_view = [(res and res.id or False, 'form')]
                result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                               view != 'form']
                result['context']
            return result

    def action_skip_qc(self):
        ready_status = self.env['repair.status'].sudo().search([('repair_status', '=ilike', 'Ready To Deliver')],limit=1)
        if ready_status:
            query = """update diagnosis_repair set repair_status_id={} where id = {}""".format(ready_status.id, self.id)
            self._cr.execute(query=query)
            self.hide_skip_qc_button = False
            self.hide_transfer_button = True

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        """Custom read_group implementation to ensure all repair statuses are shown in groups,even when they have no records. Maintains proper ordering by status sequence."""
        # Call the original read_group method
        res = super(DiagnosisRepair, self).read_group(domain, fields, groupby, offset=offset, limit=limit,
                                                      orderby=orderby,
                                                      lazy=lazy)

        # Check if the groupby is on repair_status_id
        if 'repair_status_id' in groupby:
            # Fetch all statuses from the 'repair.status' model and order by the desired field (e.g., 'sequence')
            all_statuses = self.env['repair.status'].search([('is_engineer_activity', '=', True)],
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

            # Sort the result based on the status sequence or any other order you need
            # res = sorted(res, key=lambda group: group['repair_status_id'][0] if group['repair_status_id'] else 0)
            res = sorted(res, key=lambda group: group.get('sequence', 0))

        return res

    # @api.onchange('diagnosis_repair_lines_ids')
    # def set_repair_status(self):
    #     for rec in self:
    #         if rec.diagnosis_repair_lines_ids:
    #             get_task_status=rec.diagnosis_repair_lines_ids.sorted('task_status_seq', reverse=False)[:1]
    #             rec.order_id.repair_status1=get_task_status.task_status1.id
    #             # rec.repair_status_id=rec.order_id.repair_status1.id
    #             rec.update({
    #                 'repair_status_id':rec.order_id.repair_status1.id
    #             })

    @api.depends('engineer')
    def _set_current_repair_status(self):
        """Compute available repair statuses for selection based on engineer activity permissions."""
        self.compute_current_repair_status = self.env['repair.status'].sudo().search(
            [('is_engineer_activity', '=', True)]).ids

    def set_status_function(self):
        """ Set test flag based on whether any diagnosis line has 'Ready For QC' status."""
        for rec in self:
            if rec.diagnosis_repair_lines_ids.task_status1.repair_status == 'Ready For QC':

                rec.test = True
            else:
                rec.test = False

    def action_delete(self):
        """Delete all diagnosis repair lines from the current record."""
        for rec in self:
            rec.diagnosis_repair_lines_ids = [(5, 0, 0)]

    def _requisition(self):
        """ Compute requisition flag based on part requirements and customer confirmation.Shows requisition button when parts are needed and customer has confirmed."""
        if self.diagnosis_repair_lines_ids:
            for rec in self.diagnosis_repair_lines_ids:
                if rec.part_check == 0:
                    if rec.customer_confirmation == 'confirmed':
                        self.requisition = True
                    else:
                        self.requisition = False
                else:
                    self.requisition = False
        else:
            self.requisition = False

    def requisition_button(self):
        """Open stock picking form for creating a new requisition.Pre-fills context with relevant default values."""

        delivery = self.env['stock.picking.type'].search(
            [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
             ('code', '=', 'internal')])

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.stock_picking_inherit_form_view').id,
            'context': {'default_reference': self.order_id.ids,
                        'default_picking_type_id': delivery.id,
                        'default_partner_id': self.customer.id,
                        'default_picking_user': True,
                        },
        }

    @api.onchange('diagnosis_repair_lines_ids')
    def set_child_warranty(self):
        """Automatically set customer confirmation to confirmed for warranty cases, when diagnosis repair lines are added or changed."""
        for rec in self.diagnosis_repair_lines_ids:
            if self.warranty.is_warranty == True:
                rec.customer_confirmation = 'confirmed'

    @api.depends('state')
    def _permission(self):
        """Compute permission flag based on repair status approval requirements and user access.Checks if current user is in the approval group for the current repair status."""
        for rec in self:
            if rec.repair_status_id.is_approval:
                if self.env.user.id in rec.repair_status_id.name.ids and self.env.user.branch_id.id in rec.repair_status_id.name.branch_id.ids:
                    rec.permission = True
                else:
                    rec.permission = False
            else:
                rec.permission = False

    @api.depends('state')
    def _approval(self):
        """ Compute approval flag based on whether current repair status requires approval."""
        for rec in self:
            rec.approval = False
            if rec.repair_status_id.is_approval:
                rec.approval = True
            else:
                rec.approval = False

    def _get_user_domain(self):
        """Get domain for engineer selection based on user groups.Returns service engineers for selection, or all users if no specific group found."""
        all_users = self.env['res.users'].sudo().search([])
        get_users = self.env.ref("usl_service_erp.group_service_engineer").users
        if not isinstance(get_users, bool) and get_users:
            domain = [('id', 'in', get_users.ids)]
        else:
            domain = [('id', 'in', all_users.ids)]
        return domain

    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit_for_approval', 'Submitted For Approval'),
        ('approved', 'Approved'),
        ('cancel', 'Canceled')], default='draft', string="Status", required=True)

    def action_test(self):
        """Placeholder test method."""
        return

    def action_service_for_approval(self):
        """Change state to 'submit_for_approval' to submit diagnosis for approval."""
        for rec in self:
            rec.state = 'submit_for_approval'

    # def action_approval(self):
    #     for rec in self:
    #         rec.state = 'approved'
    #         get_wanted_repair_status = self.env['repair.status'].sudo().search(
    #             [('repair_status', '=', 'Ready For QC')], limit=1)
    #         if rec.diagnosis_repair_lines_ids.task_status1.id == get_wanted_repair_status.id:
    #             rec.order_id.active = True
    #         else:
    #             rec.order_id.active = False

    def action_approval(self):
        """ Approve diagnosis repair and handle cancellation reason if any lines are cancelled.Updates order approval status and transaction logs."""
        for rec in self:
            if any(line.diagnosis_status == 'cancel' for line in rec.diagnosis_repair_lines_ids):
                return {
                    'type': 'ir.actions.act_window',
                    'name': 'Diagnosis Cancel Reason',
                    'res_model': 'diagnosis.cancel.reason',
                    'view_mode': 'form',
                    'target': 'new',
                    'context': {
                        'default_order_id': rec.order_id.id,
                        'default_diagnosis_id': rec.id,
                    },
                }
            rec.state = 'approved'
            rec.order_id.is_approved = True
            rec.order_id.all_readonly = True
            log_ids = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            if log_ids:
                log_ids.write({
                    'return_approve_by': self.env.user.id,
                    'return_approve_by_name': self.env.user.partner_id.name,
                    'return_approve_date_time': datetime.now()
                })

    def action_cancel(self):
        """Cancel diagnosis repair by changing state to 'cancel'."""
        for rec in self:
            rec.state = 'cancel'

    def action_draft(self):
        """ Reset diagnosis repair to draft state."""
        for rec in self:
            # Find the 'Under Diagnosis' repair status (following existing pattern)
            under_diagnosis_status = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Under Diagnosis%'),
                ('transection_type', '=', self.env['transection.type'].search(
                    [('name', '=ilike', 'Under Diagnosis%')], limit=1).id)
            ], limit=1)

            if under_diagnosis_status:
                rec.repair_status_id = under_diagnosis_status.id
            rec.state = 'draft'
            rec.is_diagnosis_complete = False
            rec.hide_skip_qc_button = False
            # Reset all diagnosis lines to pending and clear diagnosis timestamps
            for line in rec.diagnosis_repair_lines_ids:
                if line.diagnosis_status in ('pending', 'progress', 'diagnosis_complete', 'repair_progress', 'complete', 'forwarded', 'cancel', 'not_possible', 'product_not_available', 'cancel_completed'):
                    line.write({
                        'diagnosis_status': 'pending',
                        'is_replacement_service': False,
                        # 'diagnosis_end': False,
                    })

    @api.model
    def create(self, vals):
        """Override create method to generate sequence number for diagnosis repair."""
        if vals.get('name', _('New')) == _('New'):
            vals['name'] = self.env['ir.sequence'].next_by_code('diagnosis.repair') or _('New')
        res = super(DiagnosisRepair, self).create(vals)
        # res.order_id.diagnosis_repair_count += 1

        return res

    def write(self, vals):
        """Override write method to enforce repair status workflow rules and update related service order status. Prevents invalid status transitions and ensures data consistency across related records."""
        for rec in self:
            if 'warranty' in vals:
                if rec.order_id and vals['warranty']:
                    order_vals = {'warranty_status': vals['warranty']}

                    # Only add p_date if it exists and has a value
                    if vals.get('p_date'):
                        order_vals['p_date'] = vals['p_date']
                    else:
                        order_vals['p_date'] = False
                    # Update the related field in field.service
                    rec.order_id.sudo().write(order_vals)
            if 'p_date' in vals:
                if rec.order_id and vals['p_date']:
                    order_vals = {'p_date': vals['p_date']}
                    rec.order_id.sudo().write(order_vals)
            if rec.is_onsite_service and rec.order_id.service_type.is_logistic:
                pass
            else:
                ready_for_qc_state = self.env['repair.status'].sudo().search(
                    [('transection_type', '=', self.env['transection.type'].sudo().search(
                        [('name', '=ilike', 'ready for qc%')], limit=1).id)], limit=1)
                if 'repair_status_id' in vals and \
                        vals['repair_status_id'] == self.env['repair.status'].sudo().search([('transection_type', '=',
                                                                                              self.env[
                                                                                                  'transection.type'].sudo().search(
                                                                                                  [('name', '=ilike',
                                                                                                    'assigned%')],
                                                                                                  limit=1).id)], limit=1).id \
                        and not rec.repair_status_id.transection_type.name.__contains__('Assigned'):
                    raise ValidationError(
                        "Sorry you can not go back in Assign state from " + rec.repair_status_id.repair_status + " state")
                elif 'repair_status_id' in vals and \
                        vals['repair_status_id'] in self.env['repair.status'].sudo().search([('transection_type', 'in',
                                                                                              self.env[
                                                                                                  'transection.type'].sudo().search(
                                                                                                  ['|', '|', '|', (
                                                                                                  'name', '=ilike',
                                                                                                  'ready for qc%'),
                                                                                                   ('name', '=ilike',
                                                                                                    'ready to deliver%'),
                                                                                                   ('name', '=ilike',
                                                                                                    'Cancelled/Delivered%'),
                                                                                                   ('name', '=ilike',
                                                                                                    'Closed/Delivered%')]).ids)]).ids:
                    state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
                    if rec.qa_flag == False:

                        if state.sequence > ready_for_qc_state.sequence and not rec.order_id.reopen_state == 'waiting_for_reopen':
                            raise ValidationError(
                                _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))

                    get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
                        [('order_id', '=', rec.order_id.id)])
                    # for data in get_all_diagnosis_data_of_so:
                    #     for line in data.diagnosis_repair_lines_ids:
                    #         if line.diagnosis_status not in ('complete', 'cancel'):
                    #             raise ValidationError(
                    #                 _("Can't Update Status to: " + state.repair_status + " because \nEngineer: " + line.engineer.name + " has some incomplete work"))
                elif 'repair_status_id' in vals and \
                        vals['repair_status_id'] == self.env['repair.status'].sudo().search([('transection_type', '=',
                                                                                              self.env[
                                                                                                  'transection.type'].sudo().search(
                                                                                                  [('name', '=ilike',
                                                                                                    'Product Return To Customer%')],
                                                                                                  limit=1).id)],
                                                                                            limit=1).id:
                    get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
                        [('order_id', '=', rec.order_id.id)])
                    state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
                    for data in get_all_diagnosis_data_of_so:
                        for line in data.diagnosis_repair_lines_ids:
                            if line.diagnosis_status == 'complete':
                                raise ValidationError(
                                    _("Can't Update Status to: " + state.repair_status + " because \nEngineer: " + line.engineer.name + " has some completed work"))
                elif 'repair_status_id' in vals and self.env['repair.status'].browse(vals['repair_status_id']).unique_code != 'replaced':
                    if rec.qa_flag == False:
                        state = self.env['repair.status'].sudo().search([('id', '=', vals['repair_status_id'])], limit=1)
                        # and rec.repair_status_id.repair_status == 'QA Return'
                        if state.sequence > ready_for_qc_state.sequence and rec.repair_status_id.repair_status != 'QA Return':
                            raise ValidationError(
                                _('You can not go to ' + state.repair_status + ' repair status  from ' + rec.repair_status_id.repair_status))
                res = super(DiagnosisRepair, self).write(vals)
                get_all_diagnosis_data_of_so = self.env['diagnosis.repair'].sudo().search(
                    [('order_id', '=', rec.order_id.id)])
                highest_rep_status = -1
                get_highest_diagnosis_data = self.env['diagnosis.repair']
                for d_data in get_all_diagnosis_data_of_so:
                    if d_data.repair_status_seq > highest_rep_status:
                        get_highest_diagnosis_data = d_data
                        highest_rep_status = d_data.repair_status_seq
                new_repair_status_id = get_highest_diagnosis_data.repair_status_id.id
                if rec.order_id.repair_status1.id != new_repair_status_id:
                    rec.order_id.write({'repair_status1': new_repair_status_id})


                ## Newly Added For, After QA Return then for Diagnosis & Repair
                # if get_highest_diagnosis_data.repair_status_id.repair_status == 'QA Return' and len(get_all_diagnosis_data_of_so) > 1:
                #     rec.order_id.repair_status1 = get_all_diagnosis_data_of_so[0].repair_status_id.id
                # else:
                #     rec.order_id.repair_status1 = get_highest_diagnosis_data.repair_status_id.id



                # get_data = self.env['repair.status'].sudo().search([('transection_type', 'in',
                #                                                      self.env[
                #                                                          'transection.type'].sudo().search(
                #                                                          ['|', '|', '|', '|','|'
                #                                                           ('name', 'ilike', 'assigned%'),
                #                                                           ('name', 'ilike','Under Diagnosis%'),
                #                                                               ('name', 'ilike','Under repair%'),
                #                                                           ('name', 'ilike','ready for replacement%'),
                #                                                               ('name', 'ilike','Part In Transit%')
                #                                                           ('name', 'ilike','ready for qc%')]).ids)]).ids
                get_data = self.env['repair.status'].sudo().search([('transection_type', 'not in',
                                                                     self.env['transection.type'].sudo().search(
                                                                         [('name', 'ilike', 'assigned%')]).ids)]).ids
                if 'repair_status_id' in vals and rec.repair_status_id.id in get_data:
                    for data in get_all_diagnosis_data_of_so:
                        if data.repair_status_id.id != get_highest_diagnosis_data.repair_status_id.id:
                            data.with_context(skip_qa_create=True).write({
                                'repair_status_id': get_highest_diagnosis_data.repair_status_id.id,
                            })
                return res

    def action_in_consultation(self):
        """Placeholder method for in-consultation action."""
        return

    def action_item_consumption(self):
        """Open item consumption view for the current service order.Shows existing consumption records or allows creating new ones."""
        orderid = self.env['item.consumption'].search([('order_id', '=', self.order_id.id)])
        result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_item_consumption')
        result['context'] = {'default_order_id': self.order_id.id}
        if not orderid or len(orderid) > 1:
            result['domain'] = [('id', 'in', orderid.ids)]
        elif len(orderid) == 1:
            res = self.env.ref('usl_service_erp.view_item_consumption_form', False)
            form_view = [(res and res.id or False, 'form')]
            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                           view != 'form']
            result['res_id'] = orderid.id
        return result

    # Timer Count fields and methods
    date_start = fields.Datetime(string='Start Date')
    date_end = fields.Datetime(string='End Date')
    repair_date_start = fields.Datetime(string='Repair Start Date')
    repair_date_end = fields.Datetime(string='Repair End Date')
    task_timer = fields.Boolean(string='Timer', default=False)
    is_user_working = fields.Boolean('Is Current User Working', compute='_compute_is_user_working', help="Technical field indicating whether the current user is working. ")
    is_repair_user_working = fields.Boolean('Is Current User Working', compute='_compute_is_repair_user_working', help="Technical field indicating whether the current user is working. ")
    duration = fields.Float('Diagnosis Duration', compute='_compute_duration', store=True)
    repair_duration = fields.Float('Repair Duration', compute='_compute_repair_duration', store=True)


    @api.depends('date_start', 'date_end')
    def _compute_duration(self):
        """Compute diagnosis duration in minutes based on start and end datetime."""
        for rec in self:
            if rec.date_start and rec.date_end:
                diff = rec.date_end - rec.date_start
                rec.duration = diff.total_seconds() / 60  # Convert to minutes
            else:
                rec.duration = 0.0

    @api.depends('repair_date_start', 'repair_date_end')
    def _compute_repair_duration(self):
        """Compute repair duration in minutes based on repair start and end datetime."""
        for rec in self:
            if rec.repair_date_start and rec.repair_date_end:
                diff = rec.repair_date_end - rec.repair_date_start
                rec.repair_duration = diff.total_seconds() / 60  # Convert to minutes
            else:
                rec.repair_duration = 0.0

    @api.depends('date_end')
    def _compute_is_user_working(self):
        """Compute whether current user is working on diagnosis based on date_end being empty."""
        for order in self:
            if order.filtered(lambda x: (x.userid.id == self.env.user.id) and (not x.date_end)):
                order.is_user_working = True
            else:
                order.is_user_working = False

    @api.depends('repair_date_end')
    def _compute_is_repair_user_working(self):
        """Compute whether current user is working on repair based on repair_date_end being empty"""
        for order in self:
            if order.filtered(lambda x: (x.userid.id == self.env.user.id) and (not x.repair_date_end)):
                order.is_repair_user_working = True
            else:
                order.is_repair_user_working = False

    # @api.model
    # @api.constrains('task_timer')
    # def toggle_start(self):
    #     if self.task_timer is True:
    #         self.write({'is_user_working': True})
    #         time_line = self.env['diagnosis.repair']
    #         for rec in self:
    #             time_line.create({
    #                 'userid': self.env.user.id,
    #                 'order_id': self.order_id.id,
    #                 'date_start': datetime.now(),
    #             })
    #     else:
    #         self.write({'is_user_working': False})
    #         time_line_obj = self.env['diagnosis.repair']
    #         domain = [('order_id', '=', self.order_id.id), ('date_end', '=', False)]
    #         for time_line in time_line_obj.search(domain):
    #             # time_line.write({'date_end': fields.Datetime.now()})
    #             if time_line.date_start and time_line.date_end:
    #                 diff = fields.Datetime.from_string(time_line.date_end) - fields.Datetime.from_string(time_line.date_start).replace(microsecond=0)
    #                 time_line.timer_duration = round(diff.total_seconds() / 60.0, 2)
    #             else:
    #                 time_line.timer_duration = 0.0

    # def _compute_duration(self):
    #     self
    #
    # def _compute_is_user_working(self):
    #     """ Checks whether the current user is working """
    #     for order in self:
    #         if order.filtered(lambda x: (x.userid.id == self.env.user.id) and (not x.date_end)):
    #             order.is_user_working = True
    #         else:
    #             order.is_user_working = False
    #
    # @api.model
    # @api.constrains('task_timer')
    # def toggle_start(self):
    #     if self.task_timer is True:
    #         self.write({'is_user_working': True})
    #         time_line = self.env['diagnosis.repair']
    #         for rec in self:
    #             time_line.create({
    #                 'userid': self.env.user.id,
    #                 'order_id': self.order_id.id,
    #                 'date_start': datetime.now(),
    #             })
    #     else:
    #         self.write({'is_user_working': False})
    #         time_line_obj = self.env['diagnosis.repair']
    #         domain = [('order_id', '=', self.order_id.id), ('date_end', '=', False)]
    #         for time_line in time_line_obj.search(domain):
    #             time_line.write({'date_end': fields.Datetime.now()})
    #             if time_line.date_end:
    #                 diff = fields.Datetime.from_string(time_line.date_end) - fields.Datetime.from_string(
    #                     time_line.date_start).replace(microsecond=0)
    #                 time_line.timer_duration = round(diff.total_seconds() / 60.0, 2)
    #                 # time_line.unit_amount = round(diff.total_seconds() / (60.0 * 60.0), 2)
    #             else:
    #                 # time_line.unit_amount = 0.0
    #                 time_line.timer_duration = 0.0

    @api.model
    def default_get(self, fields_list):
        """Populate default values when creating new diagnosis repair records.Pre-fills addons and special notes from related service orders."""
        res = super().default_get(fields_list)
        order_ids = self.env.context.get('default_order_id')
        if order_ids:
            # if single id is passed as int, convert to list for safety
            if isinstance(order_ids, int):
                service_order_ids = [order_ids]
            service_orders = self.env['field.service'].browse(order_ids)
            res.update(self._prepare_lines_from_services(service_orders))
        return res

    @api.onchange('order_id')
    def onchange_service_order(self):
        """Update addons and special notes when service order is changed.Populates these fields from the selected service order."""
        if self.order_id:
            values = self._prepare_lines_from_services(self.order_id)
            self.addons_ids = values.get('addons_ids', [(5, 0, 0)])
            self.special_notes_ids = values.get('special_notes_ids', [(5, 0, 0)])
        else:
            self.addons_ids = [(5, 0, 0)]
            self.special_notes_ids = [(5, 0, 0)]

    def _prepare_lines_from_services(self, service_orders):
        """Prepare addons and special notes lines from multiple service orders. Combines data from all provided service orders into single sets of lines."""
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



class DiagnosisRepairLines(models.Model):
    _name = "diagnosis.repair.lines"
    _description = "Assign Engineer Lines"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = "rep_seq"

    item = fields.Char(string="Item")
    defect_type = fields.Many2many('defect.type', 'diagnosis_repair_defect_rel','diagnosis_line_id', 'defect_type_id',string="Defect Type")

    # engineer = fields.Many2one(related='diagnosis_repair.engineer', readonly=True)

    engineer = fields.Many2one('res.users', string="Engineer")

    symptoms = fields.Many2one('symptoms.type', string="Symptoms", domain="[('id','in',symptoms_domain)]",
                               tracking=True)
    department_id = fields.Many2one(related='diagnosis_repair.department_id', string="Department", store=True)
    learner_id = fields.Char(string="Learner_id")
    engineer_observation = fields.Many2one('engineer.observation', string="Engineer Observation", tracking=True)
    attach_diagnosis_doc = fields.Image(string="Attach Diagnosis Doc")
    diagnosis_date = fields.Date(string="Diagnosis Date", default=fields.Datetime.now, store=True, readonly=True, tracking=True)
    part = fields.Many2one('product.product')
    price_unit = fields.Float(related='part.list_price', digits='Product Price')
    part_check = fields.Integer(string="Stock Availability", compute='_compute_available_part')
    defective_sno = fields.Char(string="Defective CT/Serial No")
    service_charge = fields.Float(string="Service Charge", default =0.0)
    total_amount = fields.Integer(string="Total Amount")
    customer_confirmation = fields.Selection(
        [('confirmed', 'Agree'), ('cancelled', 'Not Agree')],
        string="Customer Confirmation",
        tracking=True)
    confirmation_date = fields.Datetime('Confirmation Date', tracking=True)
    confirmation_by = fields.Many2one('res.users', string='Confirm By', tracking=True)
    faulty_tag = fields.Char(string="Faulty Tag")
    remarks = fields.Char(string="Remarks")
    task_status = fields.Selection(
        [('repaired', 'Repaired'), ('under-repair', 'Under-Repair'), ('under-diagnosis', 'Under-Diagnosis'),
         ('return-to-customer', 'Return-To-Customer')], string="Task Status",
        tracking=True)
    diagnosis_status = fields.Selection(
        [('pending', 'Pending'), ('progress', 'Diagnosis In-Progress'), ('diagnosis_complete', 'Diagnosis Complete'),
         ('repair_progress', 'Repair In-Progress'), ('complete', 'Repair Complete'),('forwarded', 'Forwarded'),('cancel', 'Cancelled'), ('not_possible', 'Repair Not Possible'), ('product_not_available', 'Product Not Available'),
         ('cancel_completed', 'Cancelled or Completed')], string="Diagnosis Status", default='pending')
    # ('day_halted', 'Day Halted'),
    task_status1 = fields.Many2one('repair.status', string="Task Status",
                                   default=lambda self: self.env['repair.status'].sudo().search(
                                       [('transection_type', '=',
                                         self.env['transection.type'].sudo().search([('name', 'ilike', 'assigned%')],
                                                                                    limit=1).id)]),
                                   domain=lambda self: self._get_assigned_domain())
    task_status_seq = fields.Integer(related="task_status1.sequence")
    name = fields.Many2many(related='task_status1.name')
    display_name = fields.Char()
    is_approval = fields.Boolean(related='task_status1.is_approval')
    # domain = "[('symptoms_type','=',symptoms)]"
    possible_solution = fields.Many2many("possible.solution.lines", 'possible_solution_rel','solution_line_id', 'possibletype_id', string="Possible Solution",
                                        domain="[('symptoms_type', '=', symptoms)]") # , ('symptoms_type.defect_type', '=', defect_type)
    # qa_status = fields.Many2one('repair.status', string="QA Status", readonly=True)
    qa_status = fields.Selection(
        [('pending', 'Pending'), ('progress', 'In Progress'), ('complete', 'Completed'), ('cancel', 'Cancelled'),
         ('qa_return', 'QA Return')],
        string="QA Status", compute='_get_qa_status', store=True)
    qa_comments = fields.Char(string="QA Comments", compute='_get_qa_comments') #readonly=True

    current_date = fields.Date(string='Today', default=datetime.today())

    diagnosis_repair = fields.Many2one('diagnosis.repair', string="Diagnosis & Repair", tracking=True)

    rep_seq = fields.Char(string='Token', default=lambda self: _('New'))
    symptoms_domain = fields.Many2many('symptoms.type',
                                       compute="_sym_cal",
                                       readonly=True,
                                       store=False,
                                       )

    is_consumed = fields.Boolean(string="Is Consumed", default=False, readonly=True)
    possible_delivery_date = fields.Date(string='Possible Diagnosis Date')
    # show_reset_stock = fields.Boolean(string='Show Reset Stock', compute='_compute_show_reset_stock')
    show_reset_stock = fields.Boolean(string='Show Reset Stock')
    add_part_lines = fields.One2many('add.part', 'diagnosis_line_id', string="Add Part Lines")
    solution_type = fields.Many2one('solution.type', string='Solution type')
    diagnosis_reason = fields.Text(string='Reasons')
    is_tat_failed = fields.Boolean(string='TAT')
    diagnosis_start = fields.Datetime(string="Diagnosis Start")
    diagnosis_end = fields.Datetime(string="Diagnosis Complete")
    repair_start = fields.Datetime(string="Repair Start")
    repair_end = fields.Datetime(string="Repair Complete")
    is_part_required = fields.Boolean(string="Is Part Required")
    onsite_job_id = fields.Many2one('onsite.engr.board')
    is_complete_job = fields.Boolean(compute='_compute_is_complete_job')
    diagnosis_status_placeholder = fields.Selection(
        [('pending', 'Pending'), ('progress', 'Diagnosis In-Progress'), ('diagnosis_complete', 'Diagnosis Complete'),
         ('forwarded', 'Forwarded'),
         ('repair_progress', 'Repair In-Progress'), ('complete', 'Repair Complete'),
         ('cancel', 'Cancelled'),
         ('not_possible', 'Repair Not Possible'),
         ('product_not_available', 'Product Not Available'),('cancel_completed', 'Cancelled or Completed')])

    is_replacement_service = fields.Boolean(string="Is Replacement Service")
    replacement_service_show_hide = fields.Boolean(string="Replacement Service", compute='_compute_is_replacement_service')
    failed_reason = fields.Many2one('reason.type',string="Failed Reasons", domain="[('active', '=', True)]")
    required_part = fields.Boolean(string="Required Part",default=False,compute='_compute_is_part_required')

    @api.depends('diagnosis_repair.stock_request_item_ids','diagnosis_repair.consume_item_ids','is_part_required','diagnosis_status','diagnosis_repair.pending_stock_request_item_ids')  # Add your existing dependencies
    def _compute_is_part_required(self):
        """Compute whether parts are required, but preserve value if stock requests or consumptions exist."""
        for line in self:
            if line.diagnosis_status in ('pending', 'progress','diagnosis_complete','repair_progress'):
                line.required_part = False
                continue
            # Check for existing stock requests with active picking states
            has_active_stock_requests = bool(line.diagnosis_repair.pending_stock_request_item_ids.filtered(lambda x: x.dr_picking_state in ('assigned', 'confirmed', 'done')))

            # Check for existing consumptions with active consumed status
            has_active_consumptions = bool(line.diagnosis_repair.consume_item_ids.filtered(lambda x: x.consumed_status in ('consumed', 'in_approval', 'reconsumed')))

            # If there are active stock requests or consumptions, don't change the value
            if has_active_stock_requests or has_active_consumptions:
                line.required_part = True
            else:
                line.required_part = False

    @api.depends('diagnosis_repair.warranty','diagnosis_status','is_replacement_service')
    def _compute_is_replacement_service(self):
        """Compute replacement service flag based on warranty status"""
        for rec in self:
            # Only show/allow True when warranty is True
            if rec.diagnosis_repair.warranty.is_warranty == True:
                # Keep existing value if it exists
                rec.replacement_service_show_hide = False
                if rec.is_replacement_service == True:
                    if rec.diagnosis_repair.repair_status_id.id == 33:
                        rec.diagnosis_repair.hide_skip_qc_button = True
                    else:
                        rec.diagnosis_repair.hide_skip_qc_button = False
                else:
                    rec.diagnosis_repair.hide_skip_qc_button = False
            else:
                rec.replacement_service_show_hide = True
                rec.diagnosis_repair.hide_skip_qc_button = False

    """Raises ValidationError if user tries to enter data while diagnosis status is 'pending'."""
    @api.onchange('defect_type', 'solution_type', 'possible_solution', 'engineer_observation','learner_id', 'faulty_tag', 'remarks', 'is_part_required','diagnosis_date','attach_diagnosis_doc')
    def _check_diagnosis_started(self):
        """Prevent field entries before starting diagnosis"""
        for record in self:
            if record.diagnosis_status == 'pending':
                raise ValidationError(_("Please click 'Start Diagnosis' first before entering any data!"))

    """Computes whether the onsite job is complete.Sets is_complete_job to True if the related onsite job has state 'delivered',otherwise sets it to False."""
    def _compute_is_complete_job(self):
        for rec in self:
            rec.is_complete_job = True
            if rec.onsite_job_id and rec.onsite_job_id.state == 'delivered':
                rec.is_complete_job = True
            else:
                rec.is_complete_job = False

    """ Automatically fetches and sets learner_id from engineer configuration 
         when department matches and warranty is True.Also validates that repair cannot be completed if any non-warranty parts are in draft state."""
    @api.onchange('engineer','item','task_status','diagnosis_status','defect_type')
    def _compute_learner_id(self):
        """Fetch learner_id from engineer.learner.config only if the department matches."""
        for line in self:
            if line.diagnosis_repair.warranty.is_warranty == True:
                engineer_config = self.env['engineer.learner.config'].sudo().search([('engineer_id', '=', line.engineer.id),('department_id', '=', line.department_id.id), ('status', '=', True)
                ], limit=1)
                line.learner_id = engineer_config.learner_id if engineer_config else False
            if line.diagnosis_status == 'complete':
                if any(res.st_state =='draft' and res.stock_type =='warranty' and line.diagnosis_repair.warranty.name == 'Non-Warranty' for res in line.diagnosis_repair.add_part_line):
                    raise ValidationError("You Can Not Complete Repair While Any product is in Stock Type Draft State")

    # @api.onchange('diagnosis_status')
    # def _onchange_diagnosis_status(self):
    #     diagnosis_repair_line_rec = self.env['diagnosis.repair.lines'].search([('diagnosis_repair', '=', self.diagnosis_repair.ids[0])])
    #     repair_status = self.env['repair.status'].search([('unique_code', '=', 'replaced')], limit=1)
    #     for rec in diagnosis_repair_line_rec:
    #         if rec.diagnosis_status == 'not_possible' and rec.diagnosis_repair:
    #             rec.diagnosis_repair.write({
    #                 'repair_status_id': repair_status.id,
    #             })

    # @api.onchange('is_part_required')
    # def _onchange_is_part_required(self):
    #     for rec in self:
    #         if rec.is_part_required:
    #             rec.diagnosis_repair.write({'is_agree_customer': True})

    # @api.depends('diagnosis_repair.company_id')
    # def _compute_show_reset_stock(self):
    #     for record in self:
    #         if record.picking_id.stock_request_item_ids.filtered(lambda r: r.product_id == record.product_id):
    #             record.show_reset_stock = True
    #         else:
    #             record.show_reset_stock = False

    """   Initiates the diagnosis process for a repair line.
           - Validates that user is the assigned engineer, Updates diagnosis status to 'progress', Sets diagnosis start timestamp, Updates parent diagnosis repair start date"""
    def start_diagnosis(self):
        for rec in self:
            repair_status = self.env['repair.status'].search([('repair_status', '=ilike', 'Assigned%'), ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Assigned%')]).id)])
            log_data = self.env['service.transaction.log'].sudo().search(
                [('diagnosis_id', '=', rec.diagnosis_repair.id),('service_type','=',rec.diagnosis_repair.order_id.service_type.id)])
            for log in log_data:
                user_name = self.env.user.partner_id.name
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                # log.diagnosis_by = self.env.user.id

                if log.diagnosis_by_name:
                    log.diagnosis_by_name += f", {user_name}"
                else:
                    log.diagnosis_by_name = user_name

                if log.diagnosis_date_time:
                    log.diagnosis_date_time += f" | {current_time}"
                else:
                    log.diagnosis_date_time = current_time
            if repair_status == rec.diagnosis_repair.repair_status_id:
                raise ValidationError("You can not start Diagnosis.Please,change repair status in Under Diagnosis first.")
            if self.env.user.id != rec.engineer.id:
                raise UserError(_("Access denied. You are not the responsible engineer for this symptom."))
            rec.diagnosis_status = 'progress'
            rec.diagnosis_start = datetime.now()
            rec.diagnosis_repair.date_start = datetime.now()



    """  Completes the diagnosis process with validations:
         - Checks if parts are required and added properly, Validates non-warranty parts are not in draft state
         - Ensures required fields (solution_type, possible_solution, engineer_observation) are filled, Validates user is the assigned engineer,Updates diagnosis status and end timestamp"""
    def complete_diagnosis(self):
        for rec in self:
            repair_lines = rec.diagnosis_repair.diagnosis_repair_lines_ids
            for line in repair_lines:
                if line.is_part_required:
                    if not self.env['add.part'].search([('symptom_id','=',line.symptoms.id),('diagnosis_id','=',rec.diagnosis_repair.id)],limit=1):
                        raise ValidationError("You Can Not Complete Diagnosis Without add part while Part Required")

                    # Check for non-warranty parts in draft state
            if rec.diagnosis_repair.warranty and rec.diagnosis_repair.warranty.is_warranty == False:
                if rec.diagnosis_repair.add_part_line:
                    # Check if any part is in 'draft' state with stock_type 'warranty'
                    draft_parts = rec.diagnosis_repair.add_part_line.filtered(lambda x: x.st_state in ['draft'] and x.stock_type == 'warranty')
                    if draft_parts:
                        raise ValidationError(
                            "You cannot complete diagnosis while there are parts in 'Draft' state with 'Warranty' stock type for non-warranty repair. "
                            "Please ensure all parts are either approved or cancelled before completing diagnosis.")


            if not rec.solution_type or not rec.possible_solution or not rec.engineer_observation:
                raise ValidationError("Please Insert Solution Type, Possible Solution and Engineer Observation before proceeding!")
            if self.env.user.id != rec.engineer.id:
                raise UserError(_("Access denied. You are not the responsible engineer for this symptom."))
            rec.check_proper_consumption_done_or_not()
            rec._compute_learner_id()
            rec.diagnosis_status = 'diagnosis_complete'
            rec.diagnosis_repair.date_end = datetime.now()




    """Ensures all diagnosis lines are complete before starting repair, Validates user is the assigned engineer,Updates repair status and start timestamp
       Logs repair activity in service transaction log, Checks part consumption status"""
    def start_repair(self):
        for rec in self:
            diagnosis_lines = rec.diagnosis_repair.diagnosis_repair_lines_ids
            if not diagnosis_lines or not all(line.diagnosis_status in ('diagnosis_complete','repair_progress','complete','forwarded','cancel','cancel_completed') for line in diagnosis_lines):
                raise ValidationError(_("You cannot start repair until all diagnosis lines are marked as 'Diagnosis Complete'."))
            if self.env.user.id != rec.engineer.id:
                raise UserError(_("Access denied. You are not the responsible engineer for this symptom."))
            log_data = self.env['service.transaction.log'].sudo().search(
                [('diagnosis_id', '=', rec.diagnosis_repair.id),('service_type','=',rec.diagnosis_repair.order_id.service_type.id)])
            for log in log_data:
                user_name = self.env.user.partner_id.name
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                # log.diagnosis_by = self.env.user.id

                if log.repair_by_name:
                    log.repair_by_name += f", {user_name}"
                else:
                    log.repair_by_name = user_name

                if log.repair_date_time:
                    log.repair_date_time += f" | {current_time}"
                else:
                    log.repair_date_time = current_time
            # log_data.repair_by = self.env.user.id
            # log_data.repair_by_name = self.env.user.partner_id.name
            if rec.diagnosis_repair.is_agree_customer and rec.diagnosis_repair.is_agree_customer == True:
                        raise ValidationError("You cannot Start Repair.Please ensure Customer Confirmation.")
            repair_status = self.env['repair.status'].search([
                ('repair_status', '=ilike', 'Under Repair%'),
                ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Under Repair%')]).id)
            ])
            rec.diagnosis_repair.repair_status_id = repair_status.id
            rec.check_proper_consumption_done_or_not()
            rec._compute_learner_id()
            rec.diagnosis_status = 'repair_progress'
            rec.diagnosis_repair.repair_date_start = datetime.now()



    """Validates user is the assigned engineer, Updates diagnosis status to 'complete'.
       Checks part consumption status, Updates repair end timestamp"""
    def complete_repair(self):
        for rec in self:
            if self.env.user.id != rec.engineer.id:
                raise UserError(_("Access denied. You are not the responsible engineer for this symptom."))
            rec.diagnosis_status = 'complete'
            rec.check_proper_consumption_done_or_not()
            rec._compute_learner_id()
            rec.diagnosis_repair.repair_date_end = datetime.now()
            # rec.diagnosis_repair.hide_skip_qc_button = False



    # """Current date against diagnosis date,TAT configuration days for the product category, Sets is_tat_failed flag based on the comparison"""
    # @api.depends('diagnosis_status')
    # def _compute_tat_failed_reason(self):
    #     for rec in self:
    #         repair_status = self.env['repair.status'].search([
    #             ('repair_status', '=ilike', 'Under Repair%'),
    #             ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Under Repair%')]).id)
    #         ])
    #         if rec.diagnosis_status in (''):
    #             pass
    #         category_ids = rec.diagnosis_repair.item.categ_id.ids
    #         tat_conf_id = self.env['tat.configuration'].search(
    #             [('conf_type', '=', 'diagnosis_repair'), ('product_category_id', 'in', category_ids)])
    #         tat_failed_days = abs(fields.Datetime.now().date() - rec.diagnosis_date)
    #         if tat_failed_days.days > tat_conf_id.days:
    #             rec.is_tat_failed = True
    #         else:
    #             rec.is_tat_failed = False


    """Fetches the latest QA status from quality assurance details by searching for the most recent QA record linked to this diagnosis line"""
    @api.depends('diagnosis_repair')
    def _get_qa_status(self):
        for rec in self:
            rec.qa_status = False
            qa = self.env['quality.assurance.details.lines'].search([('diagnosis_repair_lines_id', '=', rec.id)],limit=1, order="id desc")
            rec.qa_status = qa.qa_status

    """Fetches the latest QA comments from quality assurance details by searching for the most recent QA record linked to this diagnosis line"""
    @api.depends('diagnosis_repair')
    def _get_qa_comments(self):
        for rec in self:
            rec.qa_comments = False
            # qa = self.env['quality.assurance.details.lines'].search([('diagnosis_repair_lines_id', '=', rec.id)])
            qa = self.env['quality.assurance.details.lines'].search([('diagnosis_repair_lines_id', '=', rec.id)],limit=1, order="id desc")
            rec.qa_comments = qa.qa_comments


    """ Automatically assigns engineers for completed work:
        - Finds available engineer slots in diagnosis and QA, Assigns the current engineer to available slots based on department and category matching
        - Updates repair status when assignment is successful"""
    def assign_engineer_on_complete_work(self):
        for rec in self:
            diagnosis_repair_line_rec = self.env['diagnosis.repair.lines'].sudo().search([('id', 'in', self.ids)])
            # For assign Engineer
            blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
            diagnosis_blank_eng_record = blank__eng_record.filtered(
                lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments == self.diagnosis_repair.order_id.departments
                              and x.engineer_id.order_id.product_category.id == self.diagnosis_repair.order_id.product_category.id)  # Final All Without Eng Lines in Diagnosis

            blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
            qa_blank_eng_record = blank__eng_record_qa.filtered(
                lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments == self.diagnosis_repair.order_id.departments
                              and x.engineer_id.order_id.product_category.id == self.diagnosis_repair.order_id.product_category.id)  # Final All Without Eng Lines in QA

            # operating_unit_ids = rec.engineer.operating_unit_ids
            allocate_success = False

            # For QA Eng Check And Assign Engineer
            if qa_blank_eng_record:
                # group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
                # product_category = self.env['product.category'].search(
                #     [('name', '=ilike', self.diagnosis_repair.order_id.product_category)]).id
                # engineer_ids = self.env['engineer.work.load'].search([
                #     ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
                #     ('is_active', '=', True), ('product_category_id', '=', product_category)
                # ])
                # can_allocate_qa = rec.engineer.id in engineer_ids.user_ids.ids
                # if self.engineer.has_group('usl_service_erp.group_service_manager'):
                repair_status = self.env['repair.status'].search([
                    ('repair_status', '=ilike', 'QA Assigned%'),
                    ('transection_type', '=',
                     self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                ])
                if not allocate_success and self.engineer.has_group('usl_service_erp.group_QA_engineer'):
                    qa_blank_eng_record[0].engineer_name = diagnosis_repair_line_rec.engineer.id
                    qa_blank_eng_record[0].came_eng_diagnosis = diagnosis_repair_line_rec.id
                    qa_blank_eng_record[0].order_id.write({'repair_status1' : repair_status.id})
                    allocate_success = True

            # Finding the Workload Assign to the Service Engineer and the specific department
            if diagnosis_blank_eng_record and not allocate_success:
                # group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
                # product_category = self.env['product.category'].search(
                #     [('name', '=ilike', self.diagnosis_repair.order_id.product_category)]).id
                # engineer_ids = self.env['engineer.work.load'].search([
                #     ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
                #     ('is_active', '=', True), ('product_category_id', '=', product_category)
                # ])
                # can_allocate = self.engineer.id in engineer_ids.user_ids.ids
                if not allocate_success:
                    diagnosis_blank_eng_record[0].write({
                        'engineer_name': diagnosis_repair_line_rec.engineer.id,
                        'came_eng_diagnosis': diagnosis_repair_line_rec.id,
                    })
                    allocate_success = True
            # END

            # if can_allocate_qa:
            #     if qa_blank_eng_record:
            #         qa_blank_eng_record[0].engineer_name = rec.engineer.id
            # elif can_allocate:
            #     if diagnosis_blank_eng_record:
            #         diagnosis_blank_eng_record[0].engineer_name = rec.engineer.id



    def clear_engineer_for_incomplete(self):
        """ Clears engineer assignment when work is marked incomplete:
        - Removes engineer from assigned lines in both diagnosis and QA, Used when diagnosis status is reverted from complete to previous state"""
        for rec in self:
            diagnosis_repair_line_rec = self.env['diagnosis.repair.lines'].sudo().search([('id', 'in', self.ids)])
            if rec.diagnosis_status != 'complete':
                eng_record = self.env['assign.engineer.lines'].search(
                    [('engineer_name', '=', rec.engineer.id),
                     ('came_eng_diagnosis', '=', diagnosis_repair_line_rec.id)], limit=1)
                eng_record_qa = self.env['assign.qa.engineer.line'].search(
                    [('engineer_name', '=', rec.engineer.id),
                     ('came_eng_diagnosis', '=', diagnosis_repair_line_rec.id)])
                change_done = False
                if eng_record:
                    eng_record.write({'came_eng_diagnosis': False,
                                      'engineer_name': False,
                                      })
                    change_done = True
                else:
                    if eng_record_qa:
                        eng_record_qa.write({'came_eng_diagnosis': False,
                                             'engineer_name': False,
                                             })
                        change_done = True



    def defected_serial_stock_in(self):
        """Creates stock picking for defective serial numbers:
        - Processes defective parts with serial tracking,Creates lots for defective serial numbers
        - Generates incoming stock transfer to returnable warehouse,Handles both serial and non-serial tracked products"""
        for rec in self:
            if rec.diagnosis_repair.add_part_line:
                filtered_part_line = rec.diagnosis_repair.add_part_line.filtered(lambda x:x.symptom_id.id == rec.symptoms.id)
                if filtered_part_line:
                    move_lines = []
                    dest_warehouse =self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_engineering_warehouse==True and x.branch_id.id == rec.diagnosis_repair.branch_location_id.id and x.is_returnable_warehouse == True)
                    lot_record = {}
                    # dest_warehouse = rec.diagnosis_repair.warehouse_id
                    for result in filtered_part_line:
                        if result.part_id.tracking != 'none':
                            lot_id = self.env['stock.lot'].create({'name': result.defective_sno,
                                                                              'product_id': result.part_id.id,
                                                                              'company_id': self.env.company.id,
                                                                              'ref': 'defective serial no'})
                            if result.part_id.id not in lot_record:
                                lot_record[result.part_id.id] = []

                            lot_record[result.part_id.id].append(lot_id)

                        move_lines.append((0, 0, {
                            'origin': rec.name,
                            'name': result.part_id.product_tmpl_id.name,
                            'product_id': result.part_id.id,
                            'product_uom_qty': result.total_consume_qty,
                            'product_uom': result.part_id.uom_id.id,
                            'location_id': 5,
                            'location_dest_id': dest_warehouse.lot_stock_id.id,
                        }))

                    picking_type_id = self.env['stock.picking.type'].search([('warehouse_id','=',dest_warehouse.id),('code','ilike','incoming'),('sequence_code','ilike','IN'),('name','ilike','Receipts')])
                    # 'part_line_id': rec.part_line_id.id,

                    vals = {
                        'origin': rec.name,
                        'partner_id': rec.engineer.partner_id.id,
                        'picking_type_id': picking_type_id.id,
                        'location_id': 5,
                        'stock_type_id': dest_warehouse.stock_type.id,
                        'branch_id': rec.diagnosis_repair.branch_location_id.id,
                        'location_dest_id': dest_warehouse.lot_stock_id.id,
                        'operating_unit_id': rec.diagnosis_repair.department_id.id,
                        'operating_unit_dest_id': rec.diagnosis_repair.department_id.id,
                        'diagnosis_id': rec.diagnosis_repair.id,
                        'diagnosis_line_id': rec.id,
                        'is_defective_serial_pick': True,
                        'move_ids': move_lines,
                    }
                    new_picking_id = self.env['stock.picking'].create(vals)
                    if new_picking_id:
                        new_picking_id.action_confirm()
                        line_wise_move = {}

                        # Group move lines by product
                        product_wise_move_lines = {}

                        for move_line in new_picking_id.move_line_ids_without_package:
                            if move_line.product_id.tracking == 'serial':
                                product_id = move_line.product_id.id
                                product_wise_move_lines.setdefault(product_id, []).append(move_line)

                        # Assign lots line-by-line for each product
                        for product_id, lines in product_wise_move_lines.items():
                            lots = lot_record.get(product_id, [])
                            for i, move_line in enumerate(lines):
                                if i < len(lots):
                                    move_line.lot_id = lots[i]
                        new_picking_id.button_validate()


                    # for move_line in new_picking_id.move_line_ids_without_package:
                    #     # For Serial Product Stock Move line create
                    #     if move_line.product_id.tracking == 'serial':
                    #         # multiple stock move line create for more than one quantity
                    #         for i in range(len(lot_record[move_line.product_id.id])):
                    #             new_picking_id.move_line_ids_without_package.filtered(lambda x:x.product_id == )
                    #             # stock_move_line_vals = self.env['stock.move.line'].create({
                    #             #     'company_id': self.env.company.id,
                    #             #     'location_id': 5,
                    #             #     'location_dest_id': dest_warehouse.lot_stock_id.id,
                    #             #     'product_id': move_line.product_id.id,
                    #             #     'product_uom_qty': 1,
                    #             #     'lot_id': lot_record[move_line.product_id.id][i].id,
                    #             #     'lot_name': lot_record[move_line.product_id.id][i].name,
                    #             #     'picking_id': new_picking_id.id,
                    #             #     'product_uom_id': move_line.product_id.product_tmpl_id.uom_id.id,
                    #             #
                    #             # })
                    #             # line_wise_move[stock_move_line_vals.id] = move_line.id
                    #             # stock_move_line_vals.write({'move_id': move_line.id})
                    #     # For Non-Serial Product Stock Move line create
                    #     # else:
                    #         # stock_move_line_vals = self.env['stock.move.line'].create({
                    #         #     'company_id': self.env.company.id,
                    #         #     'location_id': 5,
                    #         #     'location_dest_id': dest_warehouse.lot_stock_id.id,
                    #         #     'product_id': move_line.product_id.id,
                    #         #     'product_uom_qty': move_line.product_uom_qty,
                    #         #     'picking_id': new_picking_id.id,
                    #         #     'product_uom_id': move_line.product_id.product_tmpl_id.uom_id.id,
                    #         # })
                    #         # stock_move_line_vals.write({'move_id': move_line.id})
                    #         # line_wise_move[stock_move_line_vals.id] = move_line.id
                    #
                    # print(line_wise_move)
                    # new_picking_id.action_set_quantities_to_reservation()
                    # new_picking_id.button_validate()
                    # for move_line_id, value in line_wise_move.items():
                    #     move_line = self.env['stock.move.line'].browse(move_line_id)
                    #     move_line.write({
                    #         'move_id': value,
                    #     })
                    #
                    # print(line_wise_move)



    @api.onchange('diagnosis_status')
    def check_proper_consumption_done_or_not(self):
        """Validates part consumption and manages workflow transitions:
        - Prevents status regression in workflow, Validates part consumption quantities match requirements,Updates timestamps for different status changes
        - Manages engineer assignment based on completion status, Updates parent repair status when all symptoms are completed, Creates stock movements for defective parts"""
        # if self.diagnosis_status == 'day_halted' and 'forwarded':
        #     raise ValidationError("You are not allowed to conduct this action!")
        if self.onsite_job_id and self.is_complete_job:
            raise UserError(_("You cannot change the status of an entry which has been already Finished by the Engineer"))
        repair_status = self.env['repair.status'].search([('repair_status', '=ilike', 'Ready For QC%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Ready For QC%')]).id)
        ])
        diagnosis_repair_line_rec = self.env['diagnosis.repair.lines'].sudo().search([('id', 'in', self.ids)])

        for rec in self:
            if rec.diagnosis_repair.hide_forward_button == True :
                if rec.diagnosis_status == 'diagnosis_complete':
                    rec.diagnosis_end = datetime.now()
                if rec.diagnosis_status == 'repair_progress':
                    rec.repair_start = datetime.now()
                if rec.diagnosis_status == 'complete':
                    if rec.customer_confirmation != 'confirmed':
                        raise UserError(_("Can not Complete a diagnosis Without Customer Confirmation"))
                    get_existing_symptom_part_line = rec.diagnosis_repair.add_part_line.filtered(
                        lambda x: x.symptom_id.id == rec.symptoms.id)
                    total_planned_qty = sum(get_existing_symptom_part_line.mapped('total_consume_qty'))
                    part_line_consume_qty = sum(get_existing_symptom_part_line.mapped('consume_qty'))
                    if get_existing_symptom_part_line:
                        if get_existing_symptom_part_line and total_planned_qty > 0:
                            get_consumed_item_ids = rec.diagnosis_repair.consume_item_ids.filtered(lambda
                                                                                                       x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'consumed')
                            get_unconsumed_item_ids = rec.diagnosis_repair.unconsume_item_ids.filtered(lambda
                                                                                                           x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'unconsumed')
                            get_total_consume_qty = sum(get_consumed_item_ids.mapped('consume_quantity')) + sum(
                                get_unconsumed_item_ids.mapped('return_qty'))
                            if total_planned_qty != part_line_consume_qty:
                                raise UserError(
                                    _("Total consumed quantity (%s) does not fulfill the required part consumption quantity (%s) for symptom: %s"
                                      ) % (part_line_consume_qty, total_planned_qty, rec.symptoms.symptom))
                    # Defected Serial Product To Returnable Damage
                    # For when a engineer was complete any task then he will assign to work where engineer is not assign
                    rec.repair_end = datetime.now()
                    self.assign_engineer_on_complete_work()

                    # For Creating Stock Picking For defective serial Number
                    self.defected_serial_stock_in()

                if rec.diagnosis_status == 'cancel':
                    rec.repair_end = datetime.now()
                if rec.diagnosis_status == 'forwarded':
                    rec.repair_end = datetime.now()

                # For if user change the complete status to other status
                self.clear_engineer_for_incomplete()

                # For if user change the complete status to other status
                self.clear_engineer_for_incomplete()

                # Get all unique symptoms from diagnosis_repair_lines_ids
                all_diagnosis_lines = rec.diagnosis_repair.diagnosis_repair_lines_ids
                unique_symptoms = all_diagnosis_lines.mapped('symptoms')
                all_symptoms_completed = True

                # Check each unique symptom
                for symptom in unique_symptoms:
                    # Get all diagnosis lines for this specific symptom
                    symptom_lines = all_diagnosis_lines.filtered(lambda x: x.symptoms == symptom)

                    # Check if ALL lines for THIS symptom have completed status
                    symptom_completed = any(
                        line.diagnosis_status in ('complete', 'not_possible', 'product_not_available',
                                                  'cancel_completed') for line in symptom_lines)

                    # If ANY symptom has at least one line that's not completed, mark as incomplete
                    if not symptom_completed:
                        all_symptoms_completed = False
                        break  # No need to check further once we find one incomplete symptom

                # Only change repair_status_id if ALL unique symptoms have ALL their lines completed
                if all_symptoms_completed:
                    rec.diagnosis_repair.write({
                        'repair_status_id': repair_status.id,
                        'is_diagnosis_complete': True
                    })
                else:
                    # Optional: Reset if not all symptoms are completed
                    rec.diagnosis_repair.write({
                        'is_diagnosis_complete': False
                    })
            else:
                diagnosis_line = self.env['diagnosis.repair.lines'].sudo().search([('id', '=', rec.ids[0])])
                if STATUS_SEQUENCE[rec.diagnosis_status] < STATUS_SEQUENCE[diagnosis_line.diagnosis_status] and rec.qa_status != 'qa_return':
                    raise UserError(_("Sorry, transitioning to a previous state is not allowed. You can only move forward in the workflow"))
                if rec.diagnosis_status == 'diagnosis_complete':
                    rec.diagnosis_end = datetime.now()
                if rec.diagnosis_status == 'repair_progress':
                    rec.repair_start = datetime.now()
                if rec.diagnosis_status == 'complete':
                    if rec.customer_confirmation != 'confirmed':
                        raise UserError(_("Can not Complete a diagnosis Without Customer Confirmation"))
                    # get_existing_symptom_part_line = rec.diagnosis_repair.add_part_line.filtered(
                    #     lambda x: x.symptom_id.id == rec.symptoms.id)
                    # part_line_consume_qty = sum(get_existing_symptom_part_line.mapped('consume_qty'))
                    # if get_existing_symptom_part_line and part_line_consume_qty > 0:
                    #     get_consumed_item_ids = rec.diagnosis_repair.consume_item_ids.filtered(lambda
                    #                                                                                x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'consumed')
                    #     get_unconsumed_item_ids = rec.diagnosis_repair.unconsume_item_ids.filtered(lambda
                    #                                                                                    x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'unconsumed')
                    #     get_total_consume_qty = sum(get_consumed_item_ids.mapped('consume_quantity')) + sum(
                    #         get_unconsumed_item_ids.mapped('return_qty'))
                    #     if get_total_consume_qty < part_line_consume_qty:
                    #         raise ValidationError(
                    #             _("Total consumed quantity not fulfill with necessary part consumption quantity for symptom: " + rec.symptoms.symptom))
                    get_existing_symptom_part_line = rec.diagnosis_repair.add_part_line.filtered(lambda x: x.symptom_id.id == rec.symptoms.id)
                    total_planned_qty = sum(get_existing_symptom_part_line.mapped('total_consume_qty'))
                    part_line_consume_qty = sum(get_existing_symptom_part_line.mapped('consume_qty'))
                    if get_existing_symptom_part_line:
                        if get_existing_symptom_part_line and total_planned_qty > 0:
                            get_consumed_item_ids = rec.diagnosis_repair.consume_item_ids.filtered(lambda x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'consumed')
                            get_unconsumed_item_ids = rec.diagnosis_repair.unconsume_item_ids.filtered(lambda x: x.part_line_id.id in get_existing_symptom_part_line.ids and x.consumed_status == 'unconsumed')
                            get_total_consume_qty = sum(get_consumed_item_ids.mapped('consume_quantity')) + sum(get_unconsumed_item_ids.mapped('return_qty'))
                            if total_planned_qty != part_line_consume_qty:
                                raise UserError(_("Total consumed quantity (%s) does not fulfill the required part consumption quantity (%s) for symptom: %s"
                                ) % (part_line_consume_qty, total_planned_qty, rec.symptoms.symptom))
                    # Defected Serial Product To Returnable Damage
                    # For when a engineer was complete any task then he will assign to work where engineer is not assign
                    rec.repair_end = datetime.now()
                    self.assign_engineer_on_complete_work()

                    # For Creating Stock Picking For defective serial Number
                    self.defected_serial_stock_in()

                if rec.diagnosis_status == 'cancel':
                    rec.repair_end = datetime.now()
                if rec.diagnosis_status == 'forwarded':
                    rec.repair_end = datetime.now()

                # For if user change the complete status to other status
                self.clear_engineer_for_incomplete()

                # For if user change the complete status to other status
                self.clear_engineer_for_incomplete()

                # Get all unique symptoms from diagnosis_repair_lines_ids
                all_diagnosis_lines = rec.diagnosis_repair.diagnosis_repair_lines_ids
                unique_symptoms = all_diagnosis_lines.mapped('symptoms')
                all_symptoms_completed = True

                # Check each unique symptom
                for symptom in unique_symptoms:
                    # Get all diagnosis lines for this specific symptom
                    symptom_lines = all_diagnosis_lines.filtered(lambda x: x.symptoms == symptom)

                    # Check if ALL lines for THIS symptom have completed status
                    symptom_completed = any(line.diagnosis_status in ('complete', 'not_possible', 'product_not_available','cancel_completed') for line in symptom_lines)

                    # If ANY symptom has at least one line that's not completed, mark as incomplete
                    if not symptom_completed:
                        all_symptoms_completed = False
                        break  # No need to check further once we find one incomplete symptom

                # Only change repair_status_id if ALL unique symptoms have ALL their lines completed
                if all_symptoms_completed:
                    rec.diagnosis_repair.write({
                        'repair_status_id': repair_status.id,
                        'is_diagnosis_complete': True
                    })
                else:
                    # Optional: Reset if not all symptoms are completed
                    rec.diagnosis_repair.write({
                        'is_diagnosis_complete': False
                    })

                # # Get all unique symptoms
                # all_symptoms = rec.diagnosis_repair.diagnosis_repair_lines_ids.mapped('symptoms')
                # all_symptoms_completed = True
                #
                # for symptom in all_symptoms:
                #     # Get all diagnosis lines for this symptom
                #     symptom_lines = rec.diagnosis_repair.diagnosis_repair_lines_ids.filtered( lambda x: x.symptoms == symptom)
                #     symptom_completed = all(line.diagnosis_status in ('complete', 'not_possible', 'product_not_available') for line in symptom_lines)
                #
                #     if not symptom_completed:
                #         all_symptoms_completed = False
                #         break
                #
                #     if all_symptoms_completed:
                #         diagnosis_repair_line_rec.diagnosis_repair.write({
                #             'repair_status_id': repair_status.id,
                #             'is_diagnosis_complete': True
                #         })

                # For all record in diagnosis line if all line diagnosis status is complete then Diagnosis Repair status will go to Ready For QC
                # if all(res.diagnosis_status == 'complete' for res in rec.diagnosis_repair.diagnosis_repair_lines_ids):
                #     diagnosis_repair_line_rec.diagnosis_repair.write({
                #         'repair_status_id': repair_status.id,
                #         'is_diagnosis_complete': True
                #     })
                # elif all(res.diagnosis_status in ('not_possible','product_not_available') for res in rec.diagnosis_repair.diagnosis_repair_lines_ids):
                #     diagnosis_repair_line_rec.diagnosis_repair.write({
                #         'repair_status_id': repair_status.id,
                #         'is_diagnosis_complete': True,
                #     })



    def action_view_product_stock(self):
        """ Opens wizard to view product stock by location.Returns action window configuration for product stock"""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Product Stock by Location',
            'view_mode': 'form',
            'res_model': 'product.stock.report.wizard',
            'target': 'new',
            'context': {
                'default_product_id': self.product_id.id,
                'default_required_qty': self.product_uom_qty,
                'default_diagnosis_id': self.diagnosis_repair.id,
                'default_delivery_location': None,
            }
        }


    """Opens the Add Parts wizard for the current diagnosis line. Returns action window configuration for part addition"""
    def action_add_parts(self):
        for rec in self:
            view = self.env.ref('usl_service_erp.view_add_part_wizard_form')
            return {
                # 'context': self.env.context,
                'name': _('Adding Part Operations'),
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'diagnosis.repair.lines',
                'res_id': rec.id,
                'views': [(view.id, 'form')],
                'view_id': view.id,
                'type': 'ir.actions.act_window',
                'target': 'new',
                # 'context': dict(
                #     self.env.context,
                #     default_symptoms=rec.symptoms.id,
                #     default_engineer=rec.engineer.id,
                #     # default_diagnosis_repair=rec.diagnosis_repair.id
                #     default_id=rec.id
                # ),
            }


    """Validates that parts are added for non-warranty products before customer confirmation can be set"""
    @api.onchange('customer_confirmation')
    def set_part_before(self):
        for rec in self:
            if rec.diagnosis_repair.warranty.is_warranty == True:
                continue
            # else:
            #     if not rec.part:
            #         raise ValidationError(_("For Non-Warranty Product You Need to Add Part First"))


    """Updates possible delivery date in assigned engineer lines, when the possible delivery date is changed in diagnosis line"""
    @api.onchange('possible_delivery_date')
    def _possible_delivery_date(self):
        for rec in self:
            assign = self.env['assign.engineer.details'].search([('order_id', '=', rec.diagnosis_repair.order_id.id)])
            for i in assign.assign_engineer_lines_ids:
                if rec.diagnosis_repair.engineer.id == i.engineer_name.id:
                    i.possible_delivery_date = rec.possible_delivery_date


    """Returns domain for task_status1 field to filter repair statuses, that are relevant for engineer activities"""
    def _get_assigned_domain(self):
        status_ids = self.env['repair.status'].sudo().search(
            [('is_engineer_activity', '=', True)]).ids
        # get_assigned_domain = self.env['repair.status'].sudo().search(
        #     ['|', '|', '|', '|', '|', '|', '|', '|', '|', '|', '|',
        #      ('repair_status', '=', 'Under Diagnosis'),
        #      ('repair_status', '=', 'Under Repair'),
        #      ('repair_status', '=', 'Ready For Replacement'),
        #      ('repair_status', '=', 'Onsite Support Complete'),
        #      ('repair_status', '=', 'Ready For QC'),
        #      ('repair_status', '=', 'Return Service Invoice'),
        #      ('repair_status', '=', 'Sales Return(STBL)'),
        #      ('repair_status', '=', 'Waiting for Customer Consent'),
        #      ('repair_status', '=', 'Canceled/Delivered'),
        #      ('repair_status', '=', 'Transfer To Branch'),
        #      ('repair_status', '=', 'Remote / online support complete'),
        #      ('repair_status', '=', 'Product Return To Customer')])
        # domain = [('id', 'in', get_assigned_domain.ids)]
        domain = [('id', 'in', status_ids)]
        return domain


    """Computes stock availability for the selected part by checking free quantity in the part's warehouse location"""
    @api.depends('part')
    def _compute_available_part(self):
        for rec in self:
            location_id = rec.part.warehouse_id.lot_stock_id.id
            rec.part_check = rec.part.with_context({'location': location_id}).free_qty


    """Filters possible solutions based on selected symptom. Updates domain for possible_solution field"""
    @api.onchange('symptoms')
    def onchange_symptoms(self):
        for rec in self:
            return {'domain': {'possible_solution': [('symptoms_type', '=', rec.symptoms.id)]}}


    """Computes available symptoms for assignment by filtering out, already assigned symptoms from the order's available symptoms"""
    @api.depends('diagnosis_repair')
    def _sym_cal(self):
        for rec in self:
            assigned_symptom = []
            get_assigned_symptoms = rec.diagnosis_repair.diagnosis_repair_lines_ids.symptoms.ids
            res = self.env['symptoms.lines'].sudo().search(
                [('order_id', '=', rec.diagnosis_repair.order_id.id)]).symptoms.ids

            sym = self.env['symptoms.type'].sudo().search([('id', 'in', res), ('id', 'not in', get_assigned_symptoms)])

            rec.symptoms_domain = sym


    """Validates that diagnosis date is not in the future. Prevents users from entering future dates for diagnosis"""
    @api.onchange('diagnosis_date')
    def onchange_date(self):
        t_day = date.today()
        if self.diagnosis_date and self.diagnosis_date > t_day:
            raise UserError(_("You Cannot Enter Future Dates"))

    # @api.onchange('task_status1')
    # def so_repair_status(self):
    #     for rec in self:
    #         # rec.diagnosis_repair.order_id.repair_status1 = rec.task_status1
    #         if rec.task_status1.transection_type.name.__contains__("Assigned"):
    #             raise ValidationError(
    #                 "Sorry you can not go back in Assign state")
    #         else:
    #             if rec.diagnosis_repair.diagnosis_repair_lines_ids:
    #                 get_task_status = rec.diagnosis_repair.diagnosis_repair_lines_ids.sorted('task_status_seq', reverse=False)[:1]
    #                 rec.diagnosis_repair.order_id.repair_status1 = get_task_status.task_status1.id
    #                 # rec.diagnosis_repair.repair_status_id = rec.diagnosis_repair.order_id.repair_status1.id
    #                 rec.diagnosis_repair.update({
    #                     'repair_status_id': rec.diagnosis_repair.order_id.repair_status1.id
    #                 })
    """ CREATE METHOD
    This method extends the default create() to automatically store engineer
     remarks into the remark history model whenever a diagnosis line is created."""
    @api.model
    def create(self, vals):
        res = super(DiagnosisRepairLines, self).create(vals)

        for rec in res:
            # rec.diagnosis_repair.order_id.repair_status1 = res.task_status1
            if rec.remarks != False:
                if self.env['remarks.history'].search(
                        [('order_id', '=', rec.diagnosis_repair.order_id.id)]).id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': rec.diagnosis_repair.order_id.id})
                else:
                    remark1 = self.env['remarks.history'].search([('order_id', '=', rec.diagnosis_repair.order_id.id)])
                self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': rec.remarks,
                                                  'remarked_by': self.env.user.id,
                                                  'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                                  'remarked_place': 'Diagnosis and Repair Engineer'})
        return res

    """
    - Engineer assignment
    - Monitoring metrics
    - QC readiness state
    - Full remark history tracking
    """
    def write(self, vals):
        res = super(DiagnosisRepairLines, self).write(vals)
        engineer_assign_lines = self.env['assign.engineer.lines'].search(
            [('diagnosis_repair_id', '=', self.diagnosis_repair.id)])
        if 'diagnosis_status' in vals.keys() and vals['diagnosis_status'] == 'complete':
            for line in engineer_assign_lines:
                if line.symptom_id == self.symptoms:
                    line.delivery_date = fields.Datetime.today()
        # Section Write Monitoring Report Data Start
        monitoring_line = self.env['field.service.monitoring.data'].search([('so_number', '=', self.diagnosis_repair.order_id.id)]
        )
        assign = self.env['assign.engineer.details'].search([('order_id', '=', self.diagnosis_repair.order_id.id)])
        for rec in assign.assign_engineer_lines_ids:
            if rec.delivery_date:
                monitoring_line.repair_tat = (rec.delivery_date - monitoring_line.product_receive_date).days or 0
                monitoring_line.repair_time = (rec.assign_date - rec.delivery_date).days or 0
                monitoring_line.eng_repair_time = (rec.delivery_date - rec.assign_date).days or 0
            else:
                monitoring_line.repair_tat = None
                monitoring_line.repair_time = None
                monitoring_line.eng_repair_time = None

        if monitoring_line:
            if 'engineer_observation' in vals and monitoring_line.eng_observation != vals['engineer_observation']:
                monitoring_line.eng_observation = vals['engineer_observation']
         # Section Write Monitoring Report Data End

        try:
            if self.env['repair.status'].search(
                    [('id', '=', vals.get('task_status1'))]).repair_status == "Ready For QC":
                self.diagnosis_repair.test1 = True
            if vals['remarks']:
                remarks = self.env['remarks.history'].search([('order_id', '=', self.diagnosis_repair.order_id.id)])
                if remarks.id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': self.diagnosis_repair.order_id.id})
                    self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': self.remarks})

                else:
                    value = []
                    vals = (0, 0, {
                        'remarks': self.remarks,
                        'remark_id': remarks.id,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Diagnosis and Repair Engineer',
                    })
                    value.append(vals)
                    remarks.remarks_lines_ids = value
                    return res
        except:
            return res



"""Store Customer additional items linked with a repair diagnosis."""

class AdditionalItemQc(models.Model):
   _name = 'additional.items.qc'

   qc_id = fields.Many2one('diagnosis.repair')
   item_id = fields.Many2one('product.product', string='Item')
   qty = fields.Float(string='Quantity')
   remarks = fields.Text(string='Remarks')
   order_id = fields.Many2one('field.service',string="Order")

"""Store Customer special information such as Windows & BIOS credentials."""

class SpecialItemQc(models.Model):
   _name = 'special.items.qc'

   qc_id = fields.Many2one('diagnosis.repair')
   wui = fields.Char(string="Windows User Id")
   wup = fields.Char(string="Windows User Password")
   bui = fields.Char(string="BIOS User Id")
   bup = fields.Char(string="BIOS User Password")
   order_id = fields.Many2one('field.service', string="Order")











