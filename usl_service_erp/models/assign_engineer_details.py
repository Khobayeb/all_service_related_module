import copy

from odoo import api, fields, models, _
from datetime import date
from odoo.exceptions import ValidationError
from datetime import datetime


class AssignEngineerDetails(models.Model):
    _name = 'assign.engineer.details'
    _description = 'Assign Engineer Details'
    _rec_name = "assign_no"

    assign_no = fields.Char(string='Assign No', required=True, copy=False, readonly=True,
                            default=lambda self: _('New'))
    assign_engineer_lines_ids = fields.One2many('assign.engineer.lines', 'engineer_id', string="Assign Engineer")
    order_id = fields.Many2one('field.service', string="Service Order", readonly=True)
    branch_id = fields.Many2one('res.branch', string='Branch')
    customer = fields.Many2one(related='order_id.customer_id', string='Customer')
    contact = fields.Char(related="order_id.phone", string='Contact No', readonly=True)
    item = fields.Many2one(related="order_id.product_id", string="Item")
    priority = fields.Selection(related="order_id.priority", string="Priority")
    priority_lavel_duration = fields.Char(related="order_id.priority_lavel_duration", string='Priority Level Duration')
    warranty = fields.Many2one('warranty.status', related='order_id.warranty_status', store=True)
    is_qa = fields.Boolean(string="Is QA?", default=False, compute="_compute_is_qa")
    qa_result = fields.Char(string="QA Result")
    qa = fields.Char(string="QA")
    test = fields.Char(string="Test")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    department_id = fields.Many2one('operating.unit', related="order_id.departments")
    picking_id = fields.Many2one('stock.picking')
    repair_status = fields.Many2one('repair.status', related='order_id.repair_status1')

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
        if vals.get('assign_no', _('New')) == _('New'):
            vals['assign_no'] = self.env['ir.sequence'].next_by_code('assign.engineer.details') or _('New')
        res = super(AssignEngineerDetails, self).create(vals)
        for rec in res:
            diagnosis_lines = []
            assign_enginner_line = self.env['assign.engineer.lines']
            for assign_enginner in rec.assign_engineer_lines_ids:
                if assign_enginner and not assign_enginner.diagnosis_repair_id:
                    assign_enginner_line += assign_enginner
                    if assign_enginner.engineer_name:
                        vals = {
                            'symptoms': assign_enginner.symptom_id.id,
                            'engineer': assign_enginner.engineer_name.id,
                            'customer_confirmation': 'confirmed' if assign_enginner.engineer_id.order_id.warranty_status.is_warranty == True else None
                        }
                        diagnosis_lines.append((0, 0, vals))
            if diagnosis_lines:
                created_diagnosis = self.env['diagnosis.repair'].create({
                    'order_id': rec.order_id.id,
                    'branch_location_id': rec.order_id.branch_name.id,
                    'assign_engineer_id': rec.id,
                    'contact': rec.contact,
                    'priority': rec.priority,
                    'priority_lavel_duration': rec.priority_lavel_duration,
                    'warranty': rec.warranty.id,
                    'repair_status_id': rec.order_id.repair_status1.id,
                    'diagnosis_repair_lines_ids': diagnosis_lines,
                    'department_id': rec.department_id.id,
                })
                for assign_engineer, diagnosis_line_id in zip(assign_enginner_line,
                                                              created_diagnosis.diagnosis_repair_lines_ids):
                    assign_engineer.write({
                        'diagnosis_repair_id': created_diagnosis.id,
                    })
                    duplicate_exists = assign_enginner_line.filtered(
                        lambda l: l.symptom_id == assign_engineer.symptom_id
                                  and l.diagnosis_repair_line_id
                    )
                    if duplicate_exists:
                        assign_engineer.write({
                            'diagnosis_repair_line_id': diagnosis_line_id.id
                        })
        return res

    def write(self, vals):
        new_vals = copy.deepcopy(vals)
        if 'assign_engineer_lines_ids' in new_vals:
            for nv_line in vals['assign_engineer_lines_ids']:
                if nv_line[0] == 0 and 'engineer_name' in nv_line[2] and not isinstance(nv_line[2]['engineer_name'],
                                                                                        bool):
                    new_vals['assign_engineer_lines_ids'].remove(nv_line)

        res = super(AssignEngineerDetails, self).write(new_vals)
        if self.order_id.converted_pickup_delivery_via_forwarded:
            existing_diagnosis = self.env['diagnosis.repair'].search([('order_id', '=', self.order_id.id)], limit=1)
            if existing_diagnosis:
                    self.env.cr.execute("""SELECT id FROM repair_status WHERE repair_status ILIKE %s LIMIT 1 """, ('Assigned%',))
                    repair_status = self.env.cr.fetchone()
                    if repair_status:
                        repair_status_id = repair_status[0]
                        self.env.cr.execute("""UPDATE diagnosis_repair SET repair_status_id = %s WHERE order_id = %s """, (repair_status_id, self.order_id.id))
                        self.env.cr.commit()
        updated_engineer = []
        if 'assign_engineer_lines_ids' in vals:
            for line in vals['assign_engineer_lines_ids']:
                if line[0] == 1 and 'engineer_name' in line[2]:
                    updated_engineer.append((line[1], line[2]['engineer_name']))

                    if self.order_id.converted_from_onsite_service:
                        existing_assign_line = self.env['assign.engineer.lines'].browse(line[1])
                        if existing_assign_line:
                            diagnosis_vals = {
                                'order_id': self.order_id.id,
                                'engineer': existing_assign_line.engineer_name.id,
                                'assign_engineer_id': self.id,
                                'contact': self.contact,
                                'priority': self.priority,
                                'priority_lavel_duration': self.priority_lavel_duration,
                                'warranty': self.warranty.id,
                                'repair_status_id': self.order_id.repair_status1.id,
                                'department_id': self.order_id.departments.id,
                                'branch_location_id': self.order_id.branch_name.id,
                                'diagnosis_repair_lines_ids': [(0, 0, {
                                    'symptoms': existing_assign_line.symptom_id.id,
                                    'engineer': existing_assign_line.engineer_name.id,
                                    'customer_confirmation': 'confirmed' if self.order_id.warranty_status.is_warranty == True else None
                                })]
                            }
                            new_diagnosis = self.env['diagnosis.repair'].create(diagnosis_vals)
                            existing_assign_line.write({
                                'diagnosis_repair_id': new_diagnosis.id,
                                'diagnosis_repair_line_id': new_diagnosis.diagnosis_repair_lines_ids[
                                    0].id if new_diagnosis.diagnosis_repair_lines_ids else False
                            })

                if line[0] == 0 and 'engineer_name' in line[2] and not isinstance(line[2]['engineer_name'], bool):
                    line[2]['engineer_id'] = self.id
                    create_assign_line = self.env['assign.engineer.lines'].create(line[2])
                    updated_engineer.append((create_assign_line.id, line[2]['engineer_name']))

        # FIXED: Improved engineer change handling to prevent duplicate diagnosis lines
        if updated_engineer:
            for line_no, engineer in updated_engineer:
                assign_line = self.env['assign.engineer.lines'].browse(line_no)

                if assign_line and assign_line.diagnosis_repair_line_id:
                    # Update existing diagnosis line instead of creating new one
                    if assign_line.diagnosis_repair_line_id.diagnosis_status in ('pending', 'cancel', 'forwarded'):
                        assign_line.diagnosis_repair_line_id.write({
                            'engineer': engineer,
                            'diagnosis_status': 'pending'
                        })
                    else:
                        state_label = dict(
                            assign_line.diagnosis_repair_line_id._fields['diagnosis_status'].selection).get(
                            assign_line.diagnosis_repair_line_id.diagnosis_status)
                        raise ValidationError(
                            _("You cannot change engineer for symptom '%s' because it's already in '%s' state") %
                            (assign_line.symptom_id.name, state_label)
                        )

                elif assign_line and not assign_line.diagnosis_repair_line_id:
                    # Create new diagnosis line only if doesn't exist
                    diagnosis_lines = []
                    vals = {
                        'symptoms': assign_line.symptom_id.id,
                        'engineer': assign_line.engineer_name.id,
                        'customer_confirmation': 'confirmed' if self.order_id.warranty_status.is_warranty == True else None
                    }
                    diagnosis_lines.append((0, 0, vals))

                    if diagnosis_lines:
                        existing_diagnosis = self.env['diagnosis.repair'].search([
                            ('order_id', '=', self.order_id.id)
                        ], limit=1)

                        if existing_diagnosis:
                            new_diagnosis_line = self.env['diagnosis.repair.lines'].create({
                                'diagnosis_repair': existing_diagnosis.id,
                                'symptoms': assign_line.symptom_id.id,
                                'engineer': assign_line.engineer_name.id,
                                'customer_confirmation': 'confirmed' if self.order_id.warranty_status.is_warranty == True else None
                            })
                            assign_line.write({
                                'diagnosis_repair_id': existing_diagnosis.id,
                                'diagnosis_repair_line_id': new_diagnosis_line.id
                            })
                        else:
                            created_diagnosis = self.env['diagnosis.repair'].create({
                                'order_id': self.order_id.id,
                                'engineer': None,
                                'assign_engineer_id': self.id,
                                'contact': self.contact,
                                'priority': self.priority,
                                'priority_lavel_duration': self.priority_lavel_duration,
                                'warranty': self.warranty.id,
                                'repair_status_id': self.order_id.repair_status1.id,
                                'diagnosis_repair_lines_ids': diagnosis_lines,
                                'department_id': self.order_id.departments.id,
                                'branch_location_id': self.order_id.branch_name.id
                            })
                            assign_line.write({
                                'diagnosis_repair_id': created_diagnosis.id,
                                'diagnosis_repair_line_id': created_diagnosis.diagnosis_repair_lines_ids[0].id
                            })
        return res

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

    @api.onchange('assign_engineer_lines_ids')
    def _onchange_assign_engineer_lines_ids(self):
        """When engineer is selected in any line, assign that engineer to all symptoms"""
        for rec in self:
            if rec.assign_engineer_lines_ids:
                line_with_engineer = rec.assign_engineer_lines_ids.filtered(lambda l: l.engineer_name)
                if line_with_engineer:
                    engineer_to_assign = line_with_engineer[0].engineer_name
                    for line in rec.assign_engineer_lines_ids:
                        if not line.engineer_name:
                            line.engineer_name = engineer_to_assign

    @api.model
    def debug_warranty_status(self):
        for rec in self:
            if rec.order_id:
                print("Order ID:", rec.order_id.id)
                print("Order Warranty Status:", rec.order_id.warranty_status)
                print("Related Warranty:", rec.warranty)
            else:
                print("No order_id set")


