from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class MultiSoPickupManAssign(models.Model):
    _name = 'multi.so.pickup.man.assign'
    _description = 'Multi SO Pickup Man Assign'

    button_assign_trigger = fields.Float()
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    assign_line_ids = fields.One2many('multi.so.pickup.man.assign.line', 'pickup_man_assign_id')
    user_id = fields.Many2one('res.users', "Pickup Man")
    branch_id = fields.Many2one('res.branch', string="Branch",
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    pickup_district = fields.Many2one('customer.area.setup', string="Pickup/Delivery Area",
                                      domain=[('parent_area', '=', False)])
    current_user = fields.Many2one('res.users', string="Responsible", default=lambda self: self.env.user.id)
    pickup_man_ids = fields.Many2many('res.users', string="Pickup Man")
    show_bulk_assign = fields.Boolean(default=False, compute='compute_show')
    allowed_users = fields.Many2many('res.users', compute='_get_user_domain')

    def action_select_all(self):
        for line in self.assign_line_ids:
            line.selected = True

    @api.onchange('pickup_district')
    def onchange_pickup_district(self):
        if self.pickup_district:
            pickup_areas = self.env['customer.area.setup'].search(
                [('parent_area.area_name', '=', self.pickup_district.area_name)])
            pickup_delivery_type = self.env['service.type'].sudo().search([('is_logistic', '=', True)])
            so = self.env['field.service'].search(
                [('pickup_area', 'in', pickup_areas.ids),
                 ('service_type', '=', pickup_delivery_type.id),
                 ('branch_name', '=', self.branch_id.id)])
            self.assign_line_ids = [(5, 0, 0)]
            assign_lines = []
            for rec in so:
                already_assigned = self.env['pickup.delivery.board'].search([('service_order', '=', rec.id)])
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
            group = self.env['res.groups'].search([('name', 'ilike', 'Pickup Per%')], limit=1)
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
                if line.selected and not line.pickup_man_ids:
                    raise ValidationError(_("You Cannot Leave Pickup Man Field Empty While Keeping it Selected!"))
                if not line.selected and line.pickup_man_ids:
                    raise ValidationError(_("You Need to Select an Entry to Confirm!"))
            for line in self.assign_line_ids:
                assign_pickup_man_vals = {
                    'service_order': line.so_id.id,
                    'customer': line.customer_id.id,
                    'pickup_street': line.so_id.pickup_street or False,
                    'pickup_area': line.so_id.pickup_area or False,
                    'pickup_district': line.so_id.pickup_district or False,
                    'pickup_country': line.so_id.pickup_country or False,
                    'item': line.product_id.id,
                    'assign_for': line.assign_for or False,
                }

                assign_pickup_man_lines_vals = []

                if line.selected == True:
                    for pickup in line.pickup_man_ids:
                        assign_pickup_man_lines_vals.append((0, 0, {
                            'so_id': line.so_id.id,
                            'pickup_man': pickup.id.origin,
                            'max_pickup_time': line.max_pickup_time,
                            'priority': line.priority,
                            'assign_date': fields.Datetime.now(),
                            'remarks': line.remarks,
                        }))

                    assign_pickup_man_vals['assign_pickup_man_line_ids'] = assign_pickup_man_lines_vals

                self.env['assign.pickup.man'].create(assign_pickup_man_vals)

                clear = [(2, line.id, 0) for line in self.assign_line_ids if line.selected]
                self.update({'assign_line_ids': clear})

    def action_assign_to_lines(self):
        if self.user_id:
            for line in self.assign_line_ids:
                if line.selected:
                    line.pickup_man_ids = [(4, self.user_id.id)]


class MultiSoPickupManAssignLine(models.Model):
    _name = 'multi.so.pickup.man.assign.line'
    _description = 'Multi SO Engineer Assign Line'

    pickup_man_assign_id = fields.Many2one('multi.so.pickup.man.assign')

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
    pickup_man_ids = fields.Many2many('res.users', string="Pickup Man")
    max_pickup_time = fields.Float(string="Max Time To Pickup (In Hours)")
    remarks = fields.Char(string="Remarks")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority", tracking=True, default='0')
    allowed_users = fields.Many2many('res.users', related='pickup_man_assign_id.allowed_users')

    @api.onchange('pickup_man_ids')
    def _onchange_pickup_man_ids(self):
        if self.pickup_man_ids:
            self.selected = True
        else:
            self.selected = False
