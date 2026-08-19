from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime


class EngineerWorkLoadConfig(models.Model):
    _name = 'engineer.work.load'
    _description = 'Engineer Work Load Configration'
    _rec_name = 'group_id'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    @api.constrains('company_id', 'branch_id', 'department_id', 'product_category_id')
    def _check_duplicate_category(self):
        for record in self:
            # Get records with the same company, branch, and department
            domain = [
                ('group_id','=',self.group_id.id),
                ('company_id', '=', record.company_id.id),
                ('branch_id', '=', record.branch_id.id),
                ('department', '=', record.department.id),
                ('id', '!=', record.id),
            ]
            existing_records = self.search(domain)

            # Check for overlapping categories
            existing_categories = set(
                cat.id for rec in existing_records for cat in rec.product_category_id
            )
            new_categories = set(record.product_category_id.ids)
            if existing_categories & new_categories:
                raise ValidationError(
                    "Duplicate categories are not allowed for the same company, branch, and department."
                )

    def get_category_id(self):
        category_id = self.env['ir.module.category'].search([('name', '=like', 'Service Order%')], order='id')[0]
        return category_id.id

    group_category_id = fields.Many2one('ir.module.category', default=lambda x: x.get_category_id())
    group_id = fields.Many2one('res.groups', string='Name', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda x: x.env.company.id, string='Company', tracking=True)
    branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    is_active = fields.Boolean(default=True, string='Active', tracking=True)
    work_load = fields.Integer(string='Assign Work Load', tracking=True)
    user_ids = fields.Many2many('res.users', 'engineer_work_load_rels', string='Engineers', tracking=True)
    department = fields.Many2one('operating.unit', string='Department', required=True, tracking=True)
    product_category_id = fields.Many2one('product.category', string='Product Category',required=True, tracking=True)
    is_attendance_wise_assign = fields.Boolean(string="IS Attendance Wise Assign", tracking=True)
    is_certification_wise_assign = fields.Boolean(string="IS Certification Wise Assign", tracking=True)
    # @api.onchange('group_category_id', 'branch_id', 'company_id', 'department')
    # def _onchange_filter_and_assign_users(self):
    #     for rec in self:
    #         domain = []
    #         if rec.group_category_id:
    #             group_id = self.env['res.groups'].search(
    #                 [('category_id', 'in', rec.group_category_id.ids), ('name', 'like', '%Engineer%')])
    #             domain.append(('groups_id', 'in', group_id.ids))
    #         if rec.branch_id:
    #             domain.append(('branch_id', '=', rec.branch_id.id))
    #         if rec.company_id:
    #             domain.append(('company_id', '=', rec.company_id.id))
    #         if rec.department:
    #             domain.append(('operating_unit_ids', 'in', rec.department.ids))
    #
    #
    #         users = self.env['res.users'].search(domain)
    #         self.user_ids = [(6, 0, users.ids)]



    # @api.onchange('work_load')
    # def _onchange_work_load(self):
    #     if self.work_load > 0:
    #         for user in self.user_ids:
    #             user.write({
    #                 'work_load': self.work_load,
    #             })
    #             if user.work_load < self.work_load:
    #                 blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
    #                 diagnosis_blank_eng_record = blank__eng_record.filtered(
    #                     lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in Diagnosis
    #                 blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
    #                 qa_blank_eng_record = blank__eng_record_qa.filtered(
    #                     lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in QA
    #                 operating_unit_ids = user.operating_unit_ids
    #                 allocate_success = False
    #
    #                 # For QA Engineer Assign
    #                 group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
    #                 if qa_blank_eng_record and group_id_qa.id == self.group_id.id:
    #                     engineer_ids = self.env['engineer.work.load'].search([
    #                         ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
    #                         ('is_active', '=', True)
    #                     ])
    #                     can_allocate_qa = user.id in engineer_ids.user_ids.ids
    #                     if can_allocate_qa and not allocate_success:
    #                         for record in qa_blank_eng_record:
    #                             if blank__eng_record > 0:
    #                                 record.write({
    #                                     'engineer_name': user.id,
    #                                 })
    #                                 blank__eng_record = -1
    #                         allocate_success = True
    #
    #                 # For Service Order Assign
    #                 group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
    #                 if diagnosis_blank_eng_record and group_id_service.id == self.group_id.id and blank__eng_record:
    #
    #                     engineer_ids = self.env['engineer.work.load'].search([
    #                         ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
    #                         ('is_active', '=', True)
    #                     ])
    #                     can_allocate = user.id in engineer_ids.user_ids.ids
    #                     if can_allocate and not allocate_success:
    #                         for record in diagnosis_blank_eng_record:
    #                             if blank__eng_record > 0:
    #                                 record.write({
    #                                     'engineer_name': user.id,
    #                                 })
    #                                 blank__eng_record = -1

    # @api.onchange('group_id')
    # def _onchange_group_id(self):
    #     if self.group_id:
    #         exist_group_id = self.search([('group_id', '=', self.group_id.id)])
    #         if exist_group_id:
    #             raise ValidationError(f'Selected {self.group_id.name} already exist!!')


    def assign_engineer_on_new_workload_setup(self,user_rec=None,new_blank_workload=None):
        for rec in self:
            blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
            diagnosis_blank_eng_record = blank__eng_record.filtered(
                lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in Diagnosis
            blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
            qa_blank_eng_record = blank__eng_record_qa.filtered(
                lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in QA
            operating_unit_ids = user_rec.operating_unit_ids
            allocate_success = False

            # For QA Engineer Assign
            group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
            if qa_blank_eng_record and group_id_qa.id == rec.group_id.id and new_blank_workload:
                engineer_ids = self.env['engineer.work.load'].search([
                    ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
                    ('is_active', '=', True), ('product_category_id', 'in', self.product_category_id.ids)
                ])
                can_allocate_qa = user_rec.id in engineer_ids.user_ids.ids

                if can_allocate_qa and not allocate_success:
                    for record in qa_blank_eng_record:
                        product_category = record.engineer_id.order_id.product_category.id
                        product_category = self.env['product.category'].search([('id', '=', product_category)])
                        repair_status = self.env['repair.status'].search([
                            ('repair_status', '=ilike', 'QA Assigned%'),
                            ('transection_type', '=',
                             self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                        ])
                        if new_blank_workload > 0 and product_category.id in self.product_category_id.ids:
                            record.write({
                                'engineer_name': user_rec.id,
                            })
                            new_blank_workload -= 1

                            record.order_id.write({'repair_status1':repair_status.id})
                    allocate_success = True

            # For Service Order Assign
            group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
            if diagnosis_blank_eng_record and group_id_service.id == self.group_id.id and new_blank_workload:

                engineer_ids = self.env['engineer.work.load'].search([
                    ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
                    ('is_active', '=', True), ('product_category_id', 'in', self.product_category_id.ids)
                ])
                can_allocate = user_rec.id in engineer_ids.user_ids.ids
                if can_allocate:
                    for record in diagnosis_blank_eng_record:
                        product_category = record.engineer_id.order_id.product_category.id
                        product_category = self.env['product.category'].search([('id', '=', product_category)])
                        if new_blank_workload > 0 and product_category.id in self.product_category_id.ids:
                            record.write({
                                'engineer_name': user_rec.id,
                            })
                            new_blank_workload -= 1


    # If new user add then this group add these users and workload setup howay auto assign hosse..
    # @api.model
    # def create(self, vals_list):
    #     print('********')
    #     res = super(EngineerWorkLoadConfig, self).create(vals_list)
    #     for rec in res:
    #         if 'group_id' in vals_list and vals_list.get('group_id'):
    #             group_id = self.env['res.groups'].search([('id', '=', vals_list.get('group_id'))])
    #             group_id.update({
    #                 'users': [(4, user_id) for user_id in rec.user_ids.ids],
    #             })
    #         if 'user_ids' in vals_list:
    #             for user in rec.user_ids:
    #                 # user.write({
    #                 #     'work_load': self.work_load,
    #                 # })
    #                 user_rec = self.env['res.users'].search([('id','=',user.id)])
    #                 new_blank_workload = self.work_load
    #                 self.assign_engineer_on_new_workload_setup(user_rec=user_rec,new_blank_workload=new_blank_workload)
    #     return res


    def write(self, vals):
        # for rec in self:
        #     if rec.group_id:
        #         users = []
        #         if 'user_ids' in vals:
        #             if vals['user_ids'][0][0] == 6:
        #                 if len(set(vals['user_ids'][0][2])) > len(set(rec.user_ids.ids)):
        #                     users = list(set(vals['user_ids'][0][2]) - set(rec.user_ids.ids))
        #                 else:
        #                     users = list(set(rec.user_ids.ids) - set(vals['user_ids'][0][2]))
        #         if users:
        #             query = """SELECT EXISTS (
        #                     SELECT 1
        #                     FROM engineer_work_load_rels
        #                     WHERE engineer_work_load_id = %s
        #                       AND res_users_id in %s
        #                     ) AS data_exists; """
        #             self._cr.execute(query, (rec.id, tuple(users)))
        #             exist_data = self._cr.fetchall()
        #             if exist_data[0][0] == True:
        #                 rec.group_id.write({
        #                     'users': [(3, user) for user in users]
        #                 })
        #             else:
        #                 rec.group_id.update({
        #                     'users': [(4, user) for user in users]
        #                 })
        #     if 'user_ids' in vals:
        #         all_user_ids = vals['user_ids'][0][2]
        #         existing_user_ids = rec.user_ids.ids
        #         new_user_ids = set(all_user_ids) - set(existing_user_ids)
        #         new_user_ids = list(new_user_ids)
        #         for user in new_user_ids:
        #             user_rec = self.env['res.users'].search([('id', '=', user)])
        #             user_workload  = user_rec.work_load
        #             new_blank_workload  = user_workload
        #
        #             self.assign_engineer_on_new_workload_setup(user_rec=user_rec, new_blank_workload=new_blank_workload)

        prev_workload = self.work_load
        record = super(EngineerWorkLoadConfig, self).write(vals)
        if 'work_load' in vals:

            if prev_workload < self.work_load:
                new_blank_workload = self.work_load - prev_workload  # Newly added workload for each person
                # self.assign_engineer_on_new_workload_setup(user_rec=user_rec, new_blank_workload=new_blank_workload)

                blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
                diagnosis_blank_eng_record = blank__eng_record.filtered(
                    lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments == self.department
                              and x.engineer_id.order_id.product_category.id == self.product_category_id.id)  # Final All Without Eng Lines in Diagnosis

                blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
                qa_blank_eng_record = blank__eng_record_qa.filtered(
                    lambda x: x.engineer_id.order_id and x.engineer_id.order_id.departments == self.department
                              and x.engineer_id.order_id.product_category == self.product_category_id.name)  # Final All Without Eng Lines in QA
                #

                service_engineer = self.env['res.users'].search([('default_operating_unit_id','=',self.department.id)])
                engineer = service_engineer.filtered(lambda x: self.product_category_id.id in x.employee_id.product_category_id.ids
                                                     and self.group_id in x.groups_id)
                if self.is_attendance_wise_assign:
                    engineer_employee_ids = engineer.mapped('employee_id').ids
                    attendances = self.env['hr.attendance'].search([
                        ('employee_id', 'in', engineer_employee_ids),
                        ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
                    ])
                    engineer = engineer.filtered(lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)

                can_assign_workload_count = len(engineer) * new_blank_workload
                # if can_assign_workload_count > 0:
                count = 0
                sr_eng_count = 0
                if diagnosis_blank_eng_record and can_assign_workload_count > 0 and engineer:
                    for assign_eng_rec in diagnosis_blank_eng_record:
                        repair_status = self.env['repair.status'].search([
                            ('repair_status', '=ilike', 'Assigned%'),
                            ('transection_type', '=',
                             self.env['transection.type'].search([('name', '=ilike', 'Assigned%')]).id)
                        ])
                        if engineer and engineer[sr_eng_count] and can_assign_workload_count > 0:
                            parent_record = assign_eng_rec.engineer_id  # Get the parent (assign.engineer.details)
                            if parent_record:
                                # Write to the child records through the parent
                                parent_record.write({
                                    'assign_engineer_lines_ids': [
                                        (1, assign_eng_rec.id, {'engineer_name': engineer[sr_eng_count].id,})],
                                    'order_id.repair_status1': repair_status.id,
                                })
                            can_assign_workload_count -= 1
                            count += 1
                        if count == new_blank_workload:
                            engineer = engineer.filtered(lambda x: x.id != engineer[sr_eng_count].id)
                            sr_eng_count += 1
                            count = 0

                group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
                qa_engineer = self.env['res.users'].search([('default_operating_unit_id','=',self.department.id),('group_id','=',group_id_qa.id)])
                qa_engineer = qa_engineer.filtered(lambda x: self.product_category_id.id in x.employee_id.product_category_id.ids)
                if self.is_attendance_wise_assign:
                    engineer_employee_ids = qa_engineer.mapped('employee_id').ids
                    attendances = self.env['hr.attendance'].search([
                        ('employee_id', 'in', engineer_employee_ids),
                        ('check_in', '>=', datetime.combine(fields.Date.today(), datetime.min.time())),
                    ])
                    qa_engineer = qa_engineer.filtered(lambda eng: eng.employee_id.id in attendances.mapped('employee_id').ids)


                qa_eng_count = 0
                if qa_blank_eng_record and can_assign_workload_count > 0:
                    for assign_eng_rec in qa_blank_eng_record:
                        repair_status = self.env['repair.status'].search([
                            ('repair_status', '=ilike', 'QA Assigned%'),
                            ('transection_type', '=',
                             self.env['transection.type'].search([('name', '=ilike', 'QA Assigned%')]).id)
                        ])
                        if qa_engineer and qa_engineer[sr_eng_count] and can_assign_workload_count > 0:
                            assign_eng_rec.write({
                                'engineer_name':qa_engineer[sr_eng_count].id,
                            })
                            assign_eng_rec.order_id.write({'repair_status1': repair_status.id})
                            can_assign_workload_count -= 1
                            count += 1
                        if count == new_blank_workload:
                            qa_engineer = qa_engineer.filtered(lambda x: x.id != qa_engineer[qa_eng_count].id)
                            qa_eng_count += 1
                            count = 0




                # # operating_unit_ids = user.operating_unit_ids
                # allocate_success = False
                #
                # # For QA Engineer Assign
                # group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
                # if qa_blank_eng_record and group_id_qa.id == self.group_id.id and new_blank_workload:
                #     engineer_ids = self.env['engineer.work.load'].search([
                #         ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
                #         ('is_active', '=', True), ('product_category_id', 'in', self.product_category_id.ids)
                #     ])
                #     can_allocate_qa = user.id in engineer_ids.user_ids.ids
                #     if can_allocate_qa and not allocate_success:
                #         for record in qa_blank_eng_record:
                #             product_category = record.engineer_id.order_id.product_category
                #             product_category = self.env['product.category'].search([('name', '=ilike', product_category)])
                #             # if new_blank_workload > 0 and record.engineer_id.order_id.product_category.id in self.product_category_id.ids:
                #             if new_blank_workload > 0 and product_category.id in self.product_category_id.ids:
                #                 record.write({
                #                     'engineer_name': user.id,
                #                 })
                #                 new_blank_workload -=1
                #         allocate_success = True
                #
                # # For Service Order Assign
                # group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
                # if diagnosis_blank_eng_record and group_id_service.id == self.group_id.id and new_blank_workload:
                #
                #     engineer_ids = self.env['engineer.work.load'].search([
                #         ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
                #         ('is_active', '=', True),('product_category_id', 'in', self.product_category_id.ids)
                #     ])
                #     can_allocate = user.id in engineer_ids.user_ids.ids
                #     if can_allocate:
                #         for record in diagnosis_blank_eng_record:
                #             product_category = record.engineer_id.order_id.product_category
                #             product_category = self.env['product.category'].search([('name', '=ilike', product_category)])
                #             # if new_blank_workload > 0 and record.engineer_id.order_id.product_category.id in self.product_category_id.ids:
                #             if new_blank_workload > 0 and product_category.id in self.product_category_id.ids:
                #                 record.write({
                #                     'engineer_name': user.id,
                #                 })
                #                 new_blank_workload -=1

        return record


class InheritResUsers(models.Model):
    _inherit = 'res.users'
    _description = 'Engineer Work Load'

    work_load = fields.Integer(string='Max Work Load')


    # def write(self, vals):
    #     for rec in self:
    #         if 'work_load' in vals:
    #             user_rec = self.env['res.users'].search([('id', '=', rec.id)])
    #             user_workload = user_rec.work_load
    #             new_workload = vals.get('work_load')
    #             if user_workload < new_workload:
    #
    #                 new_blank_workload = new_workload - user_workload
    #                 blank__eng_record = self.env['assign.engineer.lines'].search([('engineer_name', '=', None)])
    #                 diagnosis_blank_eng_record = blank__eng_record.filtered(
    #                     lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in Diagnosis
    #                 blank__eng_record_qa = self.env['assign.qa.engineer.line'].search([('engineer_name', '=', None)])
    #                 qa_blank_eng_record = blank__eng_record_qa.filtered(
    #                     lambda x: x.engineer_id.order_id)  # Final All Without Eng Lines in QA
    #                 operating_unit_ids = self.operating_unit_ids
    #                 allocate_success = False
    #
    #                 # For QA Engineer Assign
    #                 group_id_qa = self.env['res.groups'].search([('name', '=like', 'QA Engineer%')])
    #                 if qa_blank_eng_record and new_blank_workload:
    #                     engineer_ids = self.env['engineer.work.load'].search([
    #                         ('group_id', '=', group_id_qa.id), ('department', 'in', operating_unit_ids.ids),
    #                         ('is_active', '=', True)
    #                     ])
    #                     can_allocate_qa = rec.id in engineer_ids.user_ids.ids
    #                     if can_allocate_qa and not allocate_success:
    #                         for record in qa_blank_eng_record:
    #                             product_category = record.engineer_id.order_id.product_category
    #                             product_category = self.env['product.category'].search([('name', '=ilike', record.engineer_id.order_id.product_category)]).id
    #                             engineer_workload = engineer_ids.filtered(lambda x: x.product_category_id.id == product_category)
    #                             final_allocate = rec.id in engineer_workload.user_ids.ids
    #                             if new_blank_workload > 0 and final_allocate:
    #                                 record.write({
    #                                     'engineer_name': rec.id,
    #                                 })
    #                                 new_blank_workload -= 1
    #
    #                 # For Service Order Assign
    #                 group_id_service = self.env['res.groups'].search([('name', '=like', 'Service Engineer%')])
    #                 if diagnosis_blank_eng_record and new_blank_workload:
    #
    #                     engineer_ids = self.env['engineer.work.load'].search([
    #                         ('group_id', '=', group_id_service.id), ('department', 'in', operating_unit_ids.ids),
    #                         ('is_active', '=', True)
    #                     ])
    #                     can_allocate = rec.id in engineer_ids.user_ids.ids
    #                     if can_allocate:
    #                         for record in diagnosis_blank_eng_record:
    #                             product_category = record.engineer_id.order_id.product_category
    #                             product_category = self.env['product.category'].search([('name', '=ilike',record.engineer_id.order_id.product_category)]).id
    #                             engineer_workload = engineer_ids.filtered(lambda x: x.product_category_id.id == product_category)
    #                             final_allocate = rec.id in engineer_workload.user_ids.ids
    #                             if new_blank_workload > 0 and final_allocate:
    #                                 record.write({
    #                                     'engineer_name': rec.id,
    #                                 })
    #                                 new_blank_workload -= 1
    #         record = super(InheritResUsers, self).write(vals)
    #         return record


