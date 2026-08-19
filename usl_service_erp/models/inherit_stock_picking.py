# from addons.hr.models.hr_department import Department
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime
import re

from odoo.tools import query


class InheritStockPickingCus(models.Model):
    _inherit = "stock.picking"
    _description = "Inherit Stock Picking"

    is_cross_transfer = fields.Boolean(string='Cross Transfer ', default=False)

    is_issue_to_engineer_pic = fields.Boolean(string="Is Issue to Engineer", default=False)
    picking_engineer_id = fields.Many2one('res.users', string="Engineer", default=lambda self: self.env.user.id,
                                          domain="([('id','in',default_engineer_ids)])")
    default_engineer_ids = fields.Many2many('res.users', string="Default Engineers",
                                            compute='_compute_default_engineer_ids')
    is_button_show = fields.Boolean('Is Button Show', compute="_compute_is_button_show")
    state_issue = fields.Selection(related="state")
    claim_order_id = fields.Many2one('parts.claim.order', string="Parts Claim Order")
    parts_claim_order_id = fields.Many2one('parts.claim.order', string="Parts Claim Order (Delivery)")
    is_return_quantity = fields.Boolean(string="Is Return Quantity", compute='_compute_is_return_quantity',
                                        default=False)
    state = fields.Selection(selection_add=[("approval_issue", "Issue Approval"), ("approved_issue", "Assigned LOT")])

    # For So Item Unconsume
    is_so_item_unconsumed = fields.Boolean(string='Unconsumed Item')
    is_logistic_delivery = fields.Boolean(default = False)
    quality_assurance_id = fields.Many2one('quality.assurance', string='Quality Assurance')
    is_defective_serial_pick = fields.Boolean("Is Defective Serial Pick", default=False)

    @api.depends('is_so_item_unconsumed', 'location_dest_id')
    def _onchange_is_so_item_unconsumed(self):
        for rec in self:
            domain = {}
            if rec.is_so_item_unconsumed and rec.branch_id and rec.location_dest_id:
                users = self.env.ref('usl_service_erp.group_service_engineer').users.ids
                if rec.location_dest_id:
                    warehouse_id = self.env['stock.warehouse'].search([('lot_stock_id', '=', rec.location_dest_id.id)],
                                                                      limit=1)
                    users_with_location = self.env['res.users'].search(
                        [('allowed_warehouse_ids', '=', warehouse_id.id), ('id', 'in', users)])
                    user_partner_id = self.env['res.users'].search(
                        [('id', 'in', users_with_location.ids), ('branch_id', '=', rec.branch_id.id)]).mapped(
                        'partner_id').ids
                    domain = {'partner_id': [('id', 'in', user_partner_id)]}
            return {'domain': domain}

    # End So Item Unconsume

    @api.onchange('picking_engineer_id')
    def _onchange_picking_engineer_id(self):
        for line in self.move_ids_without_package:
            line.engineer_id = self.picking_engineer_id.id

    @api.onchange('location_id')
    def _compute_default_engineer_ids(self):
        if self.is_issue_to_engineer_pic:
            users = self.env.ref('usl_service_erp.group_service_engineer').users.ids
            if self.location_id:
                warehouse_id = self.env['stock.warehouse'].search([('lot_stock_id', '=', self.location_id.id)], limit=1)
                users_with_location = self.env['res.users'].search(
                    [('allowed_warehouse_ids', '=', warehouse_id.id), ('id', 'in', users)])
            else:
                warehouse_ids = self.env.user.allowed_warehouse_ids.ids
                users_with_location = self.env['res.users'].search(
                    [('allowed_warehouse_ids', 'in', warehouse_ids), ('id', 'in', users)])

            user_engineer_id = self.env['res.users'].search(
                [('id', 'in', users_with_location.ids), ('branch_id', '=', self.branch_id.id)]).ids
            if self.is_issue_to_engineer_pic:
                self.default_engineer_ids = user_engineer_id
        else:
            self.default_engineer_ids = []

    def action_done_issue(self):
        self.state = "done"

    @api.depends('picking_type_id')
    def _compute_is_return_quantity(self):
        for rec in self:
            if rec.picking_type_id.sequence_code == 'ISSUER' and self.is_issue_to_engineer_pic:
                rec.is_return_quantity = True
            else:
                rec.is_return_quantity = False

    def _compute_is_button_show(self):
        result = self.env['res.users'].search([('id', '=', self.env.user.id)])
        if self.partner_id.id == result.partner_id.id:
            self.is_button_show = True
        else:
            self.is_button_show = False
        # if self.operating_unit_id in self.env.user.operating_unit_ids:
        #     self.is_button_show = True

    @api.onchange('stock_type_id')
    def _onchange_stock_type_id(self):
        location_id = super(InheritStockPickingCus, self)._onchange_stock_type_id()
        if self.is_issue_to_engineer_pic:
            self.operating_unit_dest_id = self.operating_unit_id.id

        allowed_warehouses = self.env['stock.warehouse'].browse(self.env.user.allowed_warehouse_ids.ids)
        if self.is_issue_to_engineer_pic:
            if self.stock_type_id:
                if self.stock_type_id.name == 'Warranty':
                    warehouses = allowed_warehouses.filtered(lambda w: w.is_warranty_warehouse)
                else:
                    warehouses = allowed_warehouses.filtered(lambda w: not w.is_warranty_warehouse)
                picking_type = self.env['stock.picking.type'].search([
                    ('code', '=', 'internal'),
                    ('warehouse_id', 'in', warehouses.ids),
                    ('sequence_code', 'in', ['ISSUE', 'ISSUER'])
                ])
                if picking_type:
                    domain = {'picking_type_id': [('id', 'in', picking_type.ids)]}
                    return {'domain': domain}
                else:
                    domain = {'picking_type_id': [('id', 'in', [])]}
                    return {'domain': domain}

            else:
                domain = {'picking_type_id': [('id', 'in', [])]}
                return {'domain': domain}

        return location_id

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            # if 'destination_type' in vals:
            #     destination_type = vals.get('destination_type')
            #     dest_rep_status = self.env['repair.status'].search([('id','=',destination_type)],limit=1)
            #     if dest_rep_status and dest_rep_status.repair_status == 'Transfer To QC Department':
            #         vals['active_picking'] = True

            if rec.destination_type.repair_status == 'Transfer To Branch' and rec.branch_id.id != rec.transfer_to_branch.id:
                # Only set if user hasn't manually changed it in this write
                # if 'location_dest_id' not in vals:
                warehouse_record = self.env['stock.warehouse'].search([
                    ('stock_type', '=', rec.picking_type_id.warehouse_id.stock_type.id),
                    ('branch_id', '=', rec.transfer_to_branch.id),
                    ('is_engineering_warehouse', '=', False),
                    ('operating_unit_id', '=', None)
                ], limit=1)

                picking_type_record = self.env['stock.picking.type'].search([
                    ('warehouse_id', '=', warehouse_record.id),
                    ('code', '=', 'internal')
                ], limit=1)

                if picking_type_record and rec.location_dest_id.id != picking_type_record.default_location_dest_id.id:
                    rec.location_dest_id = picking_type_record.default_location_dest_id.id
            # === Remarks Handling (for multiple service orders) ===
            remark_text = None
            if 'remarks' in vals and vals.get('remarks') and not rec.picking_delivery:
                # Clean remarks text (strip HTML)
                raw_remarks = vals.get('remarks')
                remark_text = re.sub('<[^<]+?>', '', raw_remarks or '').strip()
            elif 'remark' in vals and vals.get('remark'):
                remark_text = vals.get('remark')

            # Skip if no remarks provided
            if not remark_text:
                continue

            # Handle single or multiple service_order_id safely
            if rec.service_order_id:
                for service_order in rec.service_order_id:
                    # Find or create remarks history
                    remarks_history = self.env['remarks.history'].search([
                        ('order_id', '=', service_order.id)
                    ], limit=1)

                    if not remarks_history:
                        remarks_history = self.env['remarks.history'].create({
                            'order_id': service_order.id
                        })

                    # Create new remark line
                    self.env['remarks.lines'].create({
                        'remark_id': remarks_history.id,
                        'remarks': remark_text,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': (
                            rec.destination_type.repair_status
                            if rec.destination_type else 'Stock Picking'
                        ),
                    })
        return res


    @api.onchange('picking_type_id')
    def _onchange_picking_type_id(self):
        picking_type = super(InheritStockPickingCus, self)._onchange_picking_type()
        domain = {}
        # For Issue To Engineer
        if self.is_issue_to_engineer_pic:
            if self.picking_type_id.sequence_code == 'ISSUER':
                result = self.env['stock.move'].search(
                    [('engineer_id', '=', self.picking_engineer_id.id), ('company_id', '=', self.env.company.id)]
                )
                product_ids = result.mapped('product_id')
                domain['product_id'] = [('id', 'in', product_ids.ids)]
            else:
                domain['product_id'] = []

        # allowed_warehouse_ids = self.env.user.allowed_warehouse_ids
        # allowed_warehouses = self.env['stock.warehouse'].browse(self.env.user.allowed_warehouse_ids.ids)
        # if self.stock_type_id.name == 'Warranty':
        #     allowed_warehouse_ids = allowed_warehouses.filtered(lambda w: w.is_warranty_warehouse)
        # else:
        #     allowed_warehouse_ids = allowed_warehouses.filtered(lambda w: not w.is_warranty_warehouse)

        # if allowed_warehouse_ids:
        #     locations = self.env['stock.location'].search(
        #         [('id', 'in', allowed_warehouse_ids.mapped('lot_stock_id').ids)]
        #     )
        #     domain['location_id'] = [('id', 'in', locations.ids)]
        #     # domain['location_dest_id'] = [('id', 'in', locations.ids)]
        # else:
        #     domain['location_id'] = [('id', 'in', [])]
        #     domain['location_dest_id'] = [('id', 'in', [])]

        # For Advanced Item Requisition Part
        if self.picking_custom and self.picking_type_id:
            allowed_warehouses = self.env['stock.warehouse'].browse(self.env.user.allowed_warehouse_ids.ids)
            if self.stock_type_id.name == 'Warranty':
                allowed_warehouse_ids = allowed_warehouses.filtered(lambda w: w.is_warranty_warehouse)
            else:
                allowed_warehouse_ids = allowed_warehouses.filtered(lambda w: not w.is_warranty_warehouse)

            if self.picking_type_id and allowed_warehouse_ids:

                location_id = self.env['stock.location'].search(
                    [('id', '=', self.picking_type_id.warehouse_id.lot_stock_id.id)])
                locations_dest = self.env['stock.location'].search(
                    [('id', 'in', allowed_warehouse_ids.mapped('lot_stock_id').ids)]
                )
                locations = self.env['stock.location'].search([])
                domain['location_id'] = [('id', '=', location_id.id)]
                domain['location_dest_id'] = [('id', 'in', locations_dest.ids)]
                if not self.location_id:
                    domain['requisition_to'] = [('id', 'in', [])]
            return {'domain': domain}
        return picking_type

    @api.onchange('location_id')
    def _onchange_location_id(self):
        if self.location_id:
            domain = {}
            users = self.env.ref('usl_service_erp.group_service_manager').users.ids
            warehouse_id = self.env['stock.warehouse'].search([('lot_stock_id', '=', self.location_id.id)], limit=1)
            users_with_location = self.env['res.users'].search(
                [('allowed_warehouse_ids', '=', warehouse_id.id), ('id', 'in', users)])
            # self.env['res.users'].search([('id', 'in', users)])
            # query = """select id
            #             from res_users as ru
            #             left join operating_unit_res_users_rel opr on ru.id = opr.user_id
            #             where id in {} and opr.operating_unit_id={}""".format(tuple(users), self.operating_unit_id.id)
            # self._cr.execute(query)
            # result = self._cr.fetchall()
            # result = [r[0] for r in result]
            if self.is_issue_to_engineer_pic:
                if self.location_id and self.stock_type_id:
                    operation_type = self.env['stock.picking.type'].search(
                        [('sequence_code', 'in', ['ISSUE', 'ISSUER']),
                         ('default_location_src_id', '=', self.location_id.id)])
                    if self.picking_type_id not in operation_type and operation_type:
                        self.picking_type_id = operation_type[0].id
                    elif self.picking_type_id in operation_type and operation_type:
                        None
                    else:
                        self.picking_type_id = None

                self.location_dest_id = self.location_id.id
            user_partner_id = self.env['res.users'].search(
                [('id', 'in', users_with_location.ids), ('branch_id', '=', self.branch_id.id)]).mapped(
                'partner_id').ids
            domain = {'partner_id': [('id', 'in', user_partner_id)]}

            if self.picking_custom and self.location_id:
                user = self.env.ref('usl_service_erp.group_service_manager').users
                users = self.env['res.users'].search([
                    ('allowed_warehouse_ids.lot_stock_id', '=', self.location_id.id), ('id', 'in', user.ids)])
                domain['requisition_to'] = [('id', 'in', users.ids)]
                # return domain
            return {'domain': domain}

    def submit_for_approval_issue(self):
        # self.state_issue = 'approval'
        result = self.env['res.users'].search([('partner_id', '=', self.partner_id.id)]).id
        if result == self.picking_engineer_id.id:
            raise ValidationError(_("Contact Person cannot be same as Engineer"))

        if not self.move_ids_without_package:
            raise ValidationError(_("No Data Given"))
        else:
            if self.picking_type_id.sequence_code == 'ISSUE':
                for rec in self.move_ids_without_package:
                    if rec.product_uom_qty == 0:
                        raise ValidationError(_("Demand Qunatity must men greater than 0"))
        self.state = 'approval_issue'

    def action_cancel_issue(self):
        self.action_cancel()
        # self.state_issue = 'canceled'
        self.state = 'cancel'

    # For Show the Transfer to QA button
    # def action_cancel(self):
    #     res = super(InheritStockPickingCus, self).action_cancel()
    #
    #     for rec in self:
    #         if rec.diagnosis_id and not rec.quality_assurance_id:
    #             diagnosis_repair = self.env['diagnosis.repair'].browse(rec.diagnosis_id.id)
    #             diagnosis_repair.write({'is_hide_transfer_to_qa': False})
    #         if rec.quality_assurance_id:
    #             quality_assurance = self.env['quality.assurance'].browse(rec.quality_assurance_id.id)
    #             quality_assurance.write({'is_hide_transfer_to_department': False})
    #     return res

    def action_confirm_issue(self):
        if self.picking_type_id.sequence_code == 'ISSUER':
            for record in self.move_ids_without_package:
                product_id = record.product_id.id
                quantity = record.return_quantity
                if record.product_id.tracking == 'none':
                    quant_record = self.env['stock.quant'].search([('location_id', '=', record.location_id.id),
                                                                   ('product_id', '=', record.product_id.id)])
                    quant_record.write({
                        'reserved_quantity': quant_record.reserved_quantity - record.return_quantity,
                    })
                else:
                    for rec in record.serial_number:
                        quant_record = self.env['stock.quant'].search([('location_id', '=', record.location_id.id),
                                                                       ('product_id', '=', record.product_id.id),
                                                                       ('lot_id', '=', rec.id)])
                        quant_record.write({
                            'reserved_quantity': 0,
                        })

        else:
            self.action_confirm()
        # self.state_issue = 'approved'
        self.state = 'approved_issue'
        # self.state = 'done'

    # def create(self, vals_list):
    #     super(InheritStockPickingCus, self).create(vals_list)
    #     for val in vals_list:
    #         if 'move_ids_without_package' in val:
    #             for move in val['move_ids_without_package']:
    #                 move.engineer_id = vals_list['picking_engineer_id']

    def create(self, vals_list):
        # if 'destination_type' in vals_list:
        #     destination_type = vals_list.get('destination_type')
        #     dest_rep_status = self.env['repair.status'].search([('id', '=', destination_type)], limit=1)
        #     if dest_rep_status and dest_rep_status.repair_status == 'Transfer To QC Department':
        #         vals_list['active_picking'] = True

        res = super(InheritStockPickingCus, self).create(vals_list)
        for rec in res:
            if rec.is_claim_receive and rec.claim_order_id:
                for claim in rec.claim_order_id.claim_order_line_ids:
                    so_id = self.env['field.service'].sudo().search([
                        ('order_no', '=', claim.origin)
                    ], limit=1)
                    log_data = self.env['service.transaction.log'].sudo().search([
                        ('service_order_id', '=', so_id.id),
                        ('service_type', '=', so_id.service_type.id)
                    ])
                    for log in log_data:
                        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        if log.parts_received_date:
                            log.parts_received_date += ' | ' + current_time
                        else:
                            log.parts_received_date = current_time
            # ✅ Handle remarks logic for single or multiple service_order_ids
            if rec.service_order_id:
                for service_order in rec.service_order_id:  # <-- safe for single/multiple
                    remark_text = None
                    if rec.remarks and not rec.picking_delivery:
                        remark_text = re.sub('<[^<]+?>', '', rec.remarks or '').strip()
                    elif rec.remark:
                        remark_text = rec.remark

                    if remark_text:
                        # Find or create remark history for this order
                        remark_history = self.env['remarks.history'].search([
                            ('order_id', '=', service_order.id)
                        ], limit=1)

                        if not remark_history:
                            remark_history = self.env['remarks.history'].create({
                                'order_id': service_order.id
                            })

                        # Create remark line
                        self.env['remarks.lines'].create({
                            'remark_id': remark_history.id,
                            'remarks': remark_text,
                            'remarked_by': self.env.user.id,
                            'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'remarked_place': rec.destination_type.repair_status
                            if rec.destination_type else 'Stock Picking'
                        })
        return res

    def valid_engineer(self, engineers, users):

        valid_engineer = {}
        for user_id in users:
            if user_id in engineers:
                workload = engineers[user_id]
                max_work_load = self.env['res.users'].browse(user_id).work_load
                if workload <= max_work_load:
                    valid_engineer[user_id] = workload
            else:
                valid_engineer[user_id] = 0

        return dict(sorted(valid_engineer.items(), key=lambda item: item[1]))

    def finding_total_engineer_done_work(self, common_engineer_ids):
        query = """select sum(diagnosis_work_total+qa_work_total) as record, engineer from (
                                    select 0 as qa_work_total, count(*) as diagnosis_work_total,  ru.id as engineer
                                    from diagnosis_repair_lines drl
                                    left join diagnosis_repair dr on dr.id = drl.diagnosis_repair
                                    left join res_users ru on ru.id=drl.engineer
                                    left join res_partner rp on ru.partner_id= rp.id
                                    where dr.department_id = {} and drl.diagnosis_status = 'complete' and drl.engineer in {}
                                    group by ru.id,rp.name

                                union all

                                    select  count(*) as qa_work_total,0 as diagnosis_work_total, ru.id as engineer
                                    from diagnosis_repair_lines drl
                                    left join diagnosis_repair dr on dr.id = drl.diagnosis_repair
                                    left join assign_qa_engineer aqe on aqe.order_id = dr.order_id
                                    left join assign_qa_engineer_line aqel on aqel.engineer_id = aqe.id
                                    left join res_users ru on ru.id=aqel.engineer_name
                                    left join res_partner rp on ru.partner_id= rp.id
                                    left join quality_assurance qa on qa.order_id = aqe.order_id
                                    left join repair_status rs on rs.id = qa.repair_status_id
                                    where dr.department_id = {} and drl.diagnosis_status = 'complete' and rs.repair_status ilike 'Ready To Deliver%' and drl.engineer in {}
                                    group by ru.id
                                    ) as t 
                                    group by engineer
                                    order by record desc""".format(
            self.operating_unit_dest_id.id, str(tuple(common_engineer_ids)).replace(',)', ',)'),
            self.operating_unit_dest_id.id, str(tuple(common_engineer_ids)).replace(',)', ',)')
        )
        self._cr.execute(query)
        result = self._cr.fetchall()
        return result

    def diagnosis_repair_auto_assign_engineer(self):
        for rec in self:
            transfer_id = self.env['repair.status'].search([
                ('transection_type', 'in',
                 self.env['transection.type'].search(
                     [('name', 'in', ['Transfer To Department', 'Transfer To Branch'])]).ids)
            ])
            if rec.destination_type.id in transfer_id.ids:
                group_id = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
                product_categories = rec.service_order_id.product_category

                workload_record_id = self.env['engineer.work.load'].search([
                    ('group_id', '=', group_id.id),
                    ('department', '=', rec.operating_unit_dest_id.id),
                    ('is_active', '=', True),
                    ('product_category_id', 'in', product_categories.ids)
                ], limit=1)

                engineers = self.env['res.users'].search([
                    ('employee_id.product_category_id', 'in', product_categories.ids),
                    ('operating_unit_ids', 'in', rec.operating_unit_dest_id.id),
                    ('groups_id', '=', group_id.id)
                ])

                # For newly Condition Added For Certification Check into Auto Assign Engineer
                if workload_record_id and workload_record_id.is_certification_wise_assign:
                    so_eng_certification_ids = rec.service_order_id.certification_ids
                    employee_record = self.env['hr.employee'].search(
                        [('certification_ids', 'in', so_eng_certification_ids.ids)])
                    engineers = set(engineers.ids) & set(employee_record.mapped('user_id.id'))
                    engineers = self.env['res.users'].search([('id', 'in', engineers)])

                if workload_record_id and workload_record_id.is_attendance_wise_assign:
                    engineer_employee_ids = engineers.mapped('employee_id').ids
                    attendances = self.env['hr.attendance'].sudo().search([
                        ('employee_id', 'in', engineer_employee_ids),
                        ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
                    ])
                    engineers_with_att = engineers.filtered(
                        lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)
                    if engineers_with_att:
                        engineers = engineers_with_att

                engineer_assign_free_dict = {}
                for engineer in engineers:
                    engineer_assign_lines = self.env['assign.engineer.lines'].search(
                        [('engineer_name', '=', engineer.id)])
                    engineer_assign_lines = engineer_assign_lines.filtered(
                        lambda x: x.engineer_id.order_id.product_category.id == rec.service_order_id.product_category.id
                                  and x.engineer_id.order_id.departments.id == rec.service_order_id.departments.id
                                  and x.engineer_id.order_id.state == 'confirm' and x.engineer_id.order_id.repair_status1.repair_status == 'Assigned')

                    repair_lines = self.env['diagnosis.repair.lines'].search([
                        ('engineer', '=', engineer.id),
                        ('diagnosis_status', 'in', ['complete', 'cancel_complete'])
                    ])
                    completed_repair = len(repair_lines)
                    total_assign_count = len(engineer_assign_lines)

                    # Get work_load from workload_record_id or default to 0
                    work_load = workload_record_id.work_load if workload_record_id else 0

                    engineer_assign_free_dict[engineer.id] = {
                        'complete': completed_repair,
                        'assigned': total_assign_count,
                        'free': work_load - total_assign_count,
                    }

                engineer_assign_free_dict = {
                    k: v for k, v in engineer_assign_free_dict.items() if v['free'] > 0
                }
                sorted_engineers_free_dict = dict(
                    sorted(engineer_assign_free_dict.items(), key=lambda item: item[1]['complete'], reverse=True))

                assign_repair_status = self.env['repair.status'].search([
                    ('repair_status', '=ilike', 'Assigned%'),
                    ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Assigned%')]).id)
                ])

                symptoms_lines = rec.service_order_id.symptoms_lines_ids  # Get all symptoms
                symptoms_queue = []

                # Initialize val_list as None
                val_list = None

                # For Assign Engineer With the Symptoms
                so_id = rec.service_order_id
                for so_id in rec.service_order_id:
                    symptoms_queue = so_id.symptoms_lines_ids
                    if so_id.repair_status1.repair_status in ['Pending/ In Progress']:
                        val_list = {
                            'order_id': so_id.id,
                            'picking_id': rec.id,
                            'branch_id': self.transfer_to_branch.id,
                            'assign_engineer_lines_ids': [],  # Initialize as empty list
                        }
                        # Handle remaining symptoms without an assigned engineer
                        if symptoms_queue:
                            for symptom in symptoms_queue:
                                val_list['assign_engineer_lines_ids'].append((0, 0, {
                                    'symptom_id': symptom.symptoms.id,
                                    'assign_date': fields.Datetime.today(),
                                }))

                # Check if val_list was created
                if val_list is None:
                    # Handle the case where no service order is in 'Pending/ In Progress' status
                    # You might want to log this or create a default val_list
                    return

                # Prepare Val List For Assign Engineer Lines
                for engineer_id, eng_val in sorted_engineers_free_dict.items():
                    available_capacity = eng_val['free']  # Remaining capacity for the engineer

                    # Assign symptoms up to the engineer's capacity
                    if available_capacity > 0:
                        available_capacity = int(available_capacity)
                    symptoms_to_assign = symptoms_queue[:available_capacity]
                    symptoms_queue = symptoms_queue[available_capacity:]  # Update the queue

                    for symptom in symptoms_to_assign:
                        if engineer_id:
                            val_list['assign_engineer_lines_ids'].append((0, 0, {
                                'symptom_id': symptom.symptoms.id,
                                'engineer_name': engineer_id,
                                'assign_date': fields.Datetime.today(),
                                'assign_status2': assign_repair_status.id,
                            }))
                        else:
                            break

                    # Update the assigned count for the engineer
                    sorted_engineers_free_dict[engineer_id]['free'] -= len(symptoms_to_assign)

                    # If no symptoms are left then break the loop
                    if not symptoms_queue:
                        break

                # Handle remaining symptoms without an assigned engineer
                # if symptoms_queue:
                #     for symptom in symptoms_queue:
                #         val_list['assign_engineer_lines_ids'].append((0, 0, {
                #             'symptom_id': symptom.symptoms.id,
                #             'assign_date': fields.Datetime.today(),
                #         }))

                # Only create record if there are lines to assign
                if val_list['assign_engineer_lines_ids']:
                    assign_id = self.env['assign.engineer.details'].create(val_list)
                    if assign_id and assign_id.assign_engineer_lines_ids:
                        assign_id.set_engineer_domain()
                        for line in assign_id.assign_engineer_lines_ids:
                            line.set_symptom_domain()

    # def diagnosis_repair_auto_assign_engineer(self):
    #     for rec in self:
    #         transfer_id = self.env['repair.status'].search([
    #             ('transection_type', 'in',
    #              self.env['transection.type'].search(
    #                  [('name', 'in', ['Transfer To Department', 'Transfer To Branch'])]).ids)
    #         ])
    #         if rec.destination_type.id in transfer_id.ids:
    #             group_id = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
    #             product_categories = rec.service_order_id.product_category
    #
    #             workload_record_id = self.env['engineer.work.load'].search([
    #                 ('group_id', '=', group_id.id),
    #                 ('department', '=', rec.operating_unit_dest_id.id),
    #                 ('is_active', '=', True),
    #                 ('product_category_id', 'in', product_categories.ids)
    #             ], limit=1)
    #
    #             engineers = self.env['res.users'].search([
    #                 ('employee_id.product_category_id', 'in', product_categories.ids),
    #                 ('operating_unit_ids', 'in', rec.operating_unit_dest_id.id),
    #                 ('groups_id', '=', group_id.id)
    #             ])
    #
    #             # For newly Condition Added For Certification Check into Auto Assign Engineer
    #             if workload_record_id and workload_record_id.is_certification_wise_assign:
    #                 so_eng_certification_ids = rec.service_order_id.certification_ids
    #                 employee_record = self.env['hr.employee'].search(
    #                     [('certification_ids', 'in', so_eng_certification_ids.ids)])
    #                 engineers = set(engineers.ids) & set(employee_record.mapped('user_id.id'))
    #                 engineers = self.env['res.users'].search([('id', 'in', engineers)])
    #
    #             if workload_record_id and workload_record_id.is_attendance_wise_assign:
    #                 engineer_employee_ids = engineers.mapped('employee_id').ids
    #                 attendances = self.env['hr.attendance'].sudo().search([
    #                     ('employee_id', 'in', engineer_employee_ids),
    #                     ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
    #                 ])
    #                 engineers_with_att = engineers.filtered(
    #                     lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)
    #                 if engineers_with_att:
    #                     engineers = engineers_with_att
    #
    #             engineer_assign_free_dict = {}
    #             for engineer in engineers:
    #                 engineer_assign_lines = self.env['assign.engineer.lines'].search(
    #                     [('engineer_name', '=', engineer.id)])
    #                 engineer_assign_lines = engineer_assign_lines.filtered(
    #                     lambda x: x.engineer_id.order_id.product_category.id == rec.service_order_id.product_category.id
    #                               and x.engineer_id.order_id.departments.id == rec.service_order_id.departments.id
    #                               and x.engineer_id.order_id.state == 'confirm' and x.engineer_id.order_id.repair_status1.repair_status == 'Assigned')
    #
    #                 repair_lines = self.env['diagnosis.repair.lines'].search([
    #                     ('engineer', '=', engineer.id),
    #                     ('diagnosis_status', 'in', ['complete', 'cancel_complete'])
    #                 ])
    #                 completed_repair = len(repair_lines)
    #                 total_assign_count = len(engineer_assign_lines)
    #
    #                 # Get work_load from workload_record_id or default to 0
    #                 work_load = workload_record_id.work_load if workload_record_id else 0
    #
    #                 engineer_assign_free_dict[engineer.id] = {
    #                     'complete': completed_repair,
    #                     'assigned': total_assign_count,
    #                     'free': work_load - total_assign_count,
    #                 }
    #
    #             engineer_assign_free_dict = {
    #                 k: v for k, v in engineer_assign_free_dict.items() if v['free'] > 0
    #             }
    #             sorted_engineers_free_dict = dict(
    #                 sorted(engineer_assign_free_dict.items(), key=lambda item: item[1]['complete'], reverse=True))
    #
    #             assign_repair_status = self.env['repair.status'].search([
    #                 ('repair_status', '=ilike', 'Assigned%'),
    #                 ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Assigned%')]).id)
    #             ])
    #
    #             symptoms_lines = rec.service_order_id.symptoms_lines_ids  # Get all symptoms
    #             symptoms_queue = symptoms_lines
    #
    #             val_list = None
    #             # For Assign Engineer With the Symptoms
    #             so_id = rec.service_order_id
    #             for so_id in rec.service_order_id:
    #                 if so_id.repair_status1.repair_status in ['Pending/ In Progress']:
    #                     val_list = {
    #                         'order_id': so_id.id,
    #                         'picking_id': rec.id,
    #                         'branch_id': self.transfer_to_branch.id,
    #                         'assign_engineer_lines_ids': [],  # Initialize as empty list
    #                     }
    #
    #                 # Prepare Val List For Assign Engineer Lines
    #                 for engineer_id, eng_val in sorted_engineers_free_dict.items():
    #                     available_capacity = eng_val['free']  # Remaining capacity for the engineer
    #
    #                     # Assign symptoms up to the engineer's capacity
    #                     if available_capacity > 0:
    #                         available_capacity = int(available_capacity)
    #                     symptoms_to_assign = symptoms_queue[:available_capacity]
    #                     symptoms_queue = symptoms_queue[available_capacity:]  # Update the queue
    #
    #                     for symptom in symptoms_to_assign:
    #                         if engineer_id:
    #                             val_list['assign_engineer_lines_ids'].append((0, 0, {
    #                                 'symptom_id': symptom.symptoms.id,
    #                                 'engineer_name': engineer_id,
    #                                 'assign_date': fields.Datetime.today(),
    #                                 'assign_status2': assign_repair_status.id,
    #                             }))
    #                         else:
    #                             break
    #
    #                     # Update the assigned count for the engineer
    #                     sorted_engineers_free_dict[engineer_id]['free'] -= len(symptoms_to_assign)
    #
    #                     # If no symptoms are left then break the loop
    #                     if not symptoms_queue:
    #                         break
    #
    #                 # Handle remaining symptoms without an assigned engineer
    #                 if symptoms_queue:
    #                     for symptom in symptoms_queue:
    #                         val_list['assign_engineer_lines_ids'].append((0, 0, {
    #                             'symptom_id': symptom.symptoms.id,
    #                             'assign_date': fields.Datetime.today(),
    #                         }))
    #
    #                 # Only create record if there are lines to assign
    #                 if val_list['assign_engineer_lines_ids']:
    #                     assign_id = self.env['assign.engineer.details'].create(val_list)
    #                     if assign_id and assign_id.assign_engineer_lines_ids:
    #                         assign_id.set_engineer_domain()
    #                         for line in assign_id.assign_engineer_lines_ids:
    #                             line.set_symptom_domain()

