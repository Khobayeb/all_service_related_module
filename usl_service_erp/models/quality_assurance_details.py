
import datetime
from email.policy import default

from odoo import api, fields, models, _
from datetime import date
from .diagnosis_repair import DiagnosisRepair, DiagnosisRepairLines
from odoo.exceptions import ValidationError, UserError


class QualityAssurance(models.Model):
    _inherit = "field.service"

    #qc_line_ids = fields.One2many('quality.assurance.lines', 'qa_id', string='QC Check List')
    qa_result = fields.Float(string="QA Result")
    # qa_check_list_id = fields.Many2one('quality.list', string='QC Category')
    repair_and_diagnosis_id = fields.Many2one('diagnosis.repair', string="Repair and diagonis")
    qa_details_ids = fields.One2many(
        'quality.assurance.details',
        'so_id',
        store=True,
        string='QA Details',
        readonly=False,
    )

    # NOTE:
    # The original implementation pointed both `repair_details_ids` and
    # `item_consumption_ids` to models that are never populated by the
    # current QA flow. The Ready For QC logic in `serviceOrder.py` creates
    # records on:
    #   - `diagnosis.details.history`      → Repair details per diagnosis line
    #   - `consumption.details.history`    → Item consumption per SO
    # Those models are attached to the QA record, and (via new related
    # fields `so_id`) to the service order.  We therefore rewire the
    # One2many fields here to those history models so the QA view for
    # `field.service` actually shows the real data.
    repair_details_ids = fields.One2many(
        'diagnosis.details.history',
        'so_id',
        string='Repair Details',
        readonly=False,
    )

    # qa_details_ids = fields.One2many('quality.assurance.details', 'so_id', store=True, string='QA Details',
    #                                  readonly=False)
    # repair_details_ids = fields.One2many('quality.assurance.details', 'so_id', store=True, string='Repair Details',
    #                                      readonly=False)
    qa_history_ids = fields.One2many('quality.assurance.history', 'order_id', string='QA History',
                                     readonly=False)
    qa = fields.Boolean(string="QA")
    qa_check = fields.Boolean(default=False)
    assigned_engineer = fields.Many2many('res.users', 'user_id', string="Assigned Engineer")
    current_engineer = fields.Many2one('res.users', string="Current Engineer", compute='_get_current_engineer')
    qa_flag1 = fields.Boolean(string="QA Flag")
    qa_flag2 = fields.Boolean(string="QA Flag2",compute='get_qa_flag')
    qa_engr_count = fields.Integer(string='Qa Engineer Count')
    pickup_man_count = fields.Integer(compute='compute_pickup_man_count')
    delivery_man_count = fields.Integer(compute='compute_delivery_man_count')
    pickup_count = fields.Integer(compute='compute_pickup_count')
    show_confirm_pickup = fields.Boolean(default=False)
    csat_count = fields.Integer(compute='compute_csat_count')

    item_consumption_ids = fields.One2many(
        'consumption.details.history',
        'so_id',
        string='Item Consumptions',
        readonly=False,
    )
    # item_consumption_ids= fields.One2many('item.consumption','order_id',string='Item Consumptions')
    #qa_remarks = fields.Html(string='Remark', tracking=True)

    onsite_engr_count = fields.Integer(compute='compute_onsite_engr_count')
    onsite_engr_task_count = fields.Integer(compute='_compute_onsite_engr_task_count')
    csat_count_display = fields.Char(compute='_compute_csat_count_display', string="CSAT")
    requires_csat = fields.Boolean()

    qa_count = fields.Integer(string='Task Count', compute='_compute_qa_count')

    def _compute_qa_count(self):
        for rec in self:
            count = 0
            count = self.env['quality.assurance'].search_count(
                [('order_id', '=', rec.id)])
            rec.qa_count = count

    def _compute_csat_count_display(self):
        for record in self:
            record.csat_count_display = f"{record.csat_count} record(s)"

    def compute_csat_count(self):
        for record in self:
            count = record.env['survey.user_input'].search_count([
                ('so_id', '=', record.id),
            ])
            record.csat_count = count
            if count > 0:
                record.requires_csat = False
            else:
                record.requires_csat = True

    def compute_onsite_engr_count(self):
        onsite_count = 0
        for record in self:
            onsite_count = self.env['onsite.engr.assign.line'].search_count([
                ('so_id', '=', self.id)
            ])
            record.onsite_engr_count = onsite_count
    def _compute_onsite_engr_task_count(self):
        task_count = 0
        for record in self:
            task_count = self.env['onsite.engr.board'].search_count([
                ('service_order', '=', self.id)
            ])
            record.onsite_engr_task_count = task_count
    from_logistic = fields.Boolean(compute='compute_from_logistic')

    @api.depends('service_type')
    def compute_from_logistic(self):
        self.from_logistic = False
        if self.env.context.get("logistic") and self.env.context.get("logistic") == True:
            self.from_logistic = True

    def compute_pickup_count(self):
        count = 0
        for record in self:
            count = self.env['pickup.delivery.board'].search_count([
                ('service_order', '=', self.id),
            ])
        record.pickup_count = count

    def confirm_pickup(self):
        delivery = self.env['pickup.delivery.board'].search([('service_order', '=', self.id),('job_type', '=', 'delivery')],limit=1)
        delivery.show_validate_pick = True
        self.show_confirm_pickup = False

    def compute_pickup_man_count(self):
        pickup_count = 0
        for record in self:
            pickup_count = self.env['assign.pickup.man.line'].search_count([
                ('so_id', '=', self.id),
                ('assign_for', '=', 'pickup')
            ])
        record.pickup_man_count = pickup_count

    def compute_delivery_man_count(self):
        delivery_count = 0
        for record in self:
            delivery_count = self.env['assign.pickup.man.line'].search_count([
                ('so_id', '=', self.id),
                ('assign_for', '=', 'delivery')
            ])
        record.delivery_man_count = delivery_count


    def get_qa_flag(self):
        if 'default_qa_flag1' in self.env.context.keys() and self.env.context.get(
                'default_qa_flag1') == True:
            self.qa_flag2 = True

        else:
            self.qa_flag2 = False

    def _get_current_engineer(self):
        for rec in self.assigned_engineer:
            if self.env.user.id == rec.id:
                self.current_engineer = rec.id
                break
            else:
                None

    def quality_aasurance_smart_button(self):
        tree_id = self.env.ref("usl_service_erp.view_service_order_quality_tree")
        form_id = self.env.ref("usl_service_erp.view_service_order_quality_form")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Quality Assurance',
            'res_model': 'field.service',
            'view_mode': 'list,form',
            'domain': [('id', '=', self.id)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {},
            'target': 'current',
        }

    def action_qa_assign(self):
        get_engineers = self.env.ref("usl_service_erp.group_QA_engineer").users
        get_managers = self.env.ref("usl_service_erp.group_QA_manager").users

        common_users = get_engineers & get_managers
        if self.env.user.id in common_users.ids:
            qa = self.env['quality.assurance'].sudo().search(
                [('order_id', '=', self.id), ('qa_completion', '=', False)],
                order="id desc",
                limit=1
            )
            qa.action_qa_assign()
            self.qa=True
            qa.repair_status_id = self.get_repair_status_info('qa assigned')[0]
        else:
            raise ValidationError("You don't have permission to assign your self as a QA Engineer")

    def assign_qa(self):
        engnr = self.env['assign.engineer.details'].search([('order_id', '=', self.id)])
        val_list = []
        vals = (0, 0, {
            'engineer_name': self.env.user.id,
            'assign_for': 'quality assurance'
        })
        val_list.append(vals)
        engnr.assign_engineer_lines_ids = val_list
        self.qa = True
        return self.qa

    def action_qa_assign_cancel(self):
        return self._quality_assurance_view_render()
    def not_assign_qa(self):
        return self._quality_assurance_view_render()

    def view_qa_engineer_assign(self):
        res_id = False
        domain = []
        context = {}

        # Fix search on Many2many service_order_id (use 'in')
        picking = self.env['stock.picking'].search([
            ('service_order_id', 'in', [self.id]),
            ('qa_transfer', '=', True)
        ])

        if (picking and picking[0].state == 'done') or self.get_repair_status_info('qa assigned')[0]:
            form_id = self.env.ref("usl_service_erp.view_assign_qa_engineer_form")

            qa_id = self.env['quality.assurance'].sudo().search([
                ('order_id', '=', self.id),
                ('repair_status_id', '=', self.repair_status1.id),
                ('qa_completion', '=', False)
            ])

            exist_qa_ids = self.env['assign.qa.engineer'].search([('order_id', '=', self.id)])
            prepare_assign_engineer_line = []

            if not exist_qa_ids or (self.reopen_state == 'reopen' and self.repair_status1.repair_status == 'Ready For QC'):
                diagnosis_repair_line_ids = self.env['diagnosis.repair.lines'].search([
                    ('diagnosis_repair.order_id', '=', self.id)
                ])
                default_diagnosis_repair_id = diagnosis_repair_line_ids[
                    0].diagnosis_repair.id if diagnosis_repair_line_ids else False

                vals = (0, 0, {
                    'diagnosis_repair_id': default_diagnosis_repair_id,
                    'order_id': self.id
                })
                prepare_assign_engineer_line.append(vals)

                context = {
                    'default_order_id': self.id,
                    'default_diagnosis_repair_id': default_diagnosis_repair_id,
                    'default_assign_qa_engineer_lines_ids': prepare_assign_engineer_line
                }

            else:
                if len(exist_qa_ids) == 1:
                    res_id = exist_qa_ids.id
                    domain = [('id', 'in', exist_qa_ids.ids)]
                else:
                    # If multiple records exist → open list view
                    return {
                        'type': 'ir.actions.act_window',
                        'name': 'Assign QA Engineers',
                        'view_mode': 'list,form',
                        'res_model': 'assign.qa.engineer',
                        'domain': [('id', 'in', exist_qa_ids.ids)],
                        'target': 'current'
                    }

            return {
                'type': 'ir.actions.act_window',
                'name': 'Assign QA Engineer',
                'view_type': 'form',
                'res_model': 'assign.qa.engineer',
                'res_id': res_id,
                'domain': domain,
                'views': [(form_id.id, 'form')],
                'context': context,
                'target': 'current'
            }

        else:
            raise ValidationError("QA is not transferred or received")




    def view_pickup_delivery_board(self):
        tree_id = self.env.ref("usl_service_erp.pickup_delivery_board_tree_view")
        form_id = self.env.ref("usl_service_erp.pickup_delivery_board_form_view")
        return {
            'type': 'ir.actions.act_window',
            'name': 'Pickup & Delivery',
            'res_model': 'pickup.delivery.board',
            'domain': [('service_order', '=', self.id)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {'group_by': 'job_type'},
            'target': 'current',
        }

    def action_start_survey(self):
        if self.departments:
            survey = self.env['survey.survey'].search([
                ('for_spec_dept', '=', True),
                ('department_id', '=', self.departments.id)
            ], limit=1)

            if not survey:
                survey = self.env['survey.survey'].search([
                    ('for_spec_dept', '=', False)
                ], limit=1)

            if not survey:
                raise ValidationError("CSAT survey configuration not found!")

        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        survey_url = f"{base_url}/survey/start/{survey.access_token}?so_id={self.id}"

        return {
            'type': 'ir.actions.act_url',
            'url': survey_url,
            'target': 'new',
        }

    def view_csat(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'CSAT',
            'view_mode': 'list,form',
            'res_model': 'survey.user_input',
            'domain': [('so_id', '=', self.id)],
            'context': {},
            'target': 'current',
        }

    def view_pickup_man_assign(self):
        form_id = self.env.ref("usl_service_erp.view_assign_pickup_man_form")
        pickup_man_assign = self.env['assign.pickup.man'].search([('service_order', '=', self.id),('assign_for', '=', 'pickup')])

        # If multiple records found, show list view instead of form
        if len(pickup_man_assign) > 1:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Assign Pickup Man',
                'view_type': 'form',
                'res_model': 'assign.pickup.man',
                'domain': [('service_order', '=', self.id), ('assign_for', '=', 'pickup')],
                'views': [(form_id.id, 'form')],
                'context': {
                    'default_service_order': self.id,
                    'default_assign_for': 'pickup',
                },
                'target': 'current',
            }

        # If single record found, show form view
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Pickup Man',
            'view_type': 'form',
            'res_model': 'assign.pickup.man',
            'res_id': pickup_man_assign.id if pickup_man_assign else False,
            'domain': [],
            'views': [(form_id.id, 'form')],
            'context': {
                'default_service_order': self.id,
                'default_assign_for': 'pickup',
            },
            'target': 'current',
        }

    def view_delivery_man_assign(self):
        ready_to_deliver_status = self.env['repair.status'].search([
            ('repair_status', '=ilike', 'Ready To Deliver%'),
            ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Ready To Deliver%')], limit=1).id)
        ], limit=1)
        if self.repair_status1.id != ready_to_deliver_status.id:
            raise ValidationError(f"{self.order_no} is not Ready To Deliver Yet!")
        form_id = self.env.ref("usl_service_erp.view_assign_pickup_man_form")
        pickup_man_assign = self.env['assign.pickup.man'].search(
            [('service_order', '=', self.id), ('assign_for', '=', 'delivery')])

        # If multiple records found, show list view instead of form
        if len(pickup_man_assign) > 1:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Assign Delivery Man',
                'view_type': 'form',
                'res_model': 'assign.pickup.man',
                'domain': [('service_order', '=', self.id), ('assign_for', '=', 'delivery')],
                'views': [(form_id.id, 'form')],
                'context': {
                    'default_service_order': self.id,
                    'default_assign_for': 'delivery',
                },
                'target': 'current',
            }

        # If single record found, show form view
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Delivery Man',
            'view_type': 'form',
            'res_model': 'assign.pickup.man',
            'res_id': pickup_man_assign.id if pickup_man_assign else False,
            'domain': [],
            'views': [(form_id.id, 'form')],
            'context': {
                'default_service_order': self.id,
                'default_assign_for': 'delivery',
            },
            'target': 'current',
        }

    def view_onsite_engr_assign(self):
        form_id = self.env.ref("usl_service_erp.view_onsite_engr_assign_form")
        onsite_engr_assign = self.env['onsite.engr.assign'].search([('service_order', '=', self.id),('assign_for', '=', 'pickup')])

        # If multiple records found, show list view instead of form
        if len(onsite_engr_assign) > 1:
            return {
                'type': 'ir.actions.act_window',
                'name': 'Assign Onsite Engr',
                'view_type': 'form',
                'res_model': 'onsite.engr.assign',
                'domain': [('service_order', '=', self.id), ('assign_for', '=', 'pickup')],
                'views': [(form_id.id, 'form')],
                'context': {
                    'default_service_order': self.id
                },
                'target': 'current',
            }

        # If single record found, show form view
        return {
            'type': 'ir.actions.act_window',
            'name': 'Assign Onsite Engr',
            'view_type': 'form',
            'res_model': 'onsite.engr.assign',
            'res_id': onsite_engr_assign.id if onsite_engr_assign else False,
            'domain': [],
            'views': [(form_id.id, 'form')],
            'context': {
                'default_service_order': self.id
            },
            'target': 'current',
        }

    def view_onsite_engr_task(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Onsite Engineer Tasks',
            'res_model': 'onsite.engr.board',  # Your model name
            'view_mode': 'list,form',
            'domain': [('service_order', '=', self.id)],  # Filter by this service order
            'context': {
                'default_service_order': self.id,
            },
            'target': 'current',
        }
    def _quality_assurance_view_render(self):
        tree_id = self.env.ref("usl_service_erp.view_service_order_quality_tree")
        form_id = self.env.ref("usl_service_erp.view_service_order_quality_form")
        user = self.env['res.users'].browse(self._context.get('uid'))
        status_ids = self.get_repair_status_info('ready for qc', 'qa assigned', 'under qc', 'qa return',
                                                 'ready to deliver')
        if user.has_group('usl_service_erp.group_service_engineer'):
            return {
                'type': 'ir.actions.act_window',
                'name': 'Quality Assurance',
                'view_type': 'form',
                # 'view_mode': 'list,form',
                'res_model': 'field.service',
                'domain': [

                    ('repair_status1.id', 'in', status_ids),
                    #('repair_status1', '=', 'Under QC'),
                    ('branch_name', '=', self.env['res.users'].browse(self._context.get('uid')).branch_id.id)],
                'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
                'context': {'default_qa_flag1': True},
                'target': 'current'
            }
        else:
            assign_engineer_lines = self.env['assign.engineer.lines'].search([

                ('engineer_name', '=', self.env['res.users'].browse(self._context.get('uid')).id),
                # ('assign_for', '=', 'quality assurance'),
            ])
            so_list_for_assigned_qa = []
            for i in assign_engineer_lines:
                so_list_for_assigned_qa.append(i.engineer_id.order_id.id)

            return {
                'type': 'ir.actions.act_window',
                'name': 'Quality Assurance',
                'view_type': 'form',
                'view_mode': 'list,form',
                'res_model': 'field.service',
                'domain': [

                    # ('repair_status1', '=', 'Ready For QC'),
                    # ('repair_status1', '=', 'Under QC'),
                    ('repair_status1.id', 'in', status_ids),
                    ('id', 'in', so_list_for_assigned_qa),
                    ('branch_name', '=', self.env['res.users'].browse(self._context.get('uid')).branch_id.id)],
                'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
                'target': 'current',
            }

