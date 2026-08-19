from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
import datetime

class AssignPickupMan(models.Model):
    _name = 'assign.pickup.man'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'assign_for'

    service_order = fields.Many2one('field.service', string="Service Order", readonly=True)
    customer = fields.Many2one(related='service_order.retail', string='Customer', store=True)
    item = fields.Many2one(related="service_order.product_id", string="Item", store=True)
    assigned_by = fields.Many2one('res.users', default=lambda self: self.env.user.id)
    assign_for = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Assign For", readonly=True)
    assign_pickup_man_line_ids = fields.One2many('assign.pickup.man.line','assign_pickup_man_id')
    pickup_street = fields.Char(related='service_order.pickup_street',string="Pickup Address")
    pickup_area = fields.Many2one('customer.area.setup', string="Pickup/Delivery Area",related='service_order.pickup_area')
    pickup_district = fields.Many2one('customer.area.setup', string="Pickup/Delivery District", related='service_order.pickup_district',)
    pickup_country = fields.Many2one('res.country', string="Pickup/Delivery Country", related='service_order.pickup_country',)
    allowed_users = fields.Many2many('res.users', compute='_get_user_domain')

    @api.depends('service_order')
    def _get_user_domain(self):
        if self.service_order.branch_name:
            group = self.env['res.groups'].search([('name', 'ilike', 'Pickup Per%')], limit=1)
            group_users = group.users

            query = """select res_users_id from res_branch_res_users_rel where res_branch_id = {}""".format(
                self.service_order.branch_name.id)
            self._cr.execute(query=query)
            res = self._cr.fetchall()
            branch_users_array = [user[0] for user in res]
            branch_users = self.env['res.users'].search([('id', 'in', branch_users_array)])

            common_users = group_users & branch_users

            self.allowed_users = common_users
        else:
            self.allowed_users = False

    @api.model
    def create(self, vals):
        line_vals = vals.get('assign_pickup_man_line_ids', [])
        if line_vals:
            line_count = sum(1 for command in line_vals if command[0] in (0, 1))
            if line_count > 1:
                raise ValidationError(_("You can assign only one Pickup/Delivery man at a time."))

        return super(AssignPickupMan, self).create(vals)

    def write(self, vals):
        if 'assign_pickup_man_line_ids' in vals:
            for record in self:
                current_lines = record.assign_pickup_man_line_ids
                updates = vals.get('assign_pickup_man_line_ids', [])
                line_count = len(current_lines)
                for command in updates:
                    if command[0] == 0:  # New line
                        line_count += 1
                if line_count > 1:
                    raise ValidationError(_("You cannot assign another Pickup/Delivery man, unless the other one is cancelled!"))
        return super(AssignPickupMan, self).write(vals)