#     def diagnosis_repair_auto_assign_engineer(self):
#         for rec in self:
#             transfer_id = self.env['repair.status'].search([
#                 ('transection_type', 'in',
#                  self.env['transection.type'].search(
#                      [('name', 'in', ['Transfer To Department', 'Transfer To Branch'])]).ids)
#             ])
#             if rec.destination_type.id in transfer_id.ids:
#                 group_id = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
#                 # user_ids = self.env['res.users'].search([
#                 #     ('branch_id', '=', rec.transfer_to_branch.id),
#                 #     ('operating_unit_ids', 'in', rec.operating_unit_dest_id.ids)
#                 # ])
#                 # Department wise all Workload Record
#                 # product_category = self.env['product.category'].search([('id', '=', rec.service_order_id.product_category.id)])
#                 product_categories = rec.service_order_id.product_category
#                 # Workload Record engineer_ids
#                 workload_record_id = self.env['engineer.work.load'].search([
#                     ('group_id', '=', group_id.id), ('department', '=', rec.operating_unit_dest_id.id),
#                     ('is_active', '=', True),('product_category_id','in', product_categories.ids)
#                 ],limit=1)
#                 # ('group_id', '=', self.group_id.id)
#                 engineers = self.env['res.users'].search([
#                     ('employee_id.product_category_id', 'in', product_categories.ids),
#                     ('operating_unit_ids', 'in', rec.operating_unit_dest_id.id),
#                     ('groups_id', '=', group_id.id)  # Corrected group filtering
#                 ])
#
#                 # For newly Condition Added For Certification Check into Auto Assign Engineer
#                 if workload_record_id.is_certification_wise_assign:
#                     so_eng_certification_ids = rec.service_order_id.certification_ids
#                     employee_record = self.env['hr.employee'].search([('certification_ids','in',so_eng_certification_ids.ids)])
#
#                     engineers = set(engineers.ids) & set(employee_record.mapped('user_id.id'))
#                     engineers = self.env['res.users'].search([('id','in',engineers)])
#
#                 # today_start = datetime.combine(fields.Date.today(), datetime.min.time())  # 00:00:00
#                 # today_end = datetime.combine(fields.Date.today(), datetime.max.time())  # 23:59:59
#                 if workload_record_id.is_attendance_wise_assign:
#                     engineer_employee_ids = engineers.mapped('employee_id').ids
#                     attendances = self.env['hr.attendance'].sudo().search([
#                         ('employee_id', 'in', engineer_employee_ids),
#                         ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
#                     ])
#                     engineers_with_att = engineers.filtered(lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)
#                     if engineers_with_att:
#                         engineers = engineers_with_att
#
#                 engineer_assign_free_dict = {}
#                 for engineer in engineers:
#                     engineer_assign_lines = self.env['assign.engineer.lines'].search([('engineer_name','=',engineer.id)])
#                     engineer_assign_lines = engineer_assign_lines.filtered(lambda x:x.engineer_id.order_id.product_category.id == rec.service_order_id.product_category.id
#                                                             and x.engineer_id.order_id.departments.id == rec.service_order_id.departments.id
#                                                    and x.engineer_id.order_id.state == 'confirm' and x.engineer_id.order_id.repair_status1.repair_status == 'Assigned')
#
#                     repair_lines = self.env['diagnosis.repair.lines'].search([('engineer','=',engineer.id),('diagnosis_status' ,'in',['complete','cancel_complete'])])
#                     completed_repair = len(repair_lines)
#                     total_assign_count = len(engineer_assign_lines)
#                     engineer_assign_free_dict[engineer.id] = {
#                         'complete': completed_repair,
#                         'assigned': total_assign_count,
#                         'free' : workload_record_id.work_load - total_assign_count,
#                     }
#                 engineer_assign_free_dict = {
#                     k: v for k, v in engineer_assign_free_dict.items() if v['free'] > 0
#                 }
#                 sorted_engineers_free_dict = dict(sorted(engineer_assign_free_dict.items(), key=lambda item: item[1]['complete'], reverse=True))
#
#
#                 # All engineer of this department are in common_engineer_ids
#                 # common_engineer_ids = engineer_ids.user_ids.ids
#
#                 # Function Return Total Working History of Engineer
#                 # result = []
#                 # if common_engineer_ids:
#                 #     result = self.finding_total_engineer_done_work(common_engineer_ids)
#
#                 # if engineer_ids:
#                 #     assign_engineer_line_ids = self.env['assign.engineer.lines'].search(
#                 #         [('engineer_name', 'in', common_engineer_ids)])
#                 #     engineer_vals = {}
#                 #     if assign_engineer_line_ids:
#                 #         for line in assign_engineer_line_ids:
#                 #             service_order_ids = self.env['assign.engineer.details'].search([
#                 #                 ('assign_engineer_lines_ids', '=', line.id)
#                 #             ]).order_id
#                 #
#                 #             if line.engineer_name.id not in engineer_vals:
#                 #                 engineer_vals[line.engineer_name.id] = len(service_order_ids)
#                 #             else:
#                 #                 engineer_vals[line.engineer_name.id] += len(service_order_ids)
#                 # else:
#                 #     continue
#
#                 # result_dict = {row[1]: row[0] for row in result}
#                 # workload_dict = {user.id: user.work_load for engineer in engineer_ids for user in
#                 #                  engineer.user_ids}
#
#                 # key: complete_work, assigned_work, workload
#                 # combined_dict = {
#                 #     key: [result_dict.get(key, 0), engineer_vals[key], workload_dict.get(key, 0)]
#                 #     for key in engineer_vals
#                 # }
#
#                 # keys_to_delete = []
#                 # # Delete these full record key which do not have workload
#                 # # vals: complete_work, assigned_work, workload
#                 # for keys, vals in combined_dict.items():
#                 #     now_assign = vals[1] - vals[0]
#                 #     if now_assign >= vals[2]:
#                 #         keys_to_delete.append(keys)
#                 # for key in keys_to_delete:
#                 #     del combined_dict[key]
#                 # sorted_combined_dict = dict(sorted(combined_dict.items(), key=lambda item: item[1][0], reverse=True))
#
#                 # sorted_engineer_vals = rec.valid_engineer(combined_dict, common_engineer_ids)
#
#                 assign_repair_status = self.env['repair.status'].search([
#                     ('repair_status', '=ilike', 'Assigned%'),
#                     ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Assigned%')]).id)
#                 ])
#                 val_list = {}
#                 symptoms_lines = rec.service_order_id.symptoms_lines_ids  # Get all symptoms
#                 symptoms_queue = symptoms_lines
#
#                 # For Assign Engineer With the Symptoms
#                 # so_id = rec.service_order_id  # below write for sigleton error
#                 for so_id in rec.service_order_id:
#                     if so_id.repair_status1.repair_status in ['Pending/ In Progress']:
#                         val_list = {
#                             'order_id': so_id.id,
#                             'picking_id': rec.id,
#                             'assign_engineer_lines_ids': [],
#                             'branch_id': self.transfer_to_branch.id,
#                         }
#
#                     # Prepare Val List For Assign Engineer Lines
#                     for engineer_id, eng_val in sorted_engineers_free_dict.items():
#                         available_capacity = eng_val['free']  # Remaining capacity for the engineer
#
#                         # Assign symptoms up to the engineer's capacity
#                         if available_capacity > 0:
#                             available_capacity = int(available_capacity)
#                         symptoms_to_assign = symptoms_queue[:available_capacity]
#                         symptoms_queue = symptoms_queue[available_capacity:]  # Update the queue
#
#                         for symptom in symptoms_to_assign:
#                             if engineer_id:
#                                 val_list['assign_engineer_lines_ids'].append((0, 0, {
#                                     'symptom_id': symptom.symptoms.id,
#                                     'engineer_name': engineer_id,
#                                     'assign_date': fields.Datetime.today(),
#                                     'assign_status2': assign_repair_status.id,
#                                 }))
#
#                             else:
#                                 break
#                         # Update the assigned count for the engineer
#                         sorted_engineers_free_dict[engineer_id]['free'] -= len(symptoms_to_assign)
#
#                         # If no symptoms are left then break the loop
#                         if not symptoms_queue:
#                             break
#
#                     # Handle remaining symptoms without an assigned engineer
#                     if symptoms_queue:
#                         for symptom in symptoms_queue:
#                             val_list['assign_engineer_lines_ids'].append((0, 0, {
#                                 'symptom_id': symptom.symptoms.id,
#                                 # 'engineer_name': False,  # No engineer assigned
#                                 'assign_date': fields.Datetime.today(),
#
#                             }))
#                             # 'assign_status2': assign_repair_status.id,
#
#                 assign_id = self.env['assign.engineer.details'].create(val_list)
#                 # if assign_id:
#                 #     assign_id.set_engineer_domain()
#                 #     for line in assign_id.assign_engineer_lines_ids:
#                 #         line.set_symptom_domain()
# # below is written instead of above for sloving error
#                 if assign_id and assign_id.assign_engineer_lines_ids:
#                     assign_id.set_engineer_domain()
#                     for line in assign_id.assign_engineer_lines_ids:
#                         line.set_symptom_domain()
#
#                 # Finish Assign Engineer With the Symptoms

    def qa_auto_assign_engineer(self):
        for rec in self:
            transfer_id = self.env['repair.status'].search([
                ('transection_type', 'in',
                 self.env['transection.type'].search([('name', 'in', ['Transfer To QC'])]).ids)
            ])
            if rec.destination_type.id in transfer_id.ids:
                group_id = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
                # user_ids = self.env['res.users'].search([
                #     ('branch_id', '=', rec.transfer_to_branch.id),
                #     ('operating_unit_ids', 'in', rec.operating_unit_dest_id.ids)
                # ])
                # product_category = self.env['product.category'].search([('id', '=', rec.service_order_id.product_category.id)],limit=1)
                product_categories = rec.service_order_id.product_category
                workload_record_id = self.env['engineer.work.load'].search([
                    ('group_id', '=', group_id.id), ('department', '=', rec.operating_unit_dest_id.id),
                    ('is_active', '=', True),('product_category_id','in', product_categories.ids)
                ])
                engineers = self.env['res.users'].search([
                    ('employee_id.product_category_id', 'in', product_categories.ids),
                    ('operating_unit_ids', 'in', rec.operating_unit_dest_id.id),
                    ('groups_id', '=', group_id.id)  # Corrected group filtering
                ])

                # For newly Condition Added For Certification Check into Auto Assign Engineer(QA)
                so_eng_certification_ids = rec.service_order_id.certification_ids
                employee_record = self.env['hr.employee'].search([('certification_ids','in',so_eng_certification_ids.ids)])

                engineers = set(engineers.ids) & set(employee_record.mapped('user_id.id'))
                engineers = self.env['res.users'].search([('id','in',engineers)])



                if workload_record_id.is_attendance_wise_assign:
                    engineer_employee_ids = engineers.mapped('employee_id').ids
                    attendances = self.env['hr.attendance'].sudo().search([
                            ('employee_id', 'in', engineer_employee_ids),
                            ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
                        ])
                    engineers = engineers.filtered(lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)

                engineer_assign_free_dict = {}
                for engineer in engineers:
                    engineer_assign_lines = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', engineer.id)])
                    engineer_assign_lines = engineer_assign_lines.filtered(
                        lambda x: x.engineer_id.order_id.product_category.id == rec.service_order_id.product_category.id
                        and x.engineer_id.order_id.departments.id == rec.service_order_id.departments.id
                        and x.engineer_id.order_id.state == 'confirm' and x.engineer_id.order_id.repair_status1.repair_status == 'Assigned')

                    qa_complete_lines = self.env['assign.qa.engineer.line'].search(
                        [('engineer_name', '=', engineer.id), ('repair_status_id.repair_status', '=', 'Ready To Deliver')])
                    completed_qa = len(qa_complete_lines)
                    total_assign_count = len(engineer_assign_lines)
                    engineer_assign_free_dict[engineer.id] = {
                        'complete': completed_qa,
                        'assigned': total_assign_count,
                        'free': workload_record_id.work_load - total_assign_count,
                    }
                engineer_assign_free_dict = {
                    k: v for k, v in engineer_assign_free_dict.items() if v['free'] > 0
                }
                # sorted_engineers_free_dict = dict(sorted(engineer_assign_free_dict.items(), key=lambda item: item[1][0], reverse=True))
                sorted_engineers_free_dict = dict(sorted(engineer_assign_free_dict.items(), key=lambda item: item[1]['complete'], reverse=True))


                # common_engineer_ids = list(set(user_ids.ids) & set(engineer_ids.user_ids.ids))

                # Function Return Total Working History of Engineer( 0-> Total Work, 1-> Employee_id)
                # if common_engineer_ids:
                #     result = self.finding_total_engineer_done_work(common_engineer_ids)
                # else:
                #     result = []

                # if engineer_ids:
                #     assign_engineer_line_ids = self.env['assign.qa.engineer.line'].search(
                #         [('engineer_name', 'in', common_engineer_ids)])
                #     engineer_vals = {}
                #     if assign_engineer_line_ids:
                #         for line in assign_engineer_line_ids:
                #             service_order_ids = self.env['assign.qa.engineer'].search([
                #                 ('assign_qa_engineer_lines_ids', '=', line.id)
                #             ]).order_id
                #
                #             if line.engineer_name.id not in engineer_vals:
                #                 engineer_vals[line.engineer_name.id] = len(service_order_ids)
                #             else:
                #                 engineer_vals[line.engineer_name.id] += len(service_order_ids)
                # else:
                #     continue
                #
                # result_dict = {row[1]: row[0] for row in result}
                # workload_dict = {user.id: user.work_load for engineer in engineer_ids for user in
                #                  engineer.user_ids}
                #
                # # key: complete_work, assigned_work, workload
                # combined_dict = {
                #     key: [result_dict.get(key, 0), engineer_vals[key], workload_dict.get(key, 0)]
                #     for key in engineer_vals
                # }
                # keys_to_delete = []
                # # Delete these full record key which do not have workload
                # for keys, vals in combined_dict.items():
                #     now_assign = vals[1] - vals[0]
                #     if now_assign >= vals[2]:
                #         keys_to_delete.append(keys)
                # for key in keys_to_delete:
                #     del combined_dict[key]
                # sorted_combined_dict = dict(
                #     sorted(combined_dict.items(), key=lambda item: item[1][0], reverse=True))
                # # sorted_engineer_vals = rec.valid_engineer(engineer_vals, common_engineer_ids)
                if sorted_engineers_free_dict:
                    chosen_engineer = next(iter(sorted_engineers_free_dict))
                else:
                    chosen_engineer = False
                qa_assign_repair_status = self.env['repair.status'].search([
                    ('repair_status', '=ilike', 'QA Assigned%'),
                    ('transection_type', '=',
                     self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                ])
                val_list = {}
                # for so_id, engineer_id in zip(rec.service_order_id,sorted_engineer_vals):
                so_id = rec.service_order_id
                quality_assurance_id = self.env['quality.assurance'].search([
                    ('order_id', '=', so_id.id),
                    ('repair_status_id', '=', so_id.repair_status1.id)
                ], limit=1, order="id desc")
                diagnosis_repair_id = self.env['diagnosis.repair'].search([
                    ('order_id', '=', so_id.id),
                    ('repair_status_id', '=', so_id.repair_status1.id)
                ],limit=1)
                if so_id.repair_status1.repair_status in ['Ready For QC'] and sorted_engineers_free_dict:
                    # quality_assurance_id = self.env['quality.assurance'].search([
                    #     ('order_id', '=', so_id.id),
                    #     ('repair_status_id', '=', so_id.repair_status1.id)
                    # ])
                    # diagnosis_repair_id = self.env['diagnosis.repair'].search([
                    #     ('order_id', '=', so_id.id),
                    #     ('repair_status_id', '=', so_id.repair_status1.id)
                    # ])
                    if chosen_engineer:
                        val_list = {
                            'order_id': so_id.id,
                            'picking_id': rec.id,
                            'quality_id': quality_assurance_id.id,
                            'diagnosis_repair_id': diagnosis_repair_id.id,
                            'assign_qa_engineer_lines_ids': [(0, 0, {
                                'order_id': so_id.id,
                                'engineer_name': chosen_engineer,
                                'repair_status_id': qa_assign_repair_status.id,
                            })]
                        }
                    else:
                        val_list = {
                            'order_id': so_id.id,
                            'picking_id': rec.id,
                            'quality_id': quality_assurance_id.id,
                            'diagnosis_repair_id': diagnosis_repair_id.id,
                            'assign_qa_engineer_lines_ids': [(0, 0, {
                                'order_id': so_id.id,
                                'engineer_name': False,

                            })]
                            # 'repair_status_id': qa_assign_repair_status.id,
                        }
                    assign_id = self.env['assign.qa.engineer'].create(val_list)
                    if assign_id:
                        assign_id.set_engineer_domain()
                        repair_status = self.env['repair.status'].search([
                            ('repair_status', '=ilike', 'QA Assigned%'),
                            ('transection_type', '=',
                             self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                        ])
                        rec.service_order_id.write({'repair_status1': repair_status.id})
                    else:
                        continue



    # @api.onchange('destination_type','transfer_to_branch', 'branch_id')
    @api.onchange('destination_type', 'branch_id')
    def onchange_destination_type(self):
        for rec in self:
            # if rec.destination_type.repair_status == 'Transfer To Branch' and rec.transfer_to_branch:
            #     operating_unit = self.env['operating.unit'].search([('is_fd_dept','=',True)],limit=1)
            #     rec.operating_unit_dest_id = operating_unit.id
            #     # user_record = self.env['res.users'].search([('branch_id','=',rec.transfer_to_branch.id),('groups_id', '=', [self.env.ref('usl_service_erp.group_so_executive').id])])
            #
            # if rec.destination_type.repair_status == 'Transfer To Branch' and rec.transfer_to_branch:
            #     operating_unit = self.env['operating.unit'].search([('is_fd_dept', '=', True)],limit=1)
            #     rec.operating_unit_dest_id = operating_unit.id


            # For Auto set Operation Type
            user_branch = rec.branch_id
            user = self.env.user
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', user_branch.id),('company_id', '=', user.company_id.id),
                ('is_returnable_warehouse', '=', True),('operating_unit_id','=',None)
            ], limit=1)
            picking_type = self.env['stock.picking.type'].search([('warehouse_id', '=', warehouse_data.id),('code', '=', 'internal')], limit=1)
            if rec.destination_type.repair_status == 'Transfer To Branch':
                rec.picking_type_id = picking_type.id
                rec.transfer_to_branch= False

    # @api.onchange('destination_type','transfer_to_branch', 'branch_id')
    @api.onchange('destination_type', 'transfer_to_branch')
    def onchange_destination_type(self):
        for rec in self:
            if rec.destination_type.repair_status == 'Transfer To Branch' and rec.transfer_to_branch:
                operating_unit = self.env['operating.unit'].search([('is_fd_dept','=',True)],limit=1)
                rec.operating_unit_dest_id = operating_unit.id
                # user_record = self.env['res.users'].search([('branch_id','=',rec.transfer_to_branch.id),('groups_id', '=', [self.env.ref('usl_service_erp.group_so_executive').id])])

            if rec.destination_type.repair_status == 'Transfer To Branch' and rec.transfer_to_branch:
                operating_unit = self.env['operating.unit'].search([('is_fd_dept', '=', True)],limit=1)
                rec.operating_unit_dest_id = operating_unit.id

            if rec.destination_type.repair_status == 'Transfer To QC Department' and rec.transfer_to_branch:
                operating_unit = self.env['operating.unit'].sudo().search(
                                    [('name', '=like', 'QC%'),('is_fd_dept','=',False)],limit=1)
                rec.operating_unit_dest_id = operating_unit.id




    # @api.onchange('location_dest_id')
    # def onchange_location_dest_id(self):
    #     for rec in self:
    #         if rec.location_dest_id:
    #


    # @api.onchange('partner_id')
    # def onchange_partner_id(self):
    #     # rec = super(InheritStockPickingCus,self).onchange_partner_id()
    #     for rec in self:
    #         if rec.partner_id and rec.transfer_to_branch:
    #             warehouse_record = self.env['stock.warehouse'].search([('stock_type','=',rec.picking_type_id.warehouse_id.stock_type.id),('branch_id','=',rec.transfer_to_branch.id),('operating_unit_id','=',None)])
    #             picking_type_record = self.env['stock.picking.type'].search([('warehouse_id','=',warehouse_record.id),('code','=','internal')])
    #             rec.location_dest_id = picking_type_record.default_location_dest_id.id
    #     # return rec

    def button_validate(self):
        res = super(InheritStockPickingCus, self).button_validate()
        for rec in self:
            if rec.picking_delivery:
                for line in self.move_line_ids_without_package:
                        line.quantity = line.product_uom_qty if line.quantity==0 else line.quantity
            if rec.state == 'done':
                if rec.picking_delivery and rec.picking_type_code == 'outgoing':
                    repair_status = self.env['repair.status'].search([
                        ('repair_status', '=ilike', 'Closed/Delivered%'),
                        ('transection_type', '=',
                         self.env['transection.type'].search([('name', '=ilike', 'Closed/Delivered%')]).id)
                    ])
                    for so_id in rec.service_ids:
                        if so_id.repair_status1.id == repair_status.id:
                            if so_id.so_reopen and so_id.reopen_times > 0:
                                so_id.reopen_state = 'draft'

                for so_rec in rec.service_order_id:
                    # Update the Current Department
                    if rec.destination_type.repair_status == 'Transfer To Branch':
                        if rec.transfer_to_branch.id != so_rec.so_created_branch.id:
                            so_rec.current_department = so_rec.departments.id
                        elif rec.transfer_to_branch.id == so_rec.so_created_branch.id:
                            so_rec.current_department = so_rec.origin_department.id
                    else:
                        so_rec.current_department = rec.operating_unit_dest_id.id

                # For QA Return Repair Status Changed to Initial
                if rec.destination_type.repair_status == 'Transfer From QC Department(QA Return)':
                    repair_status = self.env['repair.status'].search([('repair_status','=','Pending/ In Progress')])
                    rec.service_order_id.repair_status1 = repair_status.id

                # After order transfer assign Engineer based on their priority.

                if rec.service_order_id and rec.custom_operation_transfer:
                    self.diagnosis_repair_auto_assign_engineer()

                # Same as for QC transfer
                if rec.service_order_id and rec.qa_transfer:
                    self.qa_auto_assign_engineer()
                                # val_list = {
                                #     'order_id': so_id.id,
                                #     'picking_id': rec.id,
                                #     'quality_id': quality_assurance_id.id,
                                #     'diagnosis_repair_id': diagnosis_repair_id.id,
                                #     'assign_qa_engineer_lines_ids': [(0, 0, {
                                #         'order_id': so_id.id,
                                #         # 'engineer_name': chosen_engineer,
                                #         'repair_status_id': qa_assign_repair_status.id,
                                #     })]
                                # }

        return res

    def action_assign(self):
        for rec in self:
            origin = rec.origin or ''
            if rec.picking_delivery or origin.startswith('Return of SOR'):
                for line in self.move_ids_without_package:
                    if line.imei_no:
                        line.lot_ids = [(5, 0, 0)]
                        lot = self.env['stock.lot'].search([
                            ('name', '=', line.imei_no),
                            ('product_id', '=', line.product_id.id),
                            ('ref', '!=', 'defective serial no')
                        ], limit=1)
                        line.lot_ids = [(6, 0, lot.ids)] if lot else False
                        # line.quantity = line.product_uom_qty
                    elif line.serial_no:
                        line.lot_ids = [(5, 0, 0)]
                        lot = self.env['stock.lot'].search([
                            ('name', '=', line.serial_no),
                            ('product_id', '=', line.product_id.id),
                            ('ref', '!=', 'defective serial no')
                        ], limit=1)
                        line.lot_ids = [(6, 0, lot.ids)] if lot else False
            return super(InheritStockPickingCus,self).action_assign()


    def _action_assign(self):
        """Skip quant-based availability check for custom operations."""
        if self.picking_delivery:
            for line in self.move_ids_without_package:
                if line.imei_no:
                    line.lot_ids=[(5,0,0)]
                    lot = self.env['stock.lot'].search([
                        ('name', '=', line.imei_no),
                        ('product_id', '=', line.product_id.id),
                        ('ref', '!=', 'defective serial no')
                    ], limit=1)
                    line.lot_ids = [(6, 0, lot.ids)] if lot else False
                    line.quantity=line.product_uom_qty
        custom_pickings = self.filtered(
            lambda p: p.picking_delivery
        )
        normal_pickings = self - custom_pickings

        # For custom pickings: force assign without checking stock.quant
        for picking in custom_pickings:
            picking._force_assign_moves()

        # Normal pickings go through standard flow
        if normal_pickings:
            super(InheritStockPickingCus, normal_pickings)._action_assign()

    def _force_assign_moves(self):
        """Force all move lines to assigned state without quant check."""
        for move in self.move_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
            move._force_assign()
        self.write({'state': 'assigned'})


