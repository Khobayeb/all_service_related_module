from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class MultiSoPickupManAssign(models.Model):
    _name = 'multi.so.onsite.engr.assign'
    _description = 'Multi SO Onsite Engr Assign'

    button_assign_trigger = fields.Float()
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    assign_line_ids = fields.One2many('multi.so.onsite.engr.assign.line', 'onsite_engr_assign_id')
    user_id = fields.Many2one('res.users', "Onsite Engineer")
    branch_id = fields.Many2one('res.branch', string="Branch",
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    pickup_district = fields.Many2one('customer.area.setup', string="District",
                                      domain=[('parent_area', '=', False)])
    current_user = fields.Many2one('res.users', string="Responsible", default=lambda self: self.env.user.id)
    onsite_engr_ids = fields.Many2many('res.users', string="Onsite Engineer")
    show_bulk_assign = fields.Boolean(default=False, compute='compute_show')
    allowed_users = fields.Many2many('res.users', compute='_get_user_domain')
    assign_for = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Assign For Onsite Engineer", default='pickup')

    def action_select_all(self):
        for line in self.assign_line_ids:
            line.selected = True

    def _get_operating_unit_domain(self):
        ou = self.env.user.default_operating_unit_id + self.env.user.operating_unit_ids
        return [('id', 'in', ou.ids)]

    @api.onchange('pickup_district')
    def onchange_pickup_district(self):
        if self.pickup_district:
            pickup_areas = self.env['customer.area.setup'].search(
                [('parent_area.area_name', '=', self.pickup_district.area_name)])
            pickup_delivery_state = self.env['service.type'].sudo().search([('is_onsite', '=', True)])
            so = self.env['field.service'].search(
                [('pickup_area', 'in', pickup_areas.ids),
                 ('service_type', '=', pickup_delivery_state.id),
                 ('branch_name', '=', self.branch_id.id)])
            self.assign_line_ids = [(5, 0, 0)]
            assign_lines = []
            for rec in so:
                already_assigned = self.env['onsite.engr.board'].search([('service_order', '=', rec.id)])
                if not already_assigned:
                    assign_lines.append((0, 0, {
                        'so_id': rec.id,
                        'product_id': rec.product_id.id,
                        'customer_id': rec.customer_id.id,
                        'order_time': rec.order_date,
                        'appx_delivery_date': rec.p_delivery_date,
                        'repair_status_id': rec.repair_status1,
                    }))
                self.assign_line_ids = assign_lines

    @api.depends('branch_id')
    def _get_user_domain(self):
        if self.branch_id:
            group = self.env['res.groups'].search([('name', 'ilike', 'Onsite Eng%')], limit=1)
            group_users = group.users

            query = """select res_users_id from res_branch_res_users_rel where res_branch_id = {}""".format(
                self.branch_id.id)
            self._cr.execute(query=query)
            res = self._cr.fetchall()
            branch_users_array = [user[0] for user in res]
            branch_users = self.env['res.users'].search([('id', 'in', branch_users_array)])

            common_users = group_users & branch_users

            self.allowed_users = common_users
        else:
            self.allowed_users = False

    @api.depends('assign_line_ids.selected')
    def compute_show(self):
        for record in self:
            selected_count = sum(1 for line in record.assign_line_ids if line.selected)
            record.show_bulk_assign = selected_count > 1

    @api.onchange('button_assign_trigger')
    def button_action(self):
        if self.pickup_district:
            for line in self.assign_line_ids:
                if line.selected and not line.onsite_engr_ids:
                    raise ValidationError(_("You Cannot Leave Onsite Engineer Field Empty While Keeping it Selected!"))
                if not line.selected and line.onsite_engr_ids:
                    raise ValidationError(_("You Need to Select an Entry to Confirm!"))
            for line in self.assign_line_ids:
                assign_onsite_engr_vals = {
                    'service_order': line.so_id.id,
                    'customer': line.customer_id.id,
                    'pickup_street': line.so_id.pickup_street or False,
                    'pickup_area': line.so_id.pickup_area or False,
                    'pickup_district': line.so_id.pickup_district or False,
                    'pickup_country': line.so_id.pickup_country or False,
                    'item': line.product_id.id,
                    'assign_for': 'pickup',
                }

                assign_onsite_engr_lines_vals = []

                if line.selected == True:
                    for pickup in line.onsite_engr_ids:
                        assign_onsite_engr_lines_vals.append((0, 0, {
                            'so_id': line.so_id.id,
                            'onsite_engr': pickup.id.origin,
                            'max_reach_time': line.max_reach_time,
                            'priority': line.priority,
                            'assign_date': fields.Datetime.now(),
                            'remarks': line.remarks,
                        }))

                    assign_onsite_engr_vals['assign_onsite_engr_line_ids'] = assign_onsite_engr_lines_vals

                line.so_id.repair_status1 = self.env['repair.status'].search([('repair_status', '=', 'Assigned')],
                                                                                   limit=1).id
                self.env['onsite.engr.assign'].create(assign_onsite_engr_vals)
                line.so_id.service_type = 6

                clear = [(2, line.id, 0) for line in self.assign_line_ids if line.selected]
                self.update({'assign_line_ids': clear})

    def action_assign_to_lines(self):
        if self.user_id:
            for line in self.assign_line_ids:
                if line.selected:
                    line.onsite_engr_ids = [(4, self.user_id.id)]

class MultiSoEngineerAssignLine(models.Model):
    _name = 'multi.so.onsite.engr.assign.line'
    _description = 'Multi SO Onsite Engineer Assign Line'

    onsite_engr_assign_id = fields.Many2one('multi.so.onsite.engr.assign')

    so_id = fields.Many2one('field.service', "SO Number")
    product_id = fields.Many2one('product.product', "Service Item")
    customer_id = fields.Many2one('res.partner', "Customer")
    order_time = fields.Datetime("Order Time")
    appx_delivery_date = fields.Date("Possible Delivery Date")
    selected = fields.Boolean(string="Select")
    repair_status_id = fields.Many2one('repair.status', "Status")
    assign_for = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Assign For")
    onsite_engr_ids = fields.Many2many('res.users', String="Onsite Engineer")

    max_reach_time = fields.Float(string="Max Time To Reach (In Hours)")

    @api.constrains('max_reach_time')
    def _check_max_reach_time(self):
        for line in self:
            if line.max_reach_time <= 0:
                raise ValidationError("Max Time To Reach must be greater than 0.00 for selected lines.")

    remarks = fields.Char(string="Remarks")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority", tracking=True)

    @api.constrains('selected', 'priority')
    def _check_priority(self):
        for line in self:
            if line.selected and line.priority == '0':
                raise ValidationError("Priority must be defined before confirming the record.")

    allowed_users = fields.Many2many('res.users', related='onsite_engr_assign_id.allowed_users')

    @api.onchange('onsite_engr')
    def _onchange_engineer_ids(self):
        if self.onsite_engr:
            self.selected = True
        else:
            self.selected = False