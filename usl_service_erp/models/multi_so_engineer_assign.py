from email.policy import default

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
import random


class MultiSoEngineerAssign(models.Model):
    _name = 'multi.so.engineer.assign'
    _description = 'Multi SO Engineer Assign'
    _rec_name = 'name'

    name = fields.Char("Name", required=True, default="Multi Engr Assign")
    assign_date = fields.Datetime("Assign Date")
    repair_status_id = fields.Many2one('repair.status',"Assign Status")
    assign_for = fields.Selection(
        [('diagnosis and repair', 'Diagnosis and Repair'), ('quality assurance', 'Quality Assurance'),
         ('over phone communication', 'Over Phone Communication')], "Assign For")
    operating_unit_id = fields.Many2one(
        comodel_name="operating.unit",
        string="Operating Unit",
        domain=lambda self: self._get_operating_unit_domain(),
    )
    button_assign_trigger = fields.Float()
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    assign_line_ids = fields.One2many('multi.so.engineer.assign.line', 'eng_assign_id')
    user_id = fields.Many2one('res.users', "Engineer")
    branch_id = fields.Many2one('res.branch', string="Branch",
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    current_user = fields.Many2one('res.users', string="Responsible", default=lambda self: self.env.user.id)
    show_bulk_assign = fields.Boolean(default=False,compute='compute_show')
    allowed_users = fields.Many2many('res.users',compute='_get_user_domain')
    show_assign_button = fields.Boolean(default=False, compute='_compute_show_assign_button')

    def action_select_all(self):
        for line in self.assign_line_ids:
            line.selected = True

    def _get_operating_unit_domain(self):
        ou = self.env.user.default_operating_unit_id + self.env.user.operating_unit_ids
        return [('id', 'in', ou.ids)]

    @api.depends('operating_unit_id')
    def _get_user_domain(self):
        if self.operating_unit_id:
            group = self.env['res.groups'].search([('name', 'ilike', 'Service Eng%')], limit=1)
            group_users = group.users

            query1 = """select user_id from operating_unit_res_users_rel where operating_unit_id = {}""".format(self.operating_unit_id.id)
            self._cr.execute(query=query1)
            res = self._cr.fetchall()
            ou_users_array = [user[0] for user in res]
            ou_users = self.env['res.users'].search([('id', 'in', ou_users_array)])

            query2 = """select res_users_id from res_branch_res_users_rel where res_branch_id = {}""".format(self.branch_id.id)
            self._cr.execute(query=query2)
            res = self._cr.fetchall()
            branch_users_array = [user[0] for user in res]
            branch_users = self.env['res.users'].search([('id', 'in', branch_users_array)])

            common_users = group_users & ou_users & branch_users

            self.allowed_users = common_users
        else:
            self.allowed_users = False

    @api.depends('assign_line_ids.selected')
    def compute_show(self):
        for record in self:
            selected_count = sum(1 for line in record.assign_line_ids if line.selected)
            record.show_bulk_assign = selected_count > 1

    @api.depends('assign_line_ids', 'assign_line_ids.engineer_ids')
    def _compute_show_assign_button(self):
        for record in self:
            # Check if there are lines with data and engineers assigned
            has_lines_with_engineers = any(
                line.engineer_ids for line in record.assign_line_ids
            )
            record.show_assign_button = bool(record.assign_line_ids) and has_lines_with_engineers

    @api.onchange('operating_unit_id')
    def _onchange_operating_unit_id(self):
        ou = self.operating_unit_id
        inprogress_repair_status=self.env['repair.status'].sudo().search([('transection_type','=',self.env['transection.type'].sudo().search([('name','=','Pending/In Progress')],limit=1,order="id desc").id)],limit=1,order="id desc")
        so = self.env['field.service'].search([('departments', '=', ou.id),('repair_status1','=',inprogress_repair_status.id),('branch_name','=', self.branch_id.id)])

        if self.operating_unit_id:
            self.assign_line_ids = [(5, 0, 0)]
            assign_lines = []
            for rec in so:
                assign_lines.append((0, 0, {
                    'so_id': rec.id,
                    'product_id': rec.product_id.id,
                    'customer_id': rec.customer_id.id,
                    'order_time': rec.order_date,
                    'appx_delivery_date': rec.p_delivery_date,
                    'repair_status_id': rec.repair_status1,
                    'eng_assign_id': self.id,
                }))
            self.assign_line_ids = assign_lines
    @api.model
    def write(self, vals):
        if self.env.context.get('skip_engineer_assign_write'):
            return super(MultiSoEngineerAssign, self).write(vals)
        if 'user_id' in vals:
            return super(MultiSoEngineerAssign, self).write(vals)

        res = super(MultiSoEngineerAssign, self).write(vals)
        for rec in self:
            if rec.operating_unit_id and 'button_assign_trigger' in vals:
                for line in rec.assign_line_ids:
                    if line.selected and not line.engineer_ids:
                        raise ValidationError(
                            _("You Cannot Leave Engineer Name Field Empty While Keeping it Selected!"))
                    if not line.selected and line.engineer_ids:
                        raise ValidationError(_("You Need to Select an Entry to Confirm!"))
                # Pre-fetch Assigned status once per record to avoid repeated lookups
                assigned_status = self.env['repair.status'].sudo().search([('repair_status', '=', 'Assigned')], limit=1)

                for line in rec.assign_line_ids:
                    if line.selected == True and line.engineer_ids:
                        assign_eng_main_rec = self.env['assign.engineer.details'].sudo().search([('order_id', '=', line.so_id.id)], limit=1, order='id DESC')
                        assign_eng_line_rec = self.env['assign.engineer.lines'].search(
                            [('engineer_id', '=', assign_eng_main_rec.id)])

                        all_engineer_ids = line.engineer_ids  # recordset of engineers
                        total_eng = len(all_engineer_ids)

                        # if 'user_id' in vals:
                        #     total_eng = 1
                        total_rec = len(assign_eng_line_rec)

                        update_vals = []
                        if total_eng == 1:
                            # One engineer → assign to all
                            for record in assign_eng_line_rec:
                                update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[0].id}))

                        elif total_eng > 1 and total_rec == 1:
                            # Multiple engineers but only one record → assign first engineer
                            update_vals.append((1, assign_eng_line_rec.id, {'engineer_name': all_engineer_ids[0].id}))

                        else:
                            # Multiple engineers and multiple records → assign in sequence, last engineer for extra records
                            for idx, record in enumerate(assign_eng_line_rec):
                                if idx < total_eng:
                                    update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[idx].id}))
                                else:
                                    update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[-1].id}))

                        # Ensure SO is Assigned BEFORE creating/updating Diagnosis/Repair via assign_eng_main_rec.write
                        if assigned_status and line.engineer_ids:
                            line.so_id.repair_status1 = assigned_status.id

                        # Call parent write to update children and trigger its write() logic
                        if update_vals:
                            assign_eng_main_rec.write({'assign_engineer_lines_ids': update_vals})

                        # After assignment, propagate Assigned to Diagnosis/Repair lines (not header) to reflect task state
                        if assigned_status and line.engineer_ids:
                            drs = self.env['diagnosis.repair'].sudo().search([('order_id', '=', line.so_id.id)])
                            if drs:
                                drs.mapped('diagnosis_repair_lines_ids').write({'task_status1': assigned_status.id})

                clear = [(2, line.id, 0) for line in self.assign_line_ids if line.selected]
                rec.with_context(skip_engineer_assign_write=True).update({'assign_line_ids': clear})
        return res


    # @api.onchange('button_assign_trigger')
    # def button_action(self):
    #     if self.operating_unit_id:
    #         for line in self.assign_line_ids:
    #             if line.selected and not line.engineer_ids:
    #                 raise ValidationError(_("You Cannot Leave Engineer Name Field Empty While Keeping it Selected!"))
    #             if not line.selected and line.engineer_ids:
    #                 raise ValidationError(_("You Need to Select an Entry to Confirm!"))
    #         for line in self.assign_line_ids:
    #             assign_engineer_details_vals = {
    #                 'order_id': line.so_id.id,
    #                 'customer': line.customer_id.id,
    #                 'item': line.product_id.id,
    #             }
    #
    #             assign_engineer_lines_vals = []
    #
    #             if line.selected ==True:
    #                 assign_eng_main_rec = self.env['assign.engineer.details'].search([('order_id','=',line.so_id.id)],limit=1,order='id DESC')
    #                 assign_eng_line_rec = self.env['assign.engineer.lines'].search([('engineer_id','=',assign_eng_main_rec.id)])
    #
    #                 all_engineer_ids = line.engineer_ids  # recordset of engineers
    #                 total_eng = len(all_engineer_ids)
    #                 total_rec = len(assign_eng_line_rec)
    #
    #                 # if total_eng == 0:
    #                 #     # No engineers — optionally set engineer_name to None or skip
    #                 #     for rec in assign_eng_line_rec:
    #                 #         rec.engineer_name = False
    #
    #                 if total_eng == 1:
    #                     # One engineer → assign to all
    #                     for rec in assign_eng_line_rec:
    #                         rec.write({
    #                             'engineer_name': all_engineer_ids[0].id
    #                         })
    #                         # rec.engineer_name = all_engineer_ids[0].id
    #
    #                 elif total_eng > 1 and total_rec == 1:
    #                     # Multiple engineers but only one record → assign first engineer
    #                     assign_eng_line_rec.engineer_name = all_engineer_ids[0].id
    #
    #                 else:
    #                     # Multiple engineers and multiple records → assign in sequence, last engineer for extra records
    #                     for idx, rec in enumerate(assign_eng_line_rec):
    #                         if idx < total_eng:
    #                             rec.engineer_name = all_engineer_ids[idx].id
    #                         else:
    #                             rec.engineer_name = all_engineer_ids[-1].id
    #
    #                 if all(line_eng.engineer_name != None for line_eng in assign_eng_line_rec):
    #                     pass
    #                     # line.so_id.repair_status1 = self.env['repair.status'].search([('repair_status', '=', 'Assigned')],limit=1).id
    #
    #             #     for engineer in line.engineer_ids:
    #             #         assign_engineer_lines_vals.append((0, 0, {
    #             #             'engineer_name': engineer.id.origin,
    #             #             'assign_date': fields.Datetime.now(),
    #             #             'assign_status1': 'assigned',
    #             #             'assign_status2': self.env['repair.status'].search([('repair_status', '=', 'Assigned')],
    #             #                                                                limit=1).id,
    #             #             'assign_for': 'diagnosis and repair',
    #             #             'is_qa1': False,
    #             #             'remarks': line.remarks,
    #             #             'delivery_date': line.appx_delivery_date,
    #             #             'possible_delivery_date': line.appx_delivery_date,
    #             #         }))
    #             #
    #             #     assign_engineer_details_vals['assign_engineer_lines_ids'] = assign_engineer_lines_vals
    #             #
    #             # line.so_id.repair_status1 = self.env['repair.status'].search([('repair_status', '=', 'Assigned')],
    #             #                                                                    limit=1).id
    #             # self.env['assign.engineer.details'].create(assign_engineer_details_vals)
    #
    #             clear = [(2, line.id, 0) for line in self.assign_line_ids if line.selected]
    #             self.update({'assign_line_ids': clear})


    def action_assign_to_lines(self):
        if self.user_id:
            for line in self.assign_line_ids:
                if line.selected:
                    line.engineer_ids = [(4, self.user_id.id)]

    # def action_assign_engineers(self):
    #     """Assign engineers to Diagnosis and Repair records and update their status"""
    #     for record in self:
    #         record.button_assign_trigger = random.randint(1, 1000)
    #
    #         assigned_status = self.env['repair.status'].search([('repair_status', '=', 'Assigned')], limit=1)
    #         if not assigned_status:
    #             raise UserError(
    #                 "Repair status 'Assigned' not found in Repair Status configuration. Please create it manually.")
    #
    #         for line in record.assign_line_ids:
    #             diagnosis = line.diagnosis_id
    #             if not diagnosis:
    #                 continue
    #
    #             diagnosis.write({
    #                 'assigned_engineer_id': record.user_id.id,
    #                 'repair_status_id': assigned_status.id,
    #             })

    def action_assign_engineers(self):
        """Button action that triggers button_assign_trigger field randomly"""
        self.button_assign_trigger = random.randint(1, 1000)