class InheritStockMoveCus(models.Model):
    _inherit = "stock.move"
    _description = "Inherit Stock Move"

    name = fields.Char(string="Name", default='name')
    part_number = fields.Many2one('product.part_number', related='product_id.part_number_id', string="Part Number")
    is_issue_to_engineer = fields.Boolean(string="Is Issue to Engineer", default=False)
    engineer_id = fields.Many2one('res.users', string="Engineer MV",
                                  default=lambda self: self._get_default_engineer_id(), store=True)
    product_tracking = fields.Selection(related='product_id.tracking')
    available_product_quantity = fields.Float(string="Available Quantity",
                                              compute="_compute_available_product_quantity", default=0)
    total_reserved_quantity = fields.Integer(string="Total Reserved Quantity", default=0, )
    return_quantity = fields.Integer(string="Return Quantity", default=0)
    serial_number = fields.Many2many('stock.lot', string='Serial/Lot Number',
                                     domain="[('id','in', default_serial_numbers)]")
    default_serial_numbers = fields.Many2many('stock.lot', string='Default Serial/Lot Number',
                                              compute="_compute_default_serial_numbers")

    def action_show_details(self):
        for rec in self:
            ret_value = super(InheritStockMoveCus, self).action_show_details()
            if rec.picking_code == "internal" and rec.picking_id.is_request_requisition == True:
                ret_value['context']['show_lots_m2o'] = True
                ret_value['context']['show_lots_text'] = False
            return ret_value

    def _get_default_engineer_id(self):
        if self.picking_id.picking_engineer_id:
            self.engineer_id = self.picking_id.picking_engineer_id.id

    @api.depends('product_id')
    def _compute_available_product_quantity(self):
        for rec in self:
            rec.available_product_quantity=0
            if rec.picking_id.is_issue_to_engineer_pic or rec.picking_id.picking_custom or rec.picking_id.normal_transfer:
                # for rec in self:
                if not rec.picking_id.location_id:
                    raise ValidationError(_("No Location ID Given"))
                quants = self.env['stock.quant'].sudo().search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id', '=', rec.picking_id.location_id.id),
                    ])

                # Calculate available quantity
                rec.available_product_quantity = sum(quant.quantity - quant.reserved_quantity for quant in quants)
        # else:
        #     self.available_product_quantity = 0

    @api.depends('product_id')
    def _compute_default_serial_numbers(self):
        for rec in self:
            if rec.product_id.tracking != 'none':
                move_ids = rec.env['stock.move'].search(
                    [('engineer_id', '=', rec.engineer_id.id), ('company_id', '=', rec.env.company.id),
                     ('product_id', '=', rec.product_id.id)]).ids
                lot_ids = rec.env['stock.move.line'].search([('move_id', 'in', move_ids)]).mapped('lot_id')
                rec.default_serial_numbers = rec.env['stock.quant'].search(
                    [('lot_id', 'in', lot_ids.ids), ('reserved_quantity', '>', 0)]).mapped('lot_id')
            else:
                rec.default_serial_numbers = []

    @api.onchange('return_quantity')
    def _onchange_return_quantity(self):
        if self.return_quantity > self.total_reserved_quantity:
            raise ValidationError(_("Quantity cannot be greater than total reserved quantity"))

    @api.onchange('serial_number')
    def _onchange_serial_number(self):
        if self.serial_number:
            self.return_quantity = len(self.serial_number)

    # @api.depends('picking_id.picking_engineer_id')
    # def _compute_engineer_id(self):
    #     for move in self:
    #         if move.picking_id:
    #             move.engineer_id = move.picking_id.picking_engineer_id.id
    #         else:
    #             move.engineer_id = False

    @api.onchange('product_id')
    def _onchange_product_id(self):
        if self.product_id and self.picking_id.picking_type_id.sequence_code == 'ISSUER' and self.engineer_id:
            # For ISSUE record
            total_issue_quantity = 0
            total_issuer_quantity = 0
            operations_type_ids_issue = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                 ('sequence_code', '=', 'ISSUE')]).ids
            picking_ids_issue = self.env['stock.picking'].search(
                [('company_id', '=', self.env.company.id), ('state', '!=', 'cancel'),
                 ('picking_type_id', 'in', operations_type_ids_issue)]).ids
            result_issue = self.env['stock.move'].search([
                ('product_id', '=', self.product_id.id),
                ('engineer_id', '=', self.engineer_id.id),
                ('location_id', '=', self.location_id.id),
                ('company_id', '=', self.env.company.id),
            ])
            # ('picking_id', 'in', picking_ids_issue)

            if result_issue:
                total_issue_quantity = sum(result_issue.mapped('product_uom_qty'))
            # For ISSUER Record
            operations_type_ids = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                 ('sequence_code', '=', 'ISSUER')]).ids
            picking_ids = self.env['stock.picking'].search(
                [('company_id', '=', self.env.company.id), ('state', '!=', 'cancel'),
                 ('picking_type_id', 'in', operations_type_ids)]).ids
            result = self.env['stock.move'].search([
                ('product_id', '=', self.product_id.id),
                ('engineer_id', '=', self.engineer_id.id),
                ('location_id', '=', self.location_id.id),
                ('company_id', '=', self.env.company.id),
            ])
            # ('picking_id', 'in', picking_ids_issue)

            if result:
                total_issuer_quantity = sum(result.mapped('return_quantity'))

            self.product_uom_qty = 0
            self.total_reserved_quantity = total_issue_quantity - total_issuer_quantity

    @api.onchange('return_quantity')
    def _onchange_return_quantity(self):
        if self.return_quantity > self.total_reserved_quantity:
            raise ValidationError("Return Quantity can Not be Greater Then Reserved Quantity")

    def _force_assign(self):
        """Create move lines directly without quant reservation."""
        self.write({'state': 'assigned'})

        for move in self:
            if not move.move_line_ids:
                # Create move line directly bypassing quant
                self.env['stock.move.line'].create({
                    'move_id': move.id,
                    'product_id': move.product_id.id,
                    'product_uom_id': move.product_uom.id,
                    'location_id': move.location_id.id,
                    'location_dest_id': move.location_dest_id.id,
                    'quantity': move.product_uom_qty,
                    'lot_id': move.move_line_ids[:1].lot_id.id or False,
                    'picking_id': move.picking_id.id,
                })

    def _action_assign(self, force_qty=False):
        """Bypass quant check for custom operation moves."""
        custom_moves = self.filtered(
            lambda m: m.picking_id.picking_delivery
        )
        normal_moves = self - custom_moves

        # Force assign custom moves
        if custom_moves:
            custom_moves._force_assign()

        # Normal flow for rest
        if normal_moves:
            return super(InheritStockMoveCus, normal_moves)._action_assign(force_qty=force_qty)

