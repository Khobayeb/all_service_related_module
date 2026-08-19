from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class AssignOnsiteEngineer(models.Model):
    _name = 'onsite.engr.assign'
    _rec_name = "service_order"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    service_order = fields.Many2one('field.service', string="Service Order", readonly=True)
    customer = fields.Many2one(related='service_order.customer_id', string='Customer', store=True)
    item = fields.Many2one(related="service_order.product_id", string="Item", store=True)
    department_id = fields.Many2one(related="service_order.departments", string='Department', store=True)
    assigned_by = fields.Many2one('res.users', default=lambda self: self.env.user.id)
    assign_for = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Assign For Onsite Engineer", default='pickup')
    assign_onsite_engr_line_ids = fields.One2many('onsite.engr.assign.line', 'assign_onsite_engr_id')
    pickup_street = fields.Char(related='service_order.pickup_street', required=True, string="Address")
    pickup_area = fields.Many2one('customer.area.setup', required=True, string="Area",
                                  related='service_order.pickup_area')
    pickup_district = fields.Many2one('customer.area.setup', string="Location",
                                      related='service_order.pickup_district', required=True)
    pickup_country = fields.Many2one('res.country', string="Country",
                                     related='service_order.pickup_country', required=True)
    customer_comm_ids = fields.One2many('onsite.engr.assign.line', 'assign_onsite_engr_id')
    onsite_state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('job_start', 'Job Start'),
         ('delivered', 'Job Complete'),('cancelled', 'Cancelled')], string='State', readonly=True, compute='_get_onsite_state')

    @api.model
    def create(self, vals):
        line_vals = vals.get('assign_onsite_engr_line_ids', [])
        if line_vals:
            line_count = sum(1 for command in line_vals if command[0] in (0, 1))
            if line_count > 1:
                raise ValidationError(_("You can assign only one engineer at a time!"))

        return super(AssignOnsiteEngineer, self).create(vals)

    def write(self, vals):
        if 'assign_onsite_engr_line_ids' in vals:
            for record in self:
                current_lines = record.assign_onsite_engr_line_ids
                updates = vals.get('assign_onsite_engr_line_ids', [])
                current_line_count = len(current_lines)
                line_count = current_line_count
                for command in updates:
                    if command[0] == 0:  # New line
                        line_count += 1
                if line_count > current_line_count and any(line.onsite_state not in ['cancelled','job_start','delivered'] for line in current_lines):
                    raise ValidationError(_("You cannot assign another engineer, unless the other one is complete or cancelled!"))
        return super(AssignOnsiteEngineer, self).write(vals)


class AssignPickupManLine(models.Model):
    _name = 'onsite.engr.assign.line'

    so_id = fields.Many2one('field.service', string="Service Order", related="assign_onsite_engr_id.service_order", store=True)
    assign_onsite_engr_id = fields.Many2one('onsite.engr.assign')
    allowed_onsite_engr_ids = fields.Many2many('res.users', string="Onsite Engineers", compute='_get_allowed_users')
    onsite_engr = fields.Many2one('res.users', string="Onsite Engineer", domain="[('id', 'in', allowed_onsite_engr_ids)]")
    assigned_by = fields.Many2one(related='assign_onsite_engr_id.assigned_by')
    assign_date = fields.Datetime(string="Assign Date")
    scheduled_date = fields.Datetime(string="Scheduled Date")
    max_reach_time = fields.Float(string="Max Time To Reach (In Hours)", required=True)
    unfinished_service_reason = fields.Selection([
        ('part_req', 'Part In-Transit'),
        ('need_time', 'Continuous Repair'),
        ('pickup_delivery', 'Pickup Delivery Request')], string="Unfinished Service Reason")
    repair_status_id = fields.Many2one(
        'repair.status',
        string="Repair Status",
        related='so_id.repair_status1',  # Automatically link to field.service.repair_status1
        readonly=True
    )
    assign_for = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Assign For Onsite Engineer", default='pickup')
    remarks = fields.Char(string="Remarks")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent'),
    ], string="Priority", tracking=True)
    job_status = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent'),
    ], string="Job Status", tracking=True)

    onsite_state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('job_start', 'Job Start'),
         ('delivered', 'Job Complete'), ('cancelled', 'Cancelled')], string='Status', readonly=True,
        compute='_get_onsite_state')

    def _get_onsite_state(self):
        for rec in self:
            onsite_job = rec.env['onsite.engr.board'].search([('assign_line_id', '=', rec.id)])
            if onsite_job:
                if onsite_job.state == 'draft':
                    rec.onsite_state = 'draft'
                if onsite_job.state == 'in_progress':
                    rec.onsite_state = 'in_progress'
                if onsite_job.state == 'job_start':
                    rec.onsite_state = 'job_start'
                if onsite_job.state == 'delivered':
                    rec.onsite_state = 'delivered'
                if onsite_job.state == 'cancelled':
                    rec.onsite_state = 'cancelled'
            else:
                rec.onsite_state = False


    @api.depends('assign_onsite_engr_id')
    def _get_allowed_users(self):
        engineers_group = self.env.ref("usl_service_erp.group_onsite_engineer").users
        self.allowed_onsite_engr_ids = engineers_group if engineers_group else False

    @api.onchange('onsite_engr')
    def onchange_onsite_engr(self):
        self.assign_date = fields.Datetime.now()

    @api.model
    def create(self, vals):
        # Create the record
        record = super(AssignPickupManLine, self).create(vals)

        # Update repair status in the related service order
        assign_repair_status = self.env['repair.status'].sudo().search([('repair_status', '=', 'Assigned')], limit=1)
        if assign_repair_status:
            record.assign_onsite_engr_id.service_order.repair_status1 = assign_repair_status.id

        # Create a corresponding record in the Onsite Engineer Board
        self.env['onsite.engr.board'].create({
            'service_order': record.so_id.id,
            'logistic_user_id': record.onsite_engr.id,
            'assigner_user_id': record.assigned_by.id,
            'max_reach_time': record.max_reach_time,
            'scheduled_date': record.scheduled_date,
            'remarks': record.remarks,
            'onsite_engineer': record.onsite_engr.id,
            'assign_date': record.assign_date,
            'priority': record.priority,
            'customer_id': record.assign_onsite_engr_id.customer.id,
            'product_id': record.assign_onsite_engr_id.item.id,
            'distance': record.so_id.distance,
            'assign_line_id': record.id,
        })

        return record

    def unlink(self):
        for line in self:
            board_entry = self.env['onsite.engr.board'].search([
                ('assign_line_id', '=', line.id),
            ], limit=1)
            if board_entry and board_entry.state not in ['draft', 'cancel']:
                raise ValidationError(
                    "You cannot unassign a Pickup/Delivery job that is already in progress or completed!"
                )
            elif board_entry and board_entry.state in ['draft', 'cancel']:
                board_entry.unlink()
        return super(AssignPickupManLine, self).unlink()