class QAHistory(models.Model):
    _name = 'quality.assurance.history'

    repair_status = fields.Many2one('repair.status', string="SO Repair Status", ondelete='cascade')
    qa_status = fields.Many2one('repair.status', string="QA Status",
                                ondelete='cascade')
    qa_remarks = fields.Char(string="Remarks(QA)")
    qa_comments = fields.Char(string="Comments")
    qa_date = fields.Datetime(string='QA Date')
    order_id = fields.Many2one('field.service', string='Service Order', ondelete='cascade')
    qa_delivery_date = fields.Datetime(string='QA Delivery Date')
    create_date = fields.Datetime(string='Create Date')
    created_by = fields.Many2one('res.users', string='Created BY')
    rep_seq = fields.Char(string='Token')


class QualityAssuranceDetails(models.Model):
    _name = "quality.assurance.details"
    _description = "Quality Assurance Details"
    order_id = fields.Char(string="Order No")
    product_id = fields.Many2one('product.product', readonly=False, string="Part")
    warranty_status = fields.Many2one('warranty.status', readonly=False)
    symptoms = fields.Char(string="Symptoms")
    problem = fields.Many2one('symptoms.lines', readonly=False)
    diagnosis_date = fields.Date(string="Diagnosis Date")
    order_date = fields.Date(string="Order Date")
    service_charge = fields.Integer(string="Service Charge")
    total_amount = fields.Integer(string="Total Amount")
    customer_confirmaation = fields.Char(string="Cost")
    qa_status = fields.Many2one('repair.status', string="QA Status", domain=lambda self: self._get_repair_status(),
                                readonly='make_field_readonly',
                                ondelete='cascade')
    remarks = fields.Char(string='remarks')
    task_status = fields.Many2one('repair.status', string="Task Status", ondelete='cascade')
    qa_comments = fields.Char(string="QA Comments")
    qa_result = fields.Float(string="QA Result (%)")
    learner_id = fields.Char(string="Learner_id")
    rep_seq = fields.Char(string='Token')
    diagnosis_repair_id = fields.Many2one('diagnosis.repair', string="Diagnosis && Repair", ondelete='cascade')
    diagnosis_repair_lines_id = fields.Many2one('diagnosis.repair.lines', string="Diagnosis && Repair Lines",
                                                ondelete='cascade')
    engineer = fields.Many2one('res.users', string="Engineer", ondelete='cascade', related='diagnosis_repair_id.engineer', store=True)
    so_id = fields.Many2one('field.service', string='SO', ondelete='cascade')
    approval = fields.Boolean(string="Approval")
    qa_remarks = fields.Char(string="Remarks(QA)")
    qa_delivery_date = fields.Datetime(string='QA Delivery Date')
    qa_date = fields.Datetime(string='QA Date')
    create_date = fields.Datetime(string='Create Date')
    qa_flag = fields.Boolean(default=False)

    # def _make_field_readonly(self):
    #     print(">>>>>>>>>",self.qa_status)
    #     if self.qa_status == "Under QC":
    #         print(self.qa_status)
    #         return True
    @api.onchange('qa_status')
    def _onchange_qa_status(self):
        self.task_status = self.qa_status

    def _get_repair_status(self):
        get_repair_status = self.env['repair.status'].sudo().search(
            ['|',
             ('repair_status', '=', 'Ready To Deliver'),
             ('repair_status', '=', 'QA Return')])
        domain = [('id', 'in', get_repair_status.ids)]
        return domain

    def write(self, val):
        qa_status = self.env['repair.status'].search([('id', '=', val.get("qa_status"))])

        # Section Write Monitoring Report Data Start
        for rec in self:
            monitoring_line = rec.env['field.service.monitoring.data'].search(
                [('so_number', '=', rec.so_id.id)])
            if monitoring_line:
                if 'remarks' in val.keys() and monitoring_line.remarks != val['remarks']:
                    monitoring_line.remarks = val['remarks']
                elif 'qa_comments' in val.keys() and monitoring_line.qa_comment != val['qa_comments']:
                    monitoring_line.qa_comment = val['qa_comments']
                elif 'task_status' in val.keys() and monitoring_line.qa_status != val['task_status']:
                    monitoring_line.qa_status = val['task_status']
            # Section Write Monitoring Report Data Start

            if val.get("qa_comments"):
                val.update({'qa_comments': val.get("qa_comments")})
                self.diagnosis_repair_lines_id.qa_comments = val.get("qa_comments")
            if val.get("qa_remarks"):
                val.update({'qa_remarks': val.get("qa_remarks")})
        if qa_status.repair_status in ("QA Return", "Ready To Deliver", "Under QC"):
            self.diagnosis_repair_lines_id.qa_status = qa_status.id
            self.diagnosis_repair_id.order_id.repair_status1 = qa_status.id
            self.diagnosis_repair_lines_id.diagnosis_repair.x.is_qa1 = True

            # self.diagnosis_repair_id.order_id.repair_status1 = qa_status.id
            # self.diagnosis_repair_lines_id.qa_status = qa_status
            # self.diagnosis_repair_lines_id.diagnosis_repair.x.is_qa1 = True
            if qa_status.repair_status in ("Ready To Deliver", "QA Return"):
                val.update({'qa_delivery_date': fields.Datetime.now()})
            values = []
            vals = (0, 0, {
                'order_id': self.so_id.id,
                'qa_status': qa_status.id,
                'repair_status': self.so_id.repair_status1.id,
                'qa_delivery_date': datetime.datetime.now(),
                'qa_date': datetime.datetime.now(),
                'qa_remarks': val.get("qa_remarks"),
                'create_date': self.create_date,
                'created_by': self.env.user.id,
                'rep_seq': self.rep_seq,
                'qa_comments': val.get("qa_comments")
            })

            values.append(vals)
            self.so_id.qa_history_ids = values
        res = super(QualityAssuranceDetails, self).write(val)
        return res






class ResUsers(models.Model):
    _inherit = 'res.users'
    service_department_id = fields.Many2one('field.service.department', string='Department')