class MultiSoEngineerAssignLine(models.Model):
    _name = 'multi.so.engineer.assign.line'
    _description = 'Multi SO Engineer Assign Line'

    eng_assign_id = fields.Many2one('multi.so.engineer.assign')

    so_id = fields.Many2one('field.service',"SO Number")
    product_id = fields.Many2one('product.product', "Service Item")
    customer_id = fields.Many2one('res.partner', "Customer")
    order_time = fields.Datetime("Order Time")
    appx_delivery_date = fields.Date("Possible Delivery Date")
    repair_status_id = fields.Many2one('repair.status', "Assign Status")
    remarks = fields.Char("Remarks")
    engineer_ids = fields.Many2many('res.users', string="Engineer Name")
    selected = fields.Boolean(string="Select")
    allowed_users = fields.Many2many('res.users', related='eng_assign_id.allowed_users')

    @api.onchange('engineer_ids')
    def _onchange_engineer_ids(self):
        if self.engineer_ids:
            self.selected = True
        else:
            self.selected = False


    # @api.model
    # def write(self, vals):
    #     res = super(MultiSoEngineerAssignLine, self).write(vals)
    #     for line in self:
    #         if line.selected == True and 'engineer_ids' in vals: # and line.engineer_ids
    #             assign_eng_main_rec = self.env['assign.engineer.details'].sudo().search(
    #                 [('order_id', '=', line.so_id.id)], limit=1, order='id DESC')
    #             assign_eng_line_rec = self.env['assign.engineer.lines'].search(
    #                 [('engineer_id', '=', assign_eng_main_rec.id)])
    #
    #             all_engineer_ids = line.engineer_ids  # recordset of engineers
    #             total_eng = len(all_engineer_ids)
    #
    #             # if 'user_id' in vals:
    #             #     total_eng = 1
    #             total_rec = len(assign_eng_line_rec)
    #
    #             update_vals = []
    #             if total_eng == 1:
    #                 # One engineer → assign to all
    #                 for record in assign_eng_line_rec:
    #                     update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[0].id}))
    #
    #             elif total_eng > 1 and total_rec == 1:
    #                 # Multiple engineers but only one record → assign first engineer
    #                 update_vals.append((1, assign_eng_line_rec.id, {'engineer_name': all_engineer_ids[0].id}))
    #
    #             else:
    #                 # Multiple engineers and multiple records → assign in sequence, last engineer for extra records
    #                 for idx, record in enumerate(assign_eng_line_rec):
    #                     if idx < total_eng:
    #                         update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[idx].id}))
    #                     else:
    #                         update_vals.append((1, record.id, {'engineer_name': all_engineer_ids[-1].id}))
    #
    #             # Call parent write to update children and trigger its write() logic
    #             if update_vals:
    #                 assign_eng_main_rec.write({'assign_engineer_lines_ids': update_vals})
    #
    #             if all(line_eng.engineer_name != None for line_eng in assign_eng_line_rec):
    #                 line.so_id.repair_status1 = self.env['repair.status'].search([('repair_status', '=', 'Assigned')],
    #                                                                              limit=1).id
    #
    #     return res
