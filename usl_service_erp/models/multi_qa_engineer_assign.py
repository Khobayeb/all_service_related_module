from email.policy import default

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class MultiQa_AssignEngineer(models.Model):
    _name = 'multi.qa.assign.engineer'
    _description = 'Multi QA Assign Engineer'

    def _get_operating_unit_domain(self):
        ou = self.env.user.default_operating_unit_id + self.env.user.operating_unit_ids
        return [('id', 'in', ou.ids)]

    assign_date = fields.Datetime("Assign Date")
    repair_status_id = fields.Many2one('repair.status', "Assign Status")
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
    assign_line_ids = fields.One2many('multi.qa.assign.engineer.line', 'eng_assign_id')
    user_id = fields.Many2one('res.users', "Engineer")
    branch_id = fields.Many2one('res.branch', string="Branch", default = lambda x:x.env.user.branch_id.id,
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    current_user = fields.Many2one('res.users', string="Responsible", default=lambda self: self.env.user.id)
    show_bulk_assign = fields.Boolean(default=False, compute='compute_show')
    allowed_users = fields.Many2many('res.users', compute='_get_user_domain', store=True)
    show_assign_button = fields.Boolean(default=False, compute='_compute_show_assign_button')

    @api.depends('operating_unit_id')
    def _get_user_domain(self):
        if self.operating_unit_id:
            group = self.env['res.groups'].search([('name', '=ilike', 'QA Eng%')], limit=1)
            group_users = group.users

            query1 = """select user_id from operating_unit_res_users_rel where operating_unit_id = {}""".format(
                self.operating_unit_id.id)
            self._cr.execute(query=query1)
            res = self._cr.fetchall()
            ou_users_array = [user[0] for user in res]
            ou_users = self.env['res.users'].search([('id', 'in', ou_users_array)])

            query2 = """select res_users_id from res_branch_res_users_rel where res_branch_id = {}""".format(
                self.branch_id.id)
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
            record.show_assign_button = any(line.engineer_ids for line in record.assign_line_ids)


    def action_select_all(self):
        for line in self.assign_line_ids:
            line.selected = True

    @api.onchange('operating_unit_id')
    def _onchange_operating_unit_id(self):
        ou = self.operating_unit_id
        transection_type_id = self.env['transection.type'].sudo().search([('name', '=', 'Ready For QC')], limit=1)

        inprogress_repair_status = self.env['repair.status'].sudo().search([('transection_type', '=',transection_type_id.id)], limit=1, order="id desc")
        so = self.env['field.service'].search(
            [('departments', '=', ou.id), ('repair_status1', '=', inprogress_repair_status.id),
             ('branch_name', '=', self.branch_id.id)])

        if self.operating_unit_id:
            self.assign_line_ids = [(5, 0, 0)]
            assign_lines = []
            for rec in so:
                picking = self.env['stock.picking'].sudo().search([('service_order_id','=',rec.id),('active_picking', '=', True)])
                if picking and picking.state=='done':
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


    def action_assign_engineers(self):
        for wizard in self:
            skipped_sos = []
            processed = False
            for line in wizard.assign_line_ids:
                if not line.selected or not line.engineer_ids:
                    continue

                so = line.so_id
                if not so:
                    continue

                # Precondition: QA transfer must exist and be done for this SO
                picking = self.env['stock.picking'].sudo().search([
                    ('service_order_id', '=', so.id),
                    ('active_picking', '=', True)
                ], limit=1, order='id desc')
                if not picking or picking.state != 'done':
                    skipped_sos.append(so.order_no or str(so.id))
                    continue

                qa_assigned_status = so.get_repair_status_info('qa assigned')[0]

                # Ensure Assign QA Engineer record exists for this SO (create first to avoid QA auto-call raising)
                assign_parent = self.env['assign.qa.engineer'].sudo().search([('order_id', '=', so.id)], limit=1, order='id desc')
                if not assign_parent:
                    assign_parent = self.env['assign.qa.engineer'].sudo().create({
                        'order_id': so.id,
                        'self_qa_assign': False,
                    })

                # Create lines for each selected engineer BEFORE updating QA status
                qa_rec = self.env['quality.assurance'].sudo().search([('order_id', '=', so.id)], limit=1, order='id desc')
                for user in line.engineer_ids:
                    self.env['assign.qa.engineer.line'].sudo().create({
                        'engineer_id': assign_parent.id,
                        'engineer_name': user.id,
                        'quality_assurance_id': qa_rec.id if qa_rec else False,
                        'order_id': so.id,
                    })

                # Set SO status to QA Assigned
                if qa_assigned_status:
                    so.repair_status1 = qa_assigned_status

                # Update Quality Assurance record last to prevent write-trigger race
                if qa_rec:
                    qa_rec.write({
                        'assigne_qa_engnr_ids': [(6, 0, line.engineer_ids.ids)],
                        'repair_status_id': qa_assigned_status,
                    })

                # Reflect status in the wizard line
                line.repair_status_id = qa_assigned_status
                processed = True

            # Clear all wizard lines so the button hides and grid resets
            clear_cmds = [(2, l.id, 0) for l in wizard.assign_line_ids]
            if clear_cmds:
                wizard.write({'assign_line_ids': clear_cmds})

            # Always reload the form so the button hides and grid disappears (no popups)
        # return {'type': 'ir.actions.client', 'tag': 'reload'}
        return {'type': 'ir.actions.act_window_close'}

    def action_assign_to_lines(self):
        if self.user_id:
            for line in self.assign_line_ids:
                if line.selected:
                    line.engineer_ids = [(4, self.user_id.id)]

class MultiSoEngineerAssignLine(models.Model):
    _name = 'multi.qa.assign.engineer.line'
    _description = 'Multi QA Engineer Assign Line'

    eng_assign_id = fields.Many2one('multi.qa.assign.engineer')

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