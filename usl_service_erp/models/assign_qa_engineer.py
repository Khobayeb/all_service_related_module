import copy
import datetime
from email.policy import default
from datetime import datetime
from odoo import api, fields, models, _
from datetime import date
from .diagnosis_repair import DiagnosisRepair, DiagnosisRepairLines
from odoo.exceptions import ValidationError, UserError


class AssignQAEngineer(models.Model):
    _name = 'assign.qa.engineer'
    _rec_name = 'order_id'


    assign_qa_engineer_lines_ids = fields.One2many('assign.qa.engineer.line', 'engineer_id', string="Assign Engineer")
    order_id = fields.Many2one('field.service', string="Service Order", readonly=True)
    customer = fields.Many2one(related='order_id.customer_id', string='Customer', store=True)
    contact = fields.Char(related="order_id.phone", string='Contact No', readonly=True, store=True)
    item = fields.Many2one(related="order_id.product_id", string="Item", store=True)
    priority = fields.Selection(related="order_id.priority", string="Priority", store=True)
    priority_lavel_duration = fields.Char(related="order_id.priority_lavel_duration", string='Priority Level Duration', store=True)
    warranty = fields.Many2one(related='order_id.warranty_status', store=True)
    # assign_engineer_lines_id = fields.Many2one('assign.engineer.lines', string="Engineer")
    is_qa = fields.Boolean(string="Is QA?", default=False)
    qa_result = fields.Char(string="QA Result")
    qa = fields.Char(string="QA")
    test = fields.Char(string="Test")
    diagnosis_repair_id = fields.Many2one('diagnosis.repair', string='Diagnosis Repair')
    quality_id = fields.Many2one('quality.assurance')
    picking_id = fields.Many2one('stock.picking')
    self_qa_assign= fields.Boolean(default=False)
    repair_status_id = fields.Many2one('repair.status',
                                       related='order_id.repair_status1',
                                       string="Order Repair Status")

    @api.depends('assign_no')
    def _compute_is_qa(self):
        for rec in self:
            if rec.order_id:
                get_wanted_repair_status = self.env['repair.status'].sudo().search(
                    [('transection_type', '=',
                      self.env['transection.type'].sudo().search([('name', 'ilike', 'Ready For QC%')], limit=1).id)],
                    limit=1)
                if rec.order_id.repair_status1.id == get_wanted_repair_status.id:
                    rec.is_qa = True
                else:
                    rec.is_qa = False

    @api.model
    def create(self, vals):
        qa_assigned_state = self.env['repair.status'].sudo().search(
            [('transection_type', '=', self.env['transection.type'].sudo().search(
                [('name', '=ilike', 'QA Assigned%')], limit=1).id)], limit=1)
        res = super(AssignQAEngineer, self).create(vals)
        for rec in res:
            assign_qa_enginner_line = self.env['assign.qa.engineer.line']
            quality_assurance = self.env['quality.assurance'].search([('order_id','=',rec.order_id.id)], limit=1,order="id desc")
            for assign_qa_enginner in rec.assign_qa_engineer_lines_ids:
                if assign_qa_enginner and not assign_qa_enginner.quality_assurance_id:
                    assign_qa_enginner_line += assign_qa_enginner
            for assign_qa_engineer in assign_qa_enginner_line:
                assign_qa_engineer.quality_assurance_id = quality_assurance.id
                if res.self_qa_assign==False:
                    if assign_qa_engineer.quality_assurance_id.repair_status_id.repair_status not in ('Closed/Delivered', 'Canceled/Delivered', 'Sales Return(STBL)', 'Onsite Support Complete'):
                        assign_qa_engineer.quality_assurance_id.repair_status_id=qa_assigned_state.id
                assign_qa_enginner_line.quality_assurance_id.assigne_qa_engnr_ids=assign_qa_engineer.engineer_name.ids
        # if res.order_id.reopen_state != 'reopen':
        if res.order_id.repair_status1.repair_status not in ('Closed/Delivered', 'Canceled/Delivered', 'Sales Return(STBL)', 'Onsite Support Complete'):
            res.order_id.repair_status1 = qa_assigned_state.id
            res.order_id.qa = False
        return res

    # def write(self, vals):
    #     new_vals = copy.deepcopy(vals)
    #     if 'assign_engineer_lines_ids' in new_vals:
    #         for nv_line in vals['assign_engineer_lines_ids']:
    #             if nv_line[0] == 0 and 'engineer_name' in nv_line[2] and not isinstance(nv_line[2]['engineer_name'],
    #                                                                                     bool):
    #                 new_vals['assign_engineer_lines_ids'].remove(nv_line)
    #     res = super(AssignQAEngineer, self).write(new_vals)
    #     updated_engineer = []
    #     if 'assign_engineer_lines_ids' in vals:
    #         for line in vals['assign_engineer_lines_ids']:
    #             if line[0] == 1 and 'engineer_name' in line[2]:
    #                 updated_engineer.append((line[1], line[2]['engineer_name']))
    #             if line[0] == 0 and 'engineer_name' in line[2] and not isinstance(line[2]['engineer_name'], bool):
    #                 line[2]['engineer_id'] = self.id
    #                 create_assign_line = self.env['assign.engineer.lines'].create(line[2])
    #                 # self.assign_engineer_lines_ids+=(0,0,line[2])
    #                 updated_engineer.append((create_assign_line.id, line[2]['engineer_name']))
    #     if updated_engineer:
    #         for line_no, engineer in updated_engineer:
    #             diagnosis_lines = []
    #             deleted_lines = []
    #             assign_enginner_line = self.env['assign.engineer.lines']
    #             for assign_enginner in self.assign_engineer_lines_ids.filtered(lambda x: x.id == line_no):
    #                 # if assign_enginner and assign_enginner.diagnosis_repair_id and engineer == assign_enginner.engineer_name.id:
    #                 if assign_enginner and assign_enginner.diagnosis_repair_id:
    #                     get_diagnosis_line = assign_enginner.diagnosis_repair_id.diagnosis_repair_lines_ids.filtered(
    #                         lambda x: x.symptoms.id == assign_enginner.symptom_id.id)
    #                     for line in get_diagnosis_line:
    #                         if line.diagnosis_status not in ('pending', 'cancel'):
    #                             state_label = dict(line._fields['diagnosis_status'].selection).get(
    #                                 line.diagnosis_status)
    #                             raise ValidationError(
    #                                 _("You can not change engineer, because task " + line.symptoms + " already in " + state_label + " state"))
    #
    #
    #                         else:
    #                             # line.unlink()
    #                             line.engineer = assign_enginner.engineer_name.id
    #                             if line.diagnosis_status == 'cancel':
    #                                 line.diagnosis_status = 'pending'
    #
    #                 if assign_enginner and not assign_enginner.diagnosis_repair_id:
    #                     assign_enginner_line += assign_enginner
    #                     vals = {
    #                         'symptoms': assign_enginner.symptom_id.id,
    #                         'engineer': assign_enginner.engineer_name.id
    #                     }
    #                     diagnosis_lines.append((0, 0, vals))
    #             if diagnosis_lines:
    #                 get_same_engineer_diagnosis_data = self.env['diagnosis.repair'].sudo().search(
    #                     [('order_id', '=', self.order_id.id)])
    #                 if get_same_engineer_diagnosis_data:
    #                     get_same_engineer_diagnosis_data.write({
    #                         'diagnosis_repair_lines_ids': diagnosis_lines,
    #                         'repair_status_id': self.order_id.repair_status1.id
    #                     })
    #                     for assign_engineer in assign_enginner_line:
    #                         assign_engineer.diagnosis_repair_id = get_same_engineer_diagnosis_data.id
    #                 else:
    #                     if not isinstance(engineer, bool):
    #                         created_diagnosis = self.env['diagnosis.repair'].create({
    #                             'order_id': self.order_id.id,
    #                             'engineer': None,
    #                             'assign_engineer_id': self.id,
    #                             'contact': self.contact,
    #                             'priority': self.priority,
    #                             'priority_lavel_duration': self.priority_lavel_duration,
    #                             'warranty': self.warranty,
    #                             'repair_status_id': self.order_id.repair_status1.id,
    #                             'diagnosis_repair_lines_ids': diagnosis_lines
    #                         })
    #
    #                         for assign_engineer in assign_enginner_line:
    #                             assign_engineer.diagnosis_repair_id = created_diagnosis.id
    #                     if isinstance(engineer, bool):
    #                         for assign_engineer in assign_enginner_line:
    #                             assign_engineer.diagnosis_repair_id = None
    #
    #     return res

    @api.onchange('assign_engineer_lines_ids')
    def set_engineer_domain(self):
        if self.order_id:
            get_branch = self.order_id.branch_name
            get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
            get_related_engineer = self.env['res.users'].sudo().search(
                [('branch_id', '=', get_branch.id), ('id', 'in', get_enginners.ids)])
            return {'domain': {'assign_engineer_lines_ids.engineer_name': [('id', 'in', get_related_engineer.ids)]}}


        else:
            return {'domain': {'assign_engineer_lines_ids.engineer_name': [('id', 'in', False)]}}