class InheritStockQuantCus(models.Model):
    _inherit = "stock.quant"
    _description = "Inherit Stock Quant"

    # engineer_id = fields.Many2one('res.users', string="Engineer")
    def _update_available_quantity(self, product_id, location_id, quantity=False, reserved_quantity=False, lot_id=None, package_id=None, owner_id=None, in_date=None):

        # Trace back to picking via move line context
        picking = self._get_picking_from_context()

        if picking:  # your custom field
            return 0.0, in_date or datetime.now()

        return super()._update_available_quantity(
            product_id, location_id, quantity=quantity,
            lot_id=lot_id, package_id=package_id,
            owner_id=owner_id, in_date=in_date,reserved_quantity=reserved_quantity
        )

    def _get_picking_from_context(self):
        """Retrieve picking from context if passed, Only picking id pass for sot and sod"""
        picking_id = self.env.context.get('picking_id')
        if picking_id:
            moves = picking_id.move_ids_without_package
            if moves and any(m.order_id or m.so_reference for m in moves):
                return self.env['stock.picking'].browse(picking_id)
        return self.env['stock.picking']

    # def _update_reserved_quantity(self, product_id, location_id, quantity, lot_id=None, package_id=None, owner_id=None, strict=True):
    #     """Skip reservation check for custom pickings."""
    #     picking_id = self.env.context.get('picking_id')
    #     if picking_id:
    #         if picking_id.picking_delivery:
    #             return self.env['stock.quant']  # skip reservation
    #
    #     return super()._update_reserved_quantity(
    #         product_id, location_id, quantity,
    #         lot_id=lot_id, package_id=package_id,
    #         owner_id=owner_id, strict=strict
    #     )