class AssignEngineerLines(models.Model):
    _name = "assign.engineer.lines"
    _description = "Assign Engineer Lines"
    _rec_name = "engineer_name"

    symptom_id = fields.Many2one('symptoms.type', string="Symptom", domain="[('id','in',compute_symptom_id)]")
    compute_symptom_id = fields.Many2many('symptoms.type', string="Symptom", compute="_get_default_symptoms")
    engineer_name = fields.Many2one('res.users', string="Engineer", domain="[('id','in',engineer_name_domain)]")
    assign_date = fields.Datetime(string='Assign Date', default=fields.Datetime.now)
    assign_status1 = fields.Selection([('assigned', 'Assigned'), ('pending', 'Pending')], string="Assign Status")
    assign_status2 = fields.Many2one('repair.status', string="Assign Status",
                                     domain=lambda self: self._get_assigned_domain(),
                                     default=lambda self: self.env['repair.status'].search(
                                         [('repair_status', '=', self.env['transection.type'].sudo().search(
                                             [('name', 'ilike', 'Pending/In Progress%')], limit=1).id)]))
    assign_for = fields.Selection(
        [('diagnosis and repair', 'Diagnosis and Repair'), ('quality assurance', 'Quality Assurance'),
         ('over phone communication', 'Over Phone Communication')], string="Assigned For")
    is_qa1 = fields.Boolean(string="Is QA?", default=False)
    qa_result = fields.Many2one('repair.status', string="QA Status")
    qa = fields.Char(string="QA Comment")
    remarks = fields.Char(string="Remarks")
    delivery_date = fields.Datetime(string="Engineer Delivery Date", readonly=True)
    engineer_id = fields.Many2one('assign.engineer.details', string="Assign")
    task_count = fields.Integer(string='Task Count', compute='_compute_task_count')
    engineer_name_domain = fields.Many2many('res.users',
                                            compute="_compute_engineer_domain",
                                            readonly=True,
                                            store=False,
                                            )
    possible_delivery_date = fields.Date(string='Possible Diagnosis Date', readonly=True)
    diagnosis_repair_id = fields.Many2one('diagnosis.repair')
    diagnosis_status = fields.Selection(
        [('pending', 'Pending'), ('progress', 'Diagnosis In-Progress'), ('diagnosis_complete', 'Diagnosis Complete'),
         ('forwarded', 'Forwarded'),
         ('repair_progress', 'Repair In-Progress'), ('complete', 'Repair Complete'), ('cancel', 'Cancelled'),
         ('cancel_completed', 'Cancelled or Completed'), ('not_possible', 'Repair Not Possible'),
         ('product_not_available', 'Product Not Available')],
        string="Diagnosis Status", readonly=True, tracking=True, compute="get_diagnosis_status")
    came_eng_diagnosis = fields.Many2one('diagnosis.repair.lines', string="Diagnosis Line")
    came_eng_qa = fields.Many2one('quality.assurance.details.lines', string="QA Line")
    diagnosis_repair_line_id = fields.Many2one('diagnosis.repair.lines')

    @api.onchange('engineer_name')
    def onchange_engineer_name(self):
        rip_stat = self.env['repair.status'].search([('repair_status', '=', 'Assigned')], limit=1)
        for rec in self:
            if rec.engineer_name:
                rec.engineer_id.repair_status = rip_stat.id
                rec.engineer_id.order_id.repair_status1 = rip_stat.id

    @api.depends("engineer_id", 'engineer_name')
    def get_diagnosis_status(self):
        for rec in self:
            rec.diagnosis_status = False
            rep_stat = rec.engineer_id.order_id.get_repair_status_info('qa return')[0]
            if rec.diagnosis_repair_id:
                diagnosis_lines = self.env['diagnosis.repair.lines'].search(
                    [('id', '=', rec.diagnosis_repair_line_id.id)])
                for line in diagnosis_lines:
                    if rec.symptom_id == line.symptoms and rec.engineer_name == line.engineer:
                        rec.diagnosis_status = line.diagnosis_status
                        rec.possible_delivery_date = line.possible_delivery_date

    @api.depends('symptom_id')
    def _get_default_symptoms(self):
        for rec in self:
            get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
            get_eng_assign_line_symptoms = rec.engineer_id.assign_engineer_lines_ids.filtered(
                lambda x: not x.diagnosis_repair_id).symptom_id.ids
            get_diagnosis_repair = self.env['diagnosis.repair'].sudo().search(
                [('order_id', '=', rec.engineer_id.order_id.id)])

            get_diagnosis_line_symptoms = get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(
                lambda x: x.diagnosis_status not in ('cancel', 'forwarded')).symptoms.ids

            actual_ids = []
            for diagnosis_symp in get_diagnosis_line_symptoms:
                if diagnosis_symp in get_so_symptoms:
                    get_so_symptoms.remove(diagnosis_symp)
            for eng_line_symp in get_eng_assign_line_symptoms:
                if eng_line_symp in get_so_symptoms:
                    get_so_symptoms.remove(eng_line_symp)
            rec.compute_symptom_id = get_so_symptoms

    @api.onchange('symptom_id')
    def set_symptom_domain(self):
        for rec in self:
            get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
            get_eng_assign_line_symptoms = rec.engineer_id.assign_engineer_lines_ids.filtered(
                lambda x: not x.diagnosis_repair_id).symptom_id.ids
            get_diagnosis_repair = self.env['diagnosis.repair'].sudo().search(
                [('order_id', '=', rec.engineer_id.order_id.id)])

            get_diagnosis_line_symptoms = get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(
                lambda x: x.diagnosis_status not in ('cancel', 'forwarded')).symptoms.ids

            actual_ids = []
            for diagnosis_symp in get_diagnosis_line_symptoms:
                if diagnosis_symp in get_so_symptoms:
                    get_so_symptoms.remove(diagnosis_symp)
            for eng_line_symp in get_eng_assign_line_symptoms:
                if eng_line_symp in get_so_symptoms:
                    get_so_symptoms.remove(eng_line_symp)
            if get_so_symptoms:
                domain = {'domain': {'symptom_id': [('id', 'in', get_so_symptoms)]}}
            else:
                domain = {'domain': {'symptom_id': [('id', '=', 0)]}}
            return domain

    def create(self, vals):
        res = super(AssignEngineerLines, self).create(vals)

        for rec in res:
            if rec.remarks:
                if not self.env['remarks.history'].search([('order_id', '=', rec.engineer_id.order_id.id)]).id:
                    remark1 = self.env['remarks.history'].create({'order_id': rec.engineer_id.order_id.id})
                else:
                    remark1 = self.env['remarks.history'].search([('order_id', '=', rec.engineer_id.order_id.id)])
                self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': rec.remarks,
                                                  'remarked_by': self.env.user.id,
                                                  'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                                  'remarked_place': 'Assigning Engineer'})

            if rec.engineer_id.order_id.repair_status1.sequence < rec.assign_status2.sequence:
                rec.engineer_id.order_id.repair_status1 = rec.assign_status2.id

            monitoring_line = rec.env['field.service.monitoring.data'].search(
                [('so_number', '=', res.engineer_id.order_id.id)])

            if monitoring_line and rec.assign_for == 'quality assurance':
                monitoring_line.assign_by_qa = self.env.user.id
                monitoring_line.assign_eng_qa = rec.engineer_name
                monitoring_line.assign_date_qa = rec.assign_date
                monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0

            elif monitoring_line and rec.assign_for == 'diagnosis and repair':
                monitoring_line.assign_by_dr = self.env.user.id
                monitoring_line.assign_eng_dr = rec.engineer_name
                monitoring_line.assign_date_dr = rec.assign_date
                monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0

            elif monitoring_line and rec.assign_for == 'over phone communication':
                monitoring_line.assign_by_opc = self.env.user.id
                monitoring_line.assign_eng_opc = rec.engineer_name
                monitoring_line.assign_date_opc = rec.assign_date
                monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0

            if not self.env['field.service.monitoring.report'].search(
                    [('so_number', '=', res.engineer_id.order_id.id)]).id:
                monitoring_report = self.env['field.service.monitoring.report'].create(
                    {'so_number': res.engineer_id.order_id.id})
            else:
                monitoring_report = self.env['field.service.monitoring.report'].search(
                    [('so_number', '=', res.engineer_id.order_id.id)])

            self.env['field.service.monitoring.report.lines'].create({'monitoring_report_id': monitoring_report.id,
                                                                      'so_number': rec.engineer_id.order_id.id,
                                                                      'assign_by': self.env.user.id,
                                                                      'assign_for': rec.engineer_name.id,
                                                                      'assign_date': rec.assign_date,
                                                                      'assign_status': rec.assign_status2.id,
                                                                      'qa_status': rec.qa_result.id,
                                                                      'remarks': rec.remarks,
                                                                      'delivery_date': rec.delivery_date,
                                                                      'qa_comment': rec.qa,
                                                                      })
        return res

    @api.model
    def write(self, vals):
        res = super(AssignEngineerLines, self).write(vals)

        for rec in self:
            # Check if qa_result is being set OR already equals target
            if (
                    ('qa_result' in vals and
                     vals['qa_result'] == rec.engineer_id.order_id.get_repair_status_info('qa return')[0])
                    or rec.qa_result == rec.engineer_id.order_id.get_repair_status_info('qa return')[0]
            ):
                rec._create_duplicate_line_for_qa_return()

            # FIXED: Enhanced engineer assignment logic
            if 'engineer_name' in vals and vals['engineer_name']:
                if not rec.diagnosis_repair_line_id:
                    # Create new diagnosis line only if it doesn't exist
                    if rec.diagnosis_repair_id:
                        new_diag_line = self.env['diagnosis.repair.lines'].create({
                            'diagnosis_repair': rec.diagnosis_repair_id.id,
                            'engineer': vals['engineer_name'],
                            'symptoms': rec.symptom_id.id,
                            'customer_confirmation': 'confirmed' if rec.engineer_id.order_id.warranty_status.is_warranty == True else None,
                            'diagnosis_status': 'pending'
                        })
                        rec.diagnosis_repair_line_id = new_diag_line.id
                else:
                    # Update existing diagnosis line - but only if in allowed statuses
                    if rec.diagnosis_repair_line_id.diagnosis_status in ('pending', 'cancel', 'forwarded'):
                        rec.diagnosis_repair_line_id.write({
                            'engineer': vals['engineer_name'],
                            'diagnosis_status': 'pending'
                        })
                    else:
                        state_label = dict(rec.diagnosis_repair_line_id._fields['diagnosis_status'].selection).get(
                            rec.diagnosis_repair_line_id.diagnosis_status)
                        raise ValidationError(
                            _("You cannot change engineer for symptom '%s' because it's already in '%s' state") %
                            (rec.symptom_id.symptom, state_label)
                        )

        monitoring_line = self.env['field.service.monitoring.data'].search(
            [('so_number', '=', self.engineer_id.order_id.id)])

        if 'remarks' in vals.keys() and monitoring_line and monitoring_line.remarks != vals['remarks']:
            monitoring_line.remarks = vals['remarks']
        elif 'assign_status2' in vals.keys() and monitoring_line and monitoring_line.assign_status != vals['assign_status2']:
            monitoring_line.assign_status = vals['assign_status2']
        elif 'assign_date' in vals.keys() and monitoring_line and monitoring_line.assign_date != vals['assign_date']:
            monitoring_line.assign_date = vals['assign_date']
        elif 'assign_for' in vals.keys() and monitoring_line and monitoring_line.assign_f != vals['assign_for']:
            monitoring_line.assign_f = vals['assign_for']
        elif 'engineer_name' in vals.keys() and monitoring_line and monitoring_line.assign_eng_qa != vals[
            'engineer_name']:
            monitoring_line.assign_eng_qa = vals['engineer_name']
        elif 'assign_date' in vals.keys() and monitoring_line and monitoring_line.assign_date_qa != vals['assign_date']:
            monitoring_line.assign_date_qa = vals['assign_date']

        try:
            if vals['remarks']:
                remarks = self.env['remarks.history'].search([('order_id', '=', self.engineer_id.order_id.id)])
                if not remarks.id:
                    remark1 = self.env['remarks.history'].create({'order_id': self.engineer_id.order_id.id})
                    self.env['remarks.lines'].create({'remark_id': remark1.id,
                                                      'remarks': self.remarks
                                                      })
                else:
                    value = []
                    vals = (0, 0, {
                        'remarks': self.remarks,
                        'remark_id': remarks.id,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Assigning Engineer',
                    })
                    value.append(vals)
                    remarks.remarks_lines_ids = value
                return res
        except:
            return res

        return res

    def _create_duplicate_line_for_qa_return(self):
        """Helper to duplicate current record with specific modifications."""
        self.ensure_one()

        duplicate_exists = self.search([
            ('symptom_id', '=', self.symptom_id.id),
            ('engineer_id', '=', self.engineer_id.id),
            ('is_qa1', '=', False),
            ('qa_result', '=', False),
            ('diagnosis_repair_line_id', '=', False),
        ], limit=1)

        if not duplicate_exists:
            self.copy({
                'engineer_name': False,
                'is_qa1': False,
                'qa_result': False,
                'possible_delivery_date': False,
                'delivery_date': False,
                'diagnosis_repair_line_id': False
            })

    def _get_assigned_domain(self):
        transection_type = self.env['transection.type'].sudo().search([('name', '=ilike', 'Assigned%')]).id
        get_assigned_domain = self.env['repair.status'].sudo().search([('transection_type', '=', transection_type)])
        domain = [('id', 'in', get_assigned_domain.ids)]
        return domain

    @api.depends('engineer_id')
    def _compute_engineer_domain(self):
        if self.env.user.has_group('usl_service_erp.group_service_engineer'):
            if self.engineer_id.order_id:
                get_branch = self.engineer_id.order_id.branch_name
                get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
                get_related_engineer = self.env['res.users'].sudo().search(
                    [('branch_id', '=', get_branch.id), ('id', '=', self.env.user.id)])
                self.engineer_name_domain = get_related_engineer
            else:
                self.engineer_name_domain = None
        if self.env.user.has_group('usl_service_erp.group_service_manager'):
            if self.engineer_id.order_id:
                get_branch = self.engineer_id.order_id.branch_name
                get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
                get_related_engineer = self.env['res.users'].sudo().search(
                    [('branch_id', '=', get_branch.id), ('id', 'in', get_enginners.ids)])
                self.engineer_name_domain = get_related_engineer
            else:
                self.engineer_name_domain = None
        else:
            raise ValidationError("You don't have the authority for this particular action!")

    def _compute_task_count(self):
        for rec in self:
            task_count = self.env['diagnosis.repair'].search_count([('engineer', '=', rec.engineer_name.id)])
            rec.task_count = task_count

    def name_get(self):
        list = []
        for rec in self:
            name = str(rec.engineer_name.name) + ' ' + str(rec.task_count)
            list.append((rec.id, name))
        return list