class AssignPickupManLine(models.Model):
    _name = 'assign.pickup.man.line'

    so_id = fields.Many2one('field.service', string="Service Order",related="assign_pickup_man_id.service_order", store=True)
    assign_pickup_man_id = fields.Many2one('assign.pickup.man')
    pickup_man = fields.Many2one('res.users', String="Pickup Man", domain="[('id', 'in', allowed_users)]")
    assigned_by = fields.Many2one(related='assign_pickup_man_id.assigned_by')
    assign_date = fields.Datetime(string="Assign Date",default=lambda self:datetime.datetime.now())
    scheduled_date = fields.Datetime(string="Scheduled Date")
    max_pickup_time = fields.Float(string="Max Time To Pickup (In Hours)")
    remarks = fields.Char(string="Remarks")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority", tracking=True, default='0')
    # allowed_users = fields.Many2many(related='assign_pickup_man_id.allowed_users')
    assign_for = fields.Selection(related='assign_pickup_man_id.assign_for')
    allowed_users = fields.Many2many('res.users', compute='_get_user_domain')

    @api.depends('assign_pickup_man_id.service_order', 'so_id')
    def _get_user_domain(self):
        if self.assign_pickup_man_id.service_order.branch_name:
            group = self.env['res.groups'].search([('name', 'ilike', 'Pickup Per%')], limit=1)
            group_users = group.users

            query = """select res_users_id from res_branch_res_users_rel where res_branch_id = {}""".format(
                self.assign_pickup_man_id.service_order.branch_name.id)
            self._cr.execute(query=query)
            res = self._cr.fetchall()
            branch_users_array = [user[0] for user in res]
            branch_users = self.env['res.users'].search([('id', 'in', branch_users_array)])

            common_users = group_users & branch_users

            self.allowed_users = common_users
        else:
            self.allowed_users = False


    def _create_delivery_picking(self, vals):
        warehouse = self.env.user.allowed_warehouse_ids.filtered(lambda x: x.is_returnable_warehouse == True)
        location_id = warehouse.lot_stock_id.id
        picking_vals = {
            'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id','=',self.env['stock.warehouse'].sudo().search([('lot_stock_id','=',location_id)],limit=1).id),('code','=','outgoing')],limit=1).id,
            'branch_id': self.env['stock.warehouse'].search(
                [('lot_stock_id', '=', location_id)]).branch_id.id,
            'location_id': location_id,
            'location_dest_id': 5,
            'partner_id': vals.service_order.retail.id,
            'name': self.env['ir.sequence'].next_by_code('so.delivery') or _('New'),
            'barcode': vals.service_order.order_no,
            'is_logistic_delivery': True,
        }
        picking = self.env['stock.picking'].create(picking_vals)
        move_vals = {
            'name': vals.service_order.product_id.name,
            'product_id': vals.service_order.product_id.id,
            'product_uom_qty': 1,
            'product_uom': vals.service_order.product_id.uom_id.id,
            'location_id': location_id,
            'location_dest_id': 5,
            'picking_id': picking.id,
            'transferred_serial_field_for_delivery': vals.service_order.imei_no,
        }
        move = self.env['stock.move'].create(move_vals)

        picking.action_confirm() #MarkAsToDO
        picking.action_assign()  # CheckAvailability
        picking.state = 'assigned'
        # picking.action_set_quantities_to_reservation() #SetQuantities

        for stock_move in picking.move_ids_without_package:
            stock_move.clear_all_line()
            stock_move.onchange_transferred_serial_field_for_delivery()
        for line in picking.move_ids_without_package.move_line_ids:
            line.picking_id = picking.id


    @api.model
    def create(self, vals):
        res = super(AssignPickupManLine, self).create(vals)
        self.env['pickup.delivery.board'].create({
            'service_order': res.so_id.id,
            'logistic_user_id': res.pickup_man.id,
            'assigner_user_id': res.assigned_by.id,
            'job_type': res.assign_pickup_man_id.assign_for,
            'max_pickup_time': res.max_pickup_time,
            'remarks': res.remarks,
            'assign_date': res.assign_date,
            'schedule_date': res.scheduled_date,
            'priority': res.priority,
            'customer_id': res.assign_pickup_man_id.customer.id,
            'product_id': res.assign_pickup_man_id.item.id,
            'service_remarks': res.so_id.remark,
            'phone': res.assign_pickup_man_id.customer.phone,
            'mobile': res.assign_pickup_man_id.customer.mobile,
            'email': res.assign_pickup_man_id.customer.email,
            'pickup_street': res.assign_pickup_man_id.pickup_street,
            'pickup_area': res.assign_pickup_man_id.pickup_area.id,
            'pickup_district': res.assign_pickup_man_id.pickup_district.id,
            'pickup_country': res.assign_pickup_man_id.pickup_country.id,
        })
        return res

    def unlink(self):
        for line in self:
            board_entry = self.env['pickup.delivery.board'].search([
                ('service_order', '=', line.so_id.id),
                ('logistic_user_id', '=', line.pickup_man.id),
                ('job_type', '=', line.assign_pickup_man_id.assign_for),
            ], limit=1)
            if board_entry and board_entry.state not in ['draft','cancelled']:
                raise ValidationError("You cannot unassign a Pickup / Delivery job which is already in action or completed!")
            elif board_entry and board_entry.state in ['draft','cancelled']:
                board_entry.unlink()
        return super(AssignPickupManLine, self).unlink()