class StockMoveLine(models.Model):
        _inherit = 'stock.move.line'

        def _action_done(self):
            for line in self:
                # is_onsite = False
                # if line.move_id and line.move_id.order_id and line.move_id.order_id.service_type:
                #     if line.move_id.order_id.service_type.is_onsite:
                #         is_onsite = True
                # if is_onsite:
                #     continue
                if line.product_id.tracking=='serial' and (line.picking_id.custom_operation_transfer or line.picking_id.custom_operation_receive or line.picking_id.picking_delivery or line.picking_id.qa_transfer):
                    get_stock_quant_data=self.env['stock.quant'].search([('lot_id','=',line.lot_id.id),('location_id','=',line.location_id.id)])
                    if get_stock_quant_data:
                        for quant in get_stock_quant_data:
                            query="""update stock_quant set lot_id=null where id = {}""".format(quant.id)
                            self._cr.execute(query=query)
                            query = """delete from stock_quant where id = {}""".format(quant.id)
                            self._cr.execute(query=query)

                    picking_id = line.picking_id
                    return super(StockMoveLine, self.with_context(picking_id=picking_id))._action_done()
                else:
                    return super(StockMoveLine,self)._action_done()

        # def _synchronize_quant(self, quantity, location, action="available", in_date=False, **quants_value):
        #     """Inject picking_id into context so _update_available_quantity can read it."""
        #     picking = self.picking_id
        #     if picking and (picking.custom_operation_transfer or picking.custom_operation_receive):
        #         # ✅ Inject picking_id here — this is the last point before quant update
        #         return super(
        #             StockMoveLine,
        #             self.with_context(picking_id=picking.id)
        #         )._synchronize_quant(quantity, location, action=action, in_date=in_date, **quants_value)
        #
        #     return super()._synchronize_quant(quantity, location, action=action, in_date=in_date, **quants_value)