# import copy
#
# from odoo import api, fields, models, _
# from datetime import date
# from odoo.exceptions import ValidationError
# from datetime import datetime
#
#
# class AssignEngineerDetails(models.Model):
#     _name = 'assign.engineer.details'
#     _description = 'Assign Engineer Details'
#     _rec_name = "assign_no"
#
#     assign_no = fields.Char(string='Assign No', required=True, copy=False, readonly=True,
#                             default=lambda self: _('New'))
#     assign_engineer_lines_ids = fields.One2many('assign.engineer.lines', 'engineer_id', string="Assign Engineer")
#     order_id = fields.Many2one('field.service', string="Service Order", readonly=True)
#     branch_id = fields.Many2one('res.branch', string='Branch')
#     customer = fields.Many2one(related='order_id.customer_id', string='Customer')
#     contact = fields.Char(related="order_id.phone", string='Contact No', readonly=True)
#     item = fields.Many2one(related="order_id.product_id", string="Item")
#     priority = fields.Selection(related="order_id.priority", string="Priority")
#     priority_lavel_duration = fields.Char(related="order_id.priority_lavel_duration", string='Priority Level Duration')
#     warranty = fields.Many2one('warranty.status',related='order_id.warranty_status', store=True)
#     # assign_engineer_lines_id = fields.Many2one('assign.engineer.lines', string="Engineer")
#     is_qa = fields.Boolean(string="Is QA?", default=False, compute="_compute_is_qa")
#     qa_result = fields.Char(string="QA Result")
#     qa = fields.Char(string="QA")
#     test = fields.Char(string="Test")
#     company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
#     department_id = fields.Many2one('operating.unit', related="order_id.departments")
#     picking_id = fields.Many2one('stock.picking')
#     repair_status = fields.Many2one('repair.status', related='order_id.repair_status1')
#
#     @api.depends('assign_no')
#     def _compute_is_qa(self):
#         for rec in self:
#             if rec.order_id:
#                 get_wanted_repair_status = self.env['repair.status'].sudo().search(
#                     [('transection_type', '=', self.env['transection.type'].sudo().search([('name','ilike','Ready For QC%')],limit=1).id)], limit=1)
#                 if rec.order_id.repair_status1.id == get_wanted_repair_status.id:
#                     rec.is_qa = True
#                 else:
#                     rec.is_qa = False
#
#     @api.model
#     def create(self, vals):
#         if vals.get('assign_no', _('New')) == _('New'):
#             vals['assign_no'] = self.env['ir.sequence'].next_by_code('assign.engineer.details') or _('New')
#         res = super(AssignEngineerDetails, self).create(vals)
#         for rec in res:
#             diagnosis_lines = []
#             get_engineer = rec.assign_engineer_lines_ids.engineer_name.ids
#             # for engineer in get_engineer:
#             assign_enginner_line = self.env['assign.engineer.lines']
#             for assign_enginner in rec.assign_engineer_lines_ids:
#                 if assign_enginner and not assign_enginner.diagnosis_repair_id:
#                     assign_enginner_line+=assign_enginner
#                     if assign_enginner.engineer_name:
#                         vals = {
#                             'symptoms': assign_enginner.symptom_id.id,
#                             'engineer': assign_enginner.engineer_name.id,
#                             # 'diagnosis_status': 'pending'
#                             'customer_confirmation':'confirmed' if assign_enginner.engineer_id.order_id.warranty_status.is_warranty==True else None
#                         }
#                         diagnosis_lines.append((0, 0, vals))
#                     # else:
#                     #     vals = {
#                     #         'symptoms': assign_enginner.symptom_id.id,
#                     #         'engineer': assign_enginner.engineer_name.id,
#                     #
#                     #     }
#             if diagnosis_lines:
#                 created_diagnosis=self.env['diagnosis.repair'].create({
#                     'order_id': rec.order_id.id,
#                     'branch_location_id': rec.order_id.branch_name.id,
#                     # 'engineer': engineer,
#                     'assign_engineer_id': rec.id,
#                     'contact': rec.contact,
#                     'priority': rec.priority,
#                     'priority_lavel_duration': rec.priority_lavel_duration,
#                     'warranty': rec.warranty.id,
#                     'repair_status_id': rec.order_id.repair_status1.id,
#                     'diagnosis_repair_lines_ids': diagnosis_lines,
#                     'department_id':rec.department_id.id,
#
#                 })
#                 for assign_engineer, diagnosis_line_id in zip(assign_enginner_line, created_diagnosis.diagnosis_repair_lines_ids):
#                     assign_engineer.write({
#                         'diagnosis_repair_id': created_diagnosis.id,
#                     })
#                     duplicate_exists = assign_enginner_line.filtered(
#                         lambda l: l.symptom_id == assign_engineer.symptom_id
#                                   and l.diagnosis_repair_line_id
#                     )
#                     if duplicate_exists:
#                         assign_engineer.write({
#                             'diagnosis_repair_line_id': diagnosis_line_id.id
#                         })
#
#         return res
#
#     def write(self, vals):
#         new_vals=copy.deepcopy(vals)
#         if 'assign_engineer_lines_ids' in new_vals:
#             for nv_line in vals['assign_engineer_lines_ids']:
#                 if nv_line[0] == 0 and 'engineer_name' in nv_line[2] and not isinstance(nv_line[2]['engineer_name'],bool):
#                     new_vals['assign_engineer_lines_ids'].remove(nv_line)
#         res=super(AssignEngineerDetails, self).write(new_vals)
#         updated_engineer=[]
#         if 'assign_engineer_lines_ids' in vals:
#             for line in vals['assign_engineer_lines_ids']:
#                 if line [0]==1 and 'engineer_name' in line[2]:
#                     updated_engineer.append((line[1],line[2]['engineer_name']))
#
#                     if self.order_id.converted_from_onsite_service:
#                         existing_assign_line = self.env['assign.engineer.lines'].browse(line[1])
#                         if existing_assign_line:
#                             diagnosis_vals = {
#                                 'order_id': self.order_id.id,
#                                 'engineer': existing_assign_line.engineer_name.id,
#                                 'assign_engineer_id': self.id,
#                                 'contact': self.contact,
#                                 'priority': self.priority,
#                                 'priority_lavel_duration': self.priority_lavel_duration,
#                                 'warranty': self.warranty.id,
#                                 'repair_status_id': self.order_id.repair_status1.id,
#                                 'department_id': self.order_id.departments.id,
#                                 'branch_location_id': self.order_id.branch_name.id,
#                                 'diagnosis_repair_lines_ids': [(0, 0, {
#                                     'symptoms': existing_assign_line.symptom_id.id,
#                                     'engineer': existing_assign_line.engineer_name.id,
#                                     'customer_confirmation': 'confirmed' if self.order_id.warranty_status.is_warranty == True else None
#                                 })]
#                             }
#
#                             new_diagnosis = self.env['diagnosis.repair'].create(diagnosis_vals)
#                             existing_assign_line.write({
#                                 'diagnosis_repair_id': new_diagnosis.id,
#                                 'diagnosis_repair_line_id': new_diagnosis.diagnosis_repair_lines_ids[
#                                     0].id if new_diagnosis.diagnosis_repair_lines_ids else False
#                             })
#
#                 if line[0] == 0 and 'engineer_name' in line[2] and not isinstance(line[2]['engineer_name'],bool):
#                     line[2]['engineer_id']=self.id
#                     create_assign_line=self.env['assign.engineer.lines'].create(line[2])
#                     # self.assign_engineer_lines_ids+=(0,0,line[2])
#                     updated_engineer.append((create_assign_line.id, line[2]['engineer_name']))
#         if updated_engineer:
#             for line_no,engineer in updated_engineer:
#                 diagnosis_lines=[]
#                 deleted_lines=[]
#                 assign_enginner_line = self.env['assign.engineer.lines']
#                 for assign_enginner in self.assign_engineer_lines_ids.filtered(lambda x:x.id==line_no):
#                    # if assign_enginner and assign_enginner.diagnosis_repair_id and engineer == assign_enginner.engineer_name.id:
#                    if assign_enginner and assign_enginner.diagnosis_repair_id:
#                         get_diagnosis_line = assign_enginner.diagnosis_repair_id.diagnosis_repair_lines_ids.filtered(
#                             lambda x: x.symptoms.id == assign_enginner.symptom_id.id)
#                         for d_line in get_diagnosis_line:
#                             if d_line.diagnosis_status in ('pending','cancel'):
#                                 d_line.write({
#                                     'engineer': engineer
#                                 })
#                         # for line in get_diagnosis_line:
#                             # if line.diagnosis_status not in ('pending','cancel'):
#                             #     state_label = dict(line._fields['diagnosis_status'].selection).get(
#                             #         line.diagnosis_status)
#                             #     raise ValidationError(
#                             #         _("You can not change engineer, because task " + line.symptoms + " already in "+state_label+" state"))
#                             #
#                             #
#                             # else:
#                             #     # line.unlink()
#                             #     line.engineer=assign_enginner.engineer_name.id
#                             #     if line.diagnosis_status=='cancel':
#                             #         line.diagnosis_status='pending'
#                                 # deleted_lines.append(line)
#                                 # assign_enginner_line += assign_enginner
#                                 # vals = {
#                                 #     'symptoms': line.symptoms.id,
#                                 #     'possible_solution':line.possible_solution,
#                                 #     'learner_id':line.learner_id,
#                                 #     'engineer_observation':line.engineer_observation.id,
#                                 #     'diagnosis_date':line.diagnosis_date,
#                                 #     'part':line.part.id,
#                                 #     'part_check':line.part_check,
#                                 #     'defective_sno':line.defective_sno,
#                                 #     'price_unit':line.price_unit,
#                                 #     'customer_confirmation': line.customer_confirmation,
#                                 #     'faulty_tag':line.faulty_tag,
#                                 #     'remarks':line.remarks,
#                                 #     'diagnosis_status':line.diagnosis_status,
#                                 #     'possible_delivery_date':line.possible_delivery_date
#                                 #
#                                 # }
#                                 # diagnosis_lines.append((0, 0, vals))
#                    if assign_enginner and not assign_enginner.diagnosis_repair_id:
#                         assign_enginner_line += assign_enginner
#                         vals = {
#                             'symptoms': assign_enginner.symptom_id.id,
#                             'engineer': assign_enginner.engineer_name.id,
#                             'customer_confirmation': 'confirmed' if self.order_id.warranty_status.is_warranty == True else None
#                         }
#                         diagnosis_lines.append((0, 0, vals))
#                 if diagnosis_lines:
#                     get_same_engineer_diagnosis_data = self.env['diagnosis.repair'].sudo().search(
#                         [('order_id', '=', self.order_id.id)])
#                     if get_same_engineer_diagnosis_data:
#                         get_same_engineer_diagnosis_data.write({
#                             'diagnosis_repair_lines_ids':diagnosis_lines,
#                             'repair_status_id':self.order_id.repair_status1.id
#                         })
#                         for assign_engineer in assign_enginner_line:
#                             assign_engineer.diagnosis_repair_id = get_same_engineer_diagnosis_data.id
#                     else:
#                         if not isinstance(engineer,bool):
#                             created_diagnosis = self.env['diagnosis.repair'].create({
#                                 'order_id': self.order_id.id,
#                                 'engineer': None,
#                                 'assign_engineer_id': self.id,
#                                 'contact': self.contact,
#                                 'priority': self.priority,
#                                 'priority_lavel_duration': self.priority_lavel_duration,
#                                 'warranty': self.warranty.id,
#                                 'repair_status_id': self.order_id.repair_status1.id,
#                                 'diagnosis_repair_lines_ids': diagnosis_lines,
#                                 'department_id': self.order_id.departments.id,
#                                 'branch_location_id': self.order_id.branch_name.id
#                             })
#
#                             for assign_engineer, diagnosis_line_id in zip(assign_enginner_line,created_diagnosis.diagnosis_repair_lines_ids):
#                                 assign_engineer.write({
#                                     'diagnosis_repair_id': created_diagnosis.id,
#                                 })
#                                 duplicate_exists = assign_enginner_line.filtered(
#                                     lambda l: l.id != assign_engineer.id
#                                               and l.engineer_id == assign_engineer.engineer_id
#                                               and l.symptom_id == assign_engineer.symptom_id
#                                               and l.diagnosis_repair_line_id
#                                 )
#
#                                 if not duplicate_exists:
#                                     assign_engineer.write({
#                                         'diagnosis_repair_line_id': diagnosis_line_id.id
#                                     })
#                         if isinstance(engineer,bool):
#                             for assign_engineer in assign_enginner_line:
#                                 assign_engineer.diagnosis_repair_id = None
#                 # if deleted_lines:
#                 #     for d_line in deleted_lines:
#                 #         d_line.unlink()
#
#
#
#
#
#
#
#
#             # else:
#         # for rec in self:
#         #     diagnosis_lines = []
#         #     get_engineer = rec.assign_engineer_lines_ids.engineer_name.ids
#         #     for engineer in get_engineer:
#         #         assign_enginner_line = self.env['assign.engineer.lines']
#         #         for assign_enginner in rec.assign_engineer_lines_ids:
#         #             if assign_enginner and not assign_enginner.diagnosis_repair_id and engineer == assign_enginner.engineer_name.id:
#         #                 assign_enginner_line += assign_enginner
#         #                 vals = {
#         #                     'symptoms': assign_enginner.symptom_id.id
#         #                 }
#         #                 diagnosis_lines.append((0, 0, vals))
#         #             elif assign_enginner and assign_enginner.diagnosis_repair_id and engineer == assign_enginner.engineer_name.id:
#         #                 get_diagnosis_line = assign_enginner.diagnosis_repair_id.diagnosis_repair_lines_ids.filtered(
#         #                     lambda x: x.symptoms.id == assign_enginner.symptom_id.id)
#         #                 for line in get_diagnosis_line:
#         #                     if not line.task_status1.transection_type.name.__contains__('Assigned'):
#         #                         raise ValidationError(
#         #                             _("You can not change engineer, because task already in " + line.task_status1.name + " state"))
#         #                     else:
#         #                         line.unlink()
#         #                         assign_enginner_line += assign_enginner
#         #                         vals = {
#         #                             'symptoms': assign_enginner.symptom_id.id
#         #                         }
#         #                         diagnosis_lines.append((0, 0, vals))
#         #         if diagnosis_lines:
#         #             get_same_engineer_diagnosis_data = self.env['diagnosis.repair'].sudo().search(
#         #                 [('engineer', '=', engineer), ('order_id', '=', rec.order_id.id)])
#         #             if get_same_engineer_diagnosis_data:
#         #                 get_same_engineer_diagnosis_data.write({
#         #                     'diagnosis_repair_lines_ids':diagnosis_lines
#         #                 })
#         #                 for assign_engineer in assign_enginner_line:
#         #                     assign_engineer.diagnosis_repair_id = get_same_engineer_diagnosis_data.id
#         #             else:
#         #                 created_diagnosis = self.env['diagnosis.repair'].create({
#         #                     'order_id': rec.order_id.id,
#         #                     'engineer': engineer,
#         #                     'assign_engineer_id': rec.id,
#         #                     'contact': rec.contact,
#         #                     'priority': rec.priority,
#         #                     'priority_lavel_duration': rec.priority_lavel_duration,
#         #                     'warranty': rec.warranty,
#         #                     'repair_status_id': assign_enginner.assign_status2.id,
#         #                     'diagnosis_repair_lines_ids': diagnosis_lines
#         #                 })
#         #                 for assign_engineer in assign_enginner_line:
#         #                     assign_engineer.diagnosis_repair_id = created_diagnosis.id
#         return res
#
#     @api.onchange('assign_engineer_lines_ids')
#     def set_engineer_domain(self):
#         if self.order_id:
#             get_branch = self.order_id.branch_name
#             get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
#             get_related_engineer = self.env['res.users'].sudo().search(
#                 [('branch_id', '=', get_branch.id), ('id', 'in', get_enginners.ids)])
#             return {'domain': {'assign_engineer_lines_ids.engineer_name': [('id', 'in', get_related_engineer.ids)]}}
#
#
#         else:
#             return {'domain': {'assign_engineer_lines_ids.engineer_name': [('id', 'in', False)]}}
#
#     @api.onchange('assign_engineer_lines_ids')
#     def _onchange_assign_engineer_lines_ids(self):
#         """When engineer is selected in any line, assign that engineer to all symptoms"""
#         for rec in self:
#             if rec.assign_engineer_lines_ids:
#                 # Find the first line that has an engineer selected
#                 line_with_engineer = rec.assign_engineer_lines_ids.filtered(lambda l: l.engineer_name)
#                 if line_with_engineer:
#                     engineer_to_assign = line_with_engineer[0].engineer_name
#                     # Assign this engineer to all lines without an engineer
#                     for line in rec.assign_engineer_lines_ids:
#                         if not line.engineer_name:
#                             line.engineer_name = engineer_to_assign
#
#     # @api.onchange('assign_engineer_lines_ids')
#     # def so_repair_status(self):
#     #     for rec in self:
#     #         get_assigned_domain = self.env['repair.status'].sudo().search(
#     #             [('transection_type', '=',
#     #               self.env['transection.type'].sudo().search([('name', 'ilike', 'assigned%')], limit=1).id)])
#     #         if not rec.assign_engineer_lines_ids:
#     #             rec.order_id.repair_status1 = self.env['repair.status'].sudo().search([('transection_type',
#     #                                                                                                 '=', self.env[
#     #                                                                                                     'transection.type'].sudo().search(
#     #                 [('name', '=ilike', 'Pending/In Progress%')], limit=1).id)], limit=1, order="sequence asc").id
#
#
# class AssignEngineerLines(models.Model):
#     _name = "assign.engineer.lines"
#     _description = "Assign Engineer Lines"
#     _rec_name = "engineer_name"
#
#     symptom_id=fields.Many2one('symptoms.type',string="Symptom",domain="[('id','in',compute_symptom_id)]")
#     compute_symptom_id=fields.Many2many('symptoms.type',string="Symptom",compute="_get_default_symptoms")
#     engineer_name = fields.Many2one('res.users', string="Engineer", domain="[('id','in',engineer_name_domain)]")
#     assign_date = fields.Datetime(string='Assign Date', default=fields.Datetime.now)
#     assign_status1 = fields.Selection([('assigned', 'Assigned'), ('pending', 'Pending')], string="Assign Status")
#     assign_status2 = fields.Many2one('repair.status', string="Assign Status",
#                                      domain=lambda self: self._get_assigned_domain(),
#                                      default=lambda self: self.env['repair.status'].search(
#                                          [('repair_status', '=', self.env['transection.type'].sudo().search([('name','ilike','Pending/In Progress%')],limit=1).id)]))
#     assign_for = fields.Selection(
#         [('diagnosis and repair', 'Diagnosis and Repair'), ('quality assurance', 'Quality Assurance'),
#          ('over phone communication', 'Over Phone Communication')], string="Assigned For")
#     # is_qa = fields.Char(string="Is QA?")
#     is_qa1 = fields.Boolean(string="Is QA?", default=False)
#     qa_result = fields.Many2one('repair.status', string="QA Status")
#     qa = fields.Char(string="QA Comment")
#     remarks = fields.Char(string="Remarks")
#     delivery_date = fields.Datetime(string="Engineer Delivery Date", readonly=True)
#
#     engineer_id = fields.Many2one('assign.engineer.details', string="Assign")
#
#     task_count = fields.Integer(string='Task Count', compute='_compute_task_count')
#     engineer_name_domain = fields.Many2many('res.users',
#                                             compute="_compute_engineer_domain",
#                                             readonly=True,
#                                             store=False,
#                                             )
#     possible_delivery_date = fields.Date(string='Possible Diagnosis Date', readonly=True)
#     diagnosis_repair_id=fields.Many2one('diagnosis.repair')
#     diagnosis_status = fields.Selection(
#         [('pending', 'Pending'), ('progress', 'Diagnosis In-Progress'), ('diagnosis_complete', 'Diagnosis Complete'), ('forwarded', 'Forwarded'),
#          ('repair_progress', 'Repair In-Progress'), ('complete', 'Repair Complete'), ('cancel', 'Cancelled'),
#          ('cancel_completed', 'Cancelled or Completed'), ('not_possible', 'Repair Not Possible'), ('product_not_available', 'Product Not Available')],
#         string="Diagnosis Status",readonly=True, tracking=True, compute="get_diagnosis_status")
#     came_eng_diagnosis = fields.Many2one('diagnosis.repair.lines', string="Diagnosis Line")
#     came_eng_qa = fields.Many2one('quality.assurance.details.lines', string="QA Line")
#     diagnosis_repair_line_id = fields.Many2one('diagnosis.repair.lines')
#
#
#     @api.onchange('engineer_name')
#     def onchange_engineer_name(self):
#         rip_stat = self.env['repair.status'].search([('repair_status','=','Assigned')],limit=1)
#         for rec in self:
#             if rec.engineer_name:
#                 rec.engineer_id.repair_status = rip_stat.id
#                 rec.engineer_id.order_id.repair_status1 = rip_stat.id
#
#     @api.depends("engineer_id",'engineer_name')
#     def get_diagnosis_status(self):
#         for rec in self:
#             rec.diagnosis_status = False
#             rep_stat = rec.engineer_id.order_id.get_repair_status_info('qa return')[0]
#             if rec.diagnosis_repair_id:
#                 diagnosis_lines = self.env['diagnosis.repair.lines'].search([('id','=',rec.diagnosis_repair_line_id.id)])
#                 for line in diagnosis_lines:
#                     if rec.symptom_id == line.symptoms and rec.engineer_name == line.engineer:
#                         rec.diagnosis_status=line.diagnosis_status
#                         # if line.diagnosis_status == 'pending':
#                         #     rec.diagnosis_status = 'pending'
#                         # elif line.diagnosis_status == 'progress':
#                         #     rec.diagnosis_status = 'progress'
#                         # elif line.diagnosis_status == 'complete':
#                         #     rec.diagnosis_status = 'complete'
#                         # elif line.diagnosis_status == 'cancel':
#                         #     rec.diagnosis_status = 'cancel'
#                         rec.possible_delivery_date = line.possible_delivery_date
#             # if rec.qa_result.id and rec.qa_result.id != rep_stat:
#             #     rec.diagnosis_status = False
#             #     rec.possible_delivery_date = False
#
#
#     # @api.onchange('engineer_name')
#     # def check_engineer(self):
#     #     for rec in self:
#     #         get_diagnosis_line=rec.diagnosis_repair_id.diagnosis_repair_lines_ids.filtered(lambda x : x.symptoms.id==rec.symptom_id.id)
#     #         for line in get_diagnosis_line:
#     #             # if not line.task_status1.transection_type.name.__contains__('Assigned'):
#     #             if not line.diagnosis_status.__contains__('pending'):
#     #                 state_label = dict(line._fields['diagnosis_status'].selection).get(line.diagnosis_status)
#     #                 raise ValidationError(_(f"You can not change engineer, because task in {state_label} state"))
#
#     @api.depends('symptom_id')
#     def _get_default_symptoms(self):
#         for rec in self:
#             get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#             get_eng_assign_line_symptoms = rec.engineer_id.assign_engineer_lines_ids.filtered(
#                 lambda x: not x.diagnosis_repair_id).symptom_id.ids
#             get_diagnosis_repair = self.env['diagnosis.repair'].sudo().search(
#                 [('order_id', '=', rec.engineer_id.order_id.id)])
#
#             # FIX: Filter out both 'cancel' AND 'forwarded' statuses for re-assignment
#             get_diagnosis_line_symptoms = get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(
#                 lambda x: x.diagnosis_status not in ('cancel', 'forwarded')).symptoms.ids  # ✅ ADDED 'forwarded'
#
#             actual_ids = []
#             for diagnosis_symp in get_diagnosis_line_symptoms:
#                 if diagnosis_symp in get_so_symptoms:
#                     get_so_symptoms.remove(diagnosis_symp)
#             for eng_line_symp in get_eng_assign_line_symptoms:
#                 if eng_line_symp in get_so_symptoms:
#                     get_so_symptoms.remove(eng_line_symp)
#             rec.compute_symptom_id = get_so_symptoms
#
#     # @api.depends('symptom_id')
#     # def _get_default_symptoms(self):
#     #     for rec in self:
#     #         get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#     #         get_eng_assign_line_symptoms = rec.engineer_id.assign_engineer_lines_ids.filtered(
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
#     #         rec.compute_symptom_id=get_so_symptoms
#
#     @api.onchange('symptom_id')
#     def set_symptom_domain(self):
#         for rec in self:
#             get_so_symptoms = rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#             get_eng_assign_line_symptoms = rec.engineer_id.assign_engineer_lines_ids.filtered(
#                 lambda x: not x.diagnosis_repair_id).symptom_id.ids
#             get_diagnosis_repair = self.env['diagnosis.repair'].sudo().search(
#                 [('order_id', '=', rec.engineer_id.order_id.id)])
#
#             # FIX: Filter out both 'cancel' AND 'forwarded' statuses
#             get_diagnosis_line_symptoms = get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(
#                 lambda x: x.diagnosis_status not in ('cancel', 'forwarded')).symptoms.ids  # ✅ ADDED 'forwarded'
#
#             actual_ids = []
#             for diagnosis_symp in get_diagnosis_line_symptoms:
#                 if diagnosis_symp in get_so_symptoms:
#                     get_so_symptoms.remove(diagnosis_symp)
#             for eng_line_symp in get_eng_assign_line_symptoms:
#                 if eng_line_symp in get_so_symptoms:
#                     get_so_symptoms.remove(eng_line_symp)
#             if get_so_symptoms:
#                 domain = {'domain': {'symptom_id': [('id', 'in', get_so_symptoms)]}}
#             else:
#                 domain = {'domain': {'symptom_id': [('id', '=', 0)]}}
#             return domain
#
#     # @api.onchange('symptom_id')
#     # def set_symptom_domain(self):
#     #     for rec in self:
#     #         get_so_symptoms=rec.engineer_id.order_id.symptoms_lines_ids.symptoms.ids
#     #         get_eng_assign_line_symptoms=rec.engineer_id.assign_engineer_lines_ids.filtered(lambda x:not x.diagnosis_repair_id).symptom_id.ids
#     #         get_diagnosis_repair=self.env['diagnosis.repair'].sudo().search([('order_id','=',rec.engineer_id.order_id.id)])
#     #         get_diagnosis_line_symptoms=get_diagnosis_repair.diagnosis_repair_lines_ids.filtered(lambda x:x.diagnosis_status!='cancel').symptoms.ids
#     #         actual_ids=[]
#     #         for diagnosis_symp in get_diagnosis_line_symptoms:
#     #             if diagnosis_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(diagnosis_symp)
#     #         for eng_line_symp in get_eng_assign_line_symptoms:
#     #             if eng_line_symp in get_so_symptoms:
#     #                 get_so_symptoms.remove(eng_line_symp)
#     #         if get_so_symptoms:
#     #             domain= {'domain':{'symptom_id':[('id','in',get_so_symptoms)]}}
#     #         else:
#     #             domain={'domain':{'symptom_id':[('id','=',0)]}}
#     #         return domain
#
#     def create(self, vals):
#         res = super(AssignEngineerLines, self).create(vals)
#
#         # res.engineer_id.order_id.engr_count += 1
#         for rec in res:
#             if rec.remarks:
#                 if not self.env['remarks.history'].search([('order_id', '=', rec.engineer_id.order_id.id)]).id:
#                     remark1 = self.env['remarks.history'].create({'order_id': rec.engineer_id.order_id.id})
#                 else:
#                     remark1 = self.env['remarks.history'].search([('order_id', '=', rec.engineer_id.order_id.id)])
#                 self.env['remarks.lines'].create({'remark_id': remark1.id, 'remarks': rec.remarks,
#                                                   'remarked_by': self.env.user.id,
#                                                   'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
#                                                   'remarked_place': 'Assigning Engineer'})
#
#
#             # diagnosis_lines=[]
#             # for symptoms_line in rec.engineer_id.order_id.symptoms_lines_ids:
#             #     vals={
#             #         'symptoms':symptoms_line.symptoms.id
#             #     }
#             #     diagnosis_lines.append((0,0,vals))
#             # get_engineer=rec.engineer_id.assign_engineer_lines_ids.engineer_name.ids
#             # for engineer in get_engineer:
#             #     for assign_enginner in rec.engineer_id.assign_engineer_lines_ids:
#             #         if assign_enginner and engineer==assign_enginner.id:
#             #             vals = {
#             #                 'symptoms': assign_enginner.symptom_id.id
#             #             }
#             #             diagnosis_lines.append((0, 0, vals))
#             #     self.env['diagnosis.repair'].create({
#             #          'order_id': rec.engineer_id.order_id.id,
#             #          'engineer': rec.engineer_name.id,
#             #          'x': rec.id,
#             #          'assign_engineer_line_id': rec.id,
#             #          'contact': rec.engineer_id.contact,
#             #          'priority': rec.engineer_id.priority,
#             #          'priority_lavel_duration': rec.engineer_id.priority_lavel_duration,
#             #          'warranty': rec.engineer_id.warranty,
#             #          'repair_status_id': rec.assign_status2.id,
#             #         'diagnosis_repair_lines_ids':diagnosis_lines
#             #     })
#             if rec.engineer_id.order_id.repair_status1.sequence < rec.assign_status2.sequence:
#                 rec.engineer_id.order_id.repair_status1=rec.assign_status2.id
#             # self.env['repair.status.log'].create({
#             #     'service_id': rec.engineer_id.order_id.id,
#             #     'repair_status_id': rec.assign_status2.id,
#             #     'department_id': None
#             # })
#             # if rec.assign_for == 'quality assurance':
#             #     rec.engineer_id.order_id.qa = True
#             #     rec.engineer_id.order_id.repair_status1=self.env['repair.status'].sudo().search([('transection_type', '=',
#             #                                                                                     self.env[
#             #                                                                                         'transection.type'].sudo().search(
#             #                                                                                         [('name', '=ilike',
#             #                                                                                           'Ready For QC%')],
#             #                                                                                         limit=1).id)],
#             #                                                                                   limit=1,
#             #                                                                                   order="sequence asc").id
#             #     self.env['repair.status.log'].create({
#             #         'service_id': rec.engineer_id.order_id.id,
#             #         'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#             #         'department_id': None
#             #     })
#             #
#             # if rec.assign_for == 'diagnosis and repair':
#             #     rec.engineer_id.order_id.repair_status1 =self.env['repair.status'].sudo().search([('transection_type', '=',
#             #                                                                                     self.env[
#             #                                                                                         'transection.type'].sudo().search(
#             #                                                                                         [('name', '=ilike',
#             #                                                                                           'Under Diagnosis%')],
#             #                                                                                         limit=1).id)],
#             #                                                                                   limit=1,
#             #                                                                                   order="sequence asc").id
#             #     self.env['diagnosis.repair'].create(
#             #         {'order_id': rec.engineer_id.order_id.id, 'engineer': rec.engineer_name.id, 'x': rec.id,
#             #          'assign_engineer_line_id': rec.id,
#             #          'contact': rec.engineer_id.contact, 'priority': rec.engineer_id.priority,
#             #          'priority_lavel_duration': rec.engineer_id.priority_lavel_duration,
#             #          'warranty': rec.engineer_id.warranty, 'repair_status':rec.engineer_id.order_id.repair_status1.id})
#             #     self.env['repair.status.log'].create({
#             #         'service_id': rec.engineer_id.order_id.id,
#             #         'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#             #         'department_id': None
#             #     })
#
#             # Section Create Monitoring Report Data start
#             monitoring_line = rec.env['field.service.monitoring.data'].search(
#                 [('so_number', '=', res.engineer_id.order_id.id)])
#
#             if monitoring_line and rec.assign_for == 'quality assurance':
#                 monitoring_line.assign_by_qa = self.env.user.id
#                 monitoring_line.assign_eng_qa = rec.engineer_name
#                 monitoring_line.assign_date_qa = rec.assign_date
#                 monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0
#
#             elif monitoring_line and rec.assign_for == 'diagnosis and repair':
#                 monitoring_line.assign_by_dr = self.env.user.id
#                 monitoring_line.assign_eng_dr = rec.engineer_name
#                 monitoring_line.assign_date_dr = rec.assign_date
#                 monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0
#
#             elif monitoring_line and rec.assign_for == 'over phone communication':
#                 monitoring_line.assign_by_opc = self.env.user.id
#                 monitoring_line.assign_eng_opc = rec.engineer_name
#                 monitoring_line.assign_date_opc = rec.assign_date
#                 monitoring_line.assign_by_dr_delay = (rec.assign_date - monitoring_line.service_order_date).days or 0
#
#             # Section Create Monitoring Report Data End
#
#             # Section Create Monitoring Report History start
#             if not self.env['field.service.monitoring.report'].search(
#                     [('so_number', '=', res.engineer_id.order_id.id)]).id:
#                 monitoring_report = self.env['field.service.monitoring.report'].create(
#                     {'so_number': res.engineer_id.order_id.id})
#             else:
#                 monitoring_report = self.env['field.service.monitoring.report'].search(
#                     [('so_number', '=', res.engineer_id.order_id.id)])
#
#             self.env['field.service.monitoring.report.lines'].create({'monitoring_report_id': monitoring_report.id,
#                                                                       'so_number': rec.engineer_id.order_id.id,
#                                                                       'assign_by': self.env.user.id,
#                                                                       'assign_for': rec.engineer_name.id,
#                                                                       'assign_date': rec.assign_date,
#                                                                       'assign_status': rec.assign_status2.id,
#                                                                       'qa_status': rec.qa_result.id,
#                                                                       'remarks': rec.remarks,
#                                                                       'delivery_date': rec.delivery_date,
#                                                                       'qa_comment': rec.qa,
#
#                                                                       })
#             # Section Create Monitoring Report History End
#
#             # get_assigned_domain = self.env['repair.status'].sudo().search(
#             #     [('transection_type', '=',
#             #       self.env['transection.type'].sudo().search([('name', 'ilike', 'assigned%')], limit=1).id)])
#             # if rec.engineer_id.assign_engineer_lines_ids:
#             #     if rec.engineer_id.order_id.repair_status1.id == get_assigned_domain.id:
#             #         rec.engineer_id.order_id.repair_status1 = get_assigned_domain.id
#             #         self.env['repair.status.log'].create({
#             #             'service_id': rec.engineer_id.order_id.id,
#             #             'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#             #             'department_id': None
#             #         })
#             #     else:
#             #         rec.engineer_id.order_id.repair_status1 = rec.assign_status2
#             #         self.env['repair.status.log'].create({
#             #             'service_id': rec.engineer_id.order_id.id,
#             #             'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#             #             'department_id': None
#             #         })
#             # else:
#             #     rec.engineer_id.order_id.repair_status1 = self.env['repair.status'].sudo().search([('transection_type',
#             #                                                                                         '=', self.env[
#             #                                                                                             'transection.type'].sudo().search(
#             #         [('name', '=ilike', 'Pending/In Progress%')], limit=1).id)], limit=1, order="sequence asc").id
#             #     self.env['repair.status.log'].create({
#             #         'service_id': rec.engineer_id.order_id.id,
#             #         'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#             #         'department_id': None
#             #     })
#             # if rec.qa_result == rec.engineer_id.order_id.get_repair_status_info('qa return')[0]:
#             #     rec._create_duplicate_line_for_qa_return()
#
#
#         return res
#
#     @api.model
#     def write(self, vals):
#         res = super(AssignEngineerLines, self).write(vals)
#         for rec in self:
#             # Check if qa_result is being set OR already equals target
#             if (
#                     ('qa_result' in vals and
#                      vals['qa_result'] == rec.engineer_id.order_id.get_repair_status_info('qa return')[0])
#                     or rec.qa_result == rec.engineer_id.order_id.get_repair_status_info('qa return')[0]
#             ):
#                 rec._create_duplicate_line_for_qa_return()
#
#             # FIXED: Enhanced engineer assignment logic
#             if 'engineer_name' in vals and vals['engineer_name']:
#                 if not rec.diagnosis_repair_line_id:
#                     if rec.diagnosis_repair_id:
#                         # Create new diagnosis line
#                         new_diag_line = self.env['diagnosis.repair.lines'].create({
#                             'diagnosis_repair': rec.diagnosis_repair_id.id,
#                             'engineer': vals['engineer_name'],
#                             'symptoms': rec.symptom_id.id,
#                             'customer_confirmation': 'confirmed' if rec.engineer_id.order_id.warranty_status.is_warranty == True else None,
#                             'diagnosis_status': 'pending'
#                         })
#                         rec.diagnosis_repair_line_id = new_diag_line.id
#                 # else:
#                 #     # Update existing diagnosis line
#                 #     if rec.diagnosis_repair_line_id.diagnosis_status in ('pending', 'cancel', 'forwarded'):
#                 #         rec.diagnosis_repair_line_id.write({
#                 #             'engineer': vals['engineer_name'],
#                 #             'diagnosis_status': 'pending'  # Reset status
#                 #         })
#
#             # if 'engineer_name' in vals and vals['engineer_name'] and not rec.diagnosis_repair_line_id:
#             #     if rec.diagnosis_repair_id:
#             #         # Create new diagnosis line
#             #         new_diag_line = self.env['diagnosis.repair.lines'].create({
#             #             'diagnosis_repair': rec.diagnosis_repair_id.id,
#             #             'engineer': vals['engineer_name'],
#             #             'symptoms': rec.symptom_id.id,
#             #             'customer_confirmation': 'confirmed'
#             #         })
#             #         rec.diagnosis_repair_line_id = new_diag_line.id
#
#
#         monitoring_line = self.env['field.service.monitoring.data'].search(
#             [('so_number', '=', self.engineer_id.order_id.id)])
#
#         # if monitoring_line:
#         if 'remarks' in vals.keys() and monitoring_line and monitoring_line.remarks != vals['remarks']:
#             monitoring_line.remarks = vals['remarks']
#         # elif 'engineer_name' in vals.keys() and monitoring_line.assign_f != vals['engineer_name']:
#         #     monitoring_line.assign_f = vals['engineer_name']
#         elif 'assign_status2' in vals.keys() and monitoring_line and monitoring_line.assign_status != vals['assign_status2']:
#             monitoring_line.assign_status = vals['assign_status2']
#         elif 'assign_date' in vals.keys() and monitoring_line and monitoring_line.assign_date != vals['assign_date']:
#             monitoring_line.assign_date = vals['assign_date']
#         elif 'assign_for' in vals.keys() and monitoring_line and monitoring_line.assign_f != vals['assign_for']:
#             monitoring_line.assign_f = vals['assign_for']
#         elif 'engineer_name' in vals.keys() and monitoring_line and monitoring_line.assign_eng_qa != vals[
#             'engineer_name']:
#             monitoring_line.assign_eng_qa = vals['engineer_name']
#         elif 'assign_date' in vals.keys() and monitoring_line and monitoring_line.assign_date_qa != vals[
#             'assign_date']:
#             monitoring_line.assign_date_qa = vals['assign_date']
#
#         try:
#             if vals['remarks']:
#                 remarks = self.env['remarks.history'].search([('order_id', '=', self.engineer_id.order_id.id)])
#                 if not remarks.id:
#                     remark1 = self.env['remarks.history'].create({'order_id': self.engineer_id.order_id.id})
#                     self.env['remarks.lines'].create({'remark_id': remark1.id,
#                                                       'remarks': self.remarks
#                                                       })
#                 else:
#                     value = []
#                     vals = (0, 0, {
#                         'remarks': self.remarks,
#                         'remark_id': remarks.id,
#                         'remarked_by': self.env.user.id,
#                         'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
#                         'remarked_place': 'Assigning Engineer',
#                     })
#                     value.append(vals)
#                     remarks.remarks_lines_ids = value
#
#                 return res
#
#         except:
#             return res
#
#         return res
#
#
#     # @api.onchange('assign_status2')
#     # def so_repair_status(self):
#     #     for rec in self:
#     #         get_assigned_domain = self.env['repair.status'].sudo().search(
#     #             [('transection_type', '=', self.env['transection.type'].sudo().search([('name','ilike','assigned%')],limit=1).id)])
#     #         if rec.engineer_id.assign_engineer_lines_ids:
#     #             if rec.engineer_id.order_id.repair_status1.id == get_assigned_domain.id:
#     #                 rec.engineer_id.order_id.repair_status1 = get_assigned_domain.id
#     #                 self.env['repair.status.log'].create({
#     #                     'service_id': rec.engineer_id.order_id.id,
#     #                     'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#     #                     'department_id': None
#     #                 })
#     #             else:
#     #                 rec.engineer_id.order_id.repair_status1 = rec.assign_status2
#     #                 self.env['repair.status.log'].create({
#     #                     'service_id': rec.engineer_id.order_id.id,
#     #                     'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#     #                     'department_id': None
#     #                 })
#     #         else:
#     #             rec.engineer_id.order_id.repair_status1= self.env['repair.status'].sudo().search([('transection_type','=',self.env['transection.type'].sudo().search([('name','=ilike','Pending/In Progress%')],limit=1).id)],limit=1,order="sequence asc").id
#     #             self.env['repair.status.log'].create({
#     #                 'service_id': rec.engineer_id.order_id.id,
#     #                 'repair_status_id': rec.engineer_id.order_id.repair_status1.id,
#     #                 'department_id': None
#     #             })
#
#     #
#     def _create_duplicate_line_for_qa_return(self):
#         """Helper to duplicate current record with specific modifications."""
#         self.ensure_one()
#
#         # Check if a duplicate already exists for the same symptom
#         duplicate_exists = self.search([
#             ('symptom_id', '=', self.symptom_id.id),
#             ('engineer_id', '=', self.engineer_id.id),
#             ('is_qa1', '=', False),
#             ('qa_result', '=', False),
#             ('diagnosis_repair_line_id', '=', False),
#         ], limit=1)
#
#         if not duplicate_exists:
#             self.copy({
#                 'engineer_name': False,
#                 'is_qa1': False,
#                 'qa_result': False,
#                 'possible_delivery_date': False,
#                 'delivery_date': False,
#                 'diagnosis_repair_line_id': False
#             })
#
#     def _get_assigned_domain(self):
#         transection_type=self.env['transection.type'].sudo().search([('name','=ilike','Assigned%')]).id
#         get_assigned_domain = self.env['repair.status'].sudo().search([('transection_type', '=', transection_type)])
#         domain = [('id', 'in', get_assigned_domain.ids)]
#         return domain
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
#         # if self.env.user.has_group('usl_service_erp.group_service_manager', raise_if_not_found=False):
#             if self.engineer_id.order_id:
#                 get_branch = self.engineer_id.order_id.branch_name
#                 get_enginners = self.env.ref("usl_service_erp.group_service_engineer").users
#                 get_related_engineer = self.env['res.users'].sudo().search(
#                     [('branch_id', '=', get_branch.id), ('id', 'in', get_enginners.ids)])
#                 self.engineer_name_domain = get_related_engineer
#             else:
#                 self.engineer_name_domain = None
#         else:
#             raise ValidationError("You don't have the authority for this particular action!")
#
#     def _compute_task_count(self):
#         for rec in self:
#             task_count = self.env['diagnosis.repair'].search_count([('engineer', '=', rec.engineer_name.id)])
#             rec.task_count = task_count
#
#     def name_get(self):
#         list = []
#         for rec in self:
#             name = str(rec.engineer_name.name) + ' ' + str(rec.task_count)
#             list.append((rec.id, name))
#         return list
#
#     # def unlink(self):
#     #     get_assigned_domain = self.env['repair.status'].sudo().search(
#     #         [('transection_type', '=', self.env['transection.type'].sudo().search([('name','ilike','assigned%')],limit=1).id)])
#     #     get_diagnosis_repair=self.env['diagnosis.repair'].sudo().search([('assign_engineer_line_id','=',self.id)])
#     #     if get_diagnosis_repair:
#     #         if get_diagnosis_repair.repair_status_id.id==get_assigned_domain.id:
#     #             get_diagnosis_repair.unlink()
#     #         else:
#     #             raise ValidationError("You can not delete this line because this is not in assigned stage")
#     #     return super(AssignEngineerLines, self).unlink()
#