# class AssignQAEngineerLine(models.Model):
#     _name = 'assign.qa.engineer.line'
#
#
#     engineer_name = fields.Many2one('res.users', string="Engineer", domain="[('id','in',engineer_name_domain)]")
#     assign_date = fields.Datetime(string='Assign Date', default=fields.Datetime.now)
#     assign_status1 = fields.Selection([('assigned', 'Assigned'), ('pending', 'Pending')], string="Assign Status")
#     assign_status2 = fields.Many2one('repair.status', string="Assign Status",
#                                      domain=lambda self: self._get_ready_for_qc_domain(),
#                                      default=lambda self: self.env['repair.status'].search(
#                                          [('transection_type', '=',
#                                            self.env['transection.type'].sudo().search([('name', 'ilike', 'QA Assigned%')],
#                                                                                       limit=1).id)]))
#     assign_for = fields.Selection([('diagnosis and repair', 'Diagnosis and Repair'), ('quality assurance', 'Quality Assurance'),('over phone communication', 'Over Phone Communication')], string="Assigned For")
#     # is_qa = fields.Char(string="Is QA?")
#     is_qa1 = fields.Boolean(string="Is QA?", default=False)
#     qa_result = fields.Many2one('repair.status', string="QA Status")
#     qa = fields.Char(string="QA Comment")
#     remarks = fields.Char(string="Remarks")
#     delivery_date = fields.Datetime(string="Delivery Date", readonly=True)
#
#     engineer_id = fields.Many2one('assign.qa.engineer', string="Assign")
#     symptom_id = fields.Many2one('symptoms.type', string="Symptom")
#     compute_symptom_id = fields.Many2many('symptoms.type', string="Symptom")
#
#     task_count = fields.Integer(string='Task Count', compute='_compute_task_count')
#     engineer_name_domain = fields.Many2many('res.users',
#                                             compute="_compute_engineer_domain",
#                                             readonly=True,
#                                             store=False,
#                                             )
#     possible_delivery_date = fields.Date(string='Possible Diagnosis Date', readonly=True)
#     quality_assurance_id = fields.Many2one('quality.assurance')
#     diagnosis_repair_id = fields.Many2one('diagnosis.repair', string='Diagnosis Repair')
#     diagnosis_repair_line_id = fields.Many2one('diagnosis.repair.lines',required=True, string='Diagnosis Repair Line')
#
#     # @api.depends('symptom_id')
#     # def _get_default_symptoms(self):
#     #     for rec in self:
#     #         get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#     #         get_eng_assign_line_symptoms = rec.engineer_id.assign_qa_engineer_lines_ids.filtered(
#     #             lambda x: not x.quality_assurance_id).symptom_id.ids
#     #         get_quality_assurance= self.env['quality.assurance'].sudo().search(
#     #             [('order_id', '=', rec.engineer_id.order_id.id)])
#     #         get_quality_assurance_line_symptoms = get_quality_assurance.qa_details_ids.symptoms.ids
#     #         actual_ids = []
#     #         for diagnosis_symp in get_quality_assurance_line_symptoms:
#     #             if diagnosis_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(diagnosis_symp)
#     #         for eng_line_symp in get_eng_assign_line_symptoms:
#     #             if eng_line_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(eng_line_symp)
#     #         rec.compute_symptom_id = get_so_symptoms
#
#     # @api.depends('symptom_id')
#     # def _get_default_symptoms(self):
#     #     for rec in self:
#     #         get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#     #         get_eng_assign_line_symptoms = rec.engineer_id.assign_qa_engineer_lines_ids.filtered(
#     #             lambda x: not x.diagnosis_repair_id).symptom_id.ids
#     #         get_diagnosis_repair = self.env['diagnosis.repair'].sudo().search(
#     #             [('order_id', '=', rec.engineer_id.order_id.id)])
#     #         get_diagnosis_line_symptoms = get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(
#     #             lambda x: x.diagnosis_status != 'cancel').symptoms.ids
#     #         actual_ids = []
#     #         for diagnosis_symp in get_diagnosis_line_symptoms:
#     #             if diagnosis_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(diagnosis_symp)
#     #         for eng_line_symp in get_eng_assign_line_symptoms:
#     #             if eng_line_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(eng_line_symp)
#     #         rec.compute_symptom_id = get_so_symptoms
#
#     @api.depends('engineer_id')
#     def _compute_engineer_domain(self):
#         if self.env.user.has_group('usl_service_erp.group_service_engineer'):
#             if self.engineer_id.order_id:
#                 get_branch = self.engineer_id.order_id.branch_name
#                 get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
#                 get_related_engineer = self.env['res.users'].sudo().search(
#                     [('branch_id', '=', get_branch.id), ('id', '=', self.env.user.id)])
#                 self.engineer_name_domain = get_related_engineer
#             else:
#                 self.engineer_name_domain = None
#         if self.env.user.has_group('usl_service_erp.group_service_manager'):
#             if self.engineer_id.order_id:
#                 get_branch = self.engineer_id.order_id.branch_name
#                 get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
#                 get_related_engineer = self.env['res.users'].sudo().search(
#                     [('branch_id', '=', get_branch.id), ('id', 'in', get_enginners.ids)])
#                 self.engineer_name_domain = get_related_engineer.ids
#             else:
#                 self.engineer_name_domain = None
#         else:
#             raise ValidationError("You don't have the authority for this particular action!")
#
#     def _get_ready_for_qc_domain(self):
#         transection_type = self.env['transection.type'].sudo().search([('name', '=ilike', 'QA Assigned%')]).id
#         get_assigned_domain = self.env['repair.status'].sudo().search([('transection_type', '=', transection_type)])
#         domain = [('id', 'in', get_assigned_domain.ids)]
#         return domain