# class StockMove(models.Model):
#     _inherit = 'stock.move'
#
    # def _force_assign(self):
    #     """Create move lines directly without quant reservation."""
    #     self.write({'state': 'assigned'})
    #
    #     for move in self:
    #         if not move.move_line_ids:
    #             # Create move line directly bypassing quant
    #             self.env['stock.move.line'].create({
    #                 'move_id': move.id,
    #                 'product_id': move.product_id.id,
    #                 'product_uom_id': move.product_uom.id,
    #                 'location_id': move.location_id.id,
    #                 'location_dest_id': move.location_dest_id.id,
    #                 'quantity': move.product_uom_qty,
    #                 'lot_id': move.move_line_ids[:1].lot_id.id or False,
    #                 'picking_id': move.picking_id.id,
    #             })
    #
    # def _action_assign(self, force_qty=False):
    #     """Bypass quant check for custom operation moves."""
    #     custom_moves = self.filtered(
    #         lambda m: m.picking_id.picking_delivery
    #     )
    #     normal_moves = self - custom_moves
    #
    #     # Force assign custom moves
    #     if custom_moves:
    #         custom_moves._force_assign()
    #
    #     # Normal flow for rest
    #     if normal_moves:
    #         return super(StockMove, normal_moves)._action_assign(force_qty=force_qty)