class SingleSoEngineerAssignLine(models.Model):
    _name = 'assign.qa.engineer.line'
    _description = 'QA Engineer Assign Line'

    eng_assign_id = fields.Many2one('multi.qa.assign.engineer')

    order_id = fields.Many2one('field.service',"SO Number")
    product_id = fields.Many2one('product.product', "Service Item",related="order_id.product_id")
    customer_id = fields.Many2one('res.partner', "Customer", related="order_id.customer_id")
    order_time = fields.Datetime("Order Time",store=True,related="order_id.order_date")
    appx_delivery_date = fields.Date("Possible Delivery Date",store=True,related="order_id.p_delivery_date")
    repair_status_id = fields.Many2one('repair.status', "Assign Status",related="order_id.repair_status1")
    remarks = fields.Char("Remarks")
    #engineer_id = fields.Many2one('res.users', string="Engineer")
    engineer_id = fields.Many2one('assign.qa.engineer', string="Assign")
    engineer_name_domain = fields.Many2many('res.users',
                                            compute="_compute_engineer_domain",
                                            readonly=True,
                                            store=False,
                                            )
    engineer_name = fields.Many2one('res.users', string="Engineer", domain="[('id','in',engineer_name_domain)]")
    selected = fields.Boolean(string="Select")
    allowed_users = fields.Many2many('res.users', related='eng_assign_id.allowed_users')
    quality_assurance_id = fields.Many2one('quality.assurance')
    diagnosis_repair_id = fields.Many2one('diagnosis.repair', string='Diagnosis Repair')
    diagnosis_repair_line_id = fields.Many2one('diagnosis.repair.lines',string='Diagnosis Repair Line')
    task_count = fields.Integer(string='Task Count', compute='_compute_task_count')
    assign_status1 = fields.Selection([('assigned', 'Assigned'), ('pending', 'Pending')], string="Assign Status")
    assign_status2 = fields.Many2one('repair.status', string="Assign Status",
                                     domain=lambda self: self._get_ready_for_qc_domain(),
                                     default=lambda self: self.env['repair.status'].search(
                                         [('transection_type', '=',
                                           self.env['transection.type'].sudo().search(
                                               [('name', 'ilike', 'QA Assigned%')],
                                               limit=1).id)]))
    came_eng_diagnosis = fields.Many2one('diagnosis.repair.lines', string="Diagnosis Line")
    came_eng_qa = fields.Many2one('quality.assurance.details.lines', string="QA Line")


    def _get_ready_for_qc_domain(self):
        transection_type = self.env['transection.type'].sudo().search([('name', '=ilike', 'QA Assigned%')]).id
        get_assigned_domain = self.env['repair.status'].sudo().search([('transection_type', '=', transection_type)])
        domain = [('id', 'in', get_assigned_domain.ids)]
        return domain

    # def write(self, vals):
    #     if vals.get('engineer_name'):
    #         self.quality_assurance_id.assigne_qa_engnr_ids=[(4, vals['engineer_name'])]
    #         self.quality_assurance_id.repair_status_id = self.order_id.get_repair_status_info('qa assigned')[0]
    #     return super(SingleSoEngineerAssignLine,self).write(vals)


    @api.depends('engineer_id')
    def _compute_engineer_domain(self):
        picking = self.env['stock.picking'].sudo().search(
            [('service_order_id', '=', self.engineer_id.order_id.id), ('qa_transfer', '=', True)])
        get_branch = picking.transfer_to_branch.id
        get_engineers = self.env.ref("usl_service_erp.group_QA_engineer").users
        # get_managers = self.env.ref("usl_service_erp.group_QA_manager").users

        # common_users = get_engineers & get_managers
        common_users = get_engineers
        filtered_users = common_users.filtered(lambda user: user.branch_id.id == get_branch)

        for rec in self:
            rec.engineer_name_domain = filtered_users

    @api.model
    def create(self, vals):
        res = super(SingleSoEngineerAssignLine, self).create(vals)

        for rec in res:
            # rec.diagnosis_repair.order_id.repair_status1 = res.task_status1
            if rec.remarks != False:
                if self.env['remarks.history'].search(
                        [('order_id', '=', rec.engineer_id.order_id.id)]).id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': rec.engineer_id.order_id.id})
                else:
                    remark1 = self.env['remarks.history'].search(
                        [('order_id', '=', rec.engineer_id.order_id.id)])
                self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': rec.remarks,
                                                  'remarked_by': self.env.user.id,
                                                  'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                                  'remarked_place': 'Assigning QA Engineer'})
        return res

    def write(self, vals):
        res = super(SingleSoEngineerAssignLine, self).write(vals)
        try:
            if vals['remarks']:
                remarks_history = self.env['remarks.history'].search([('order_id', '=', self.engineer_id.order_id.id)])
                if remarks_history.id == False:
                    remark1 = self.env['remarks.history'].create({'order_id': self.engineer_id.order_id.id})
                    self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': self.remarks})
                else:
                    value = []
                    vals = (0, 0, {
                        'remarks': self.remarks,
                        'remark_id': remarks_history.id,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Assigning QA Engineer',
                    })
                    value.append(vals)
                    remarks_history.remarks_lines_ids = value
                    return res
        except:
            return res