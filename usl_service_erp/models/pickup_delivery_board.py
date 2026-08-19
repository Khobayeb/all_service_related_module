# from custom_module.usl_hrm_restful.common import default
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class PickupDeliveryBoard(models.Model):
    _name = 'pickup.delivery.board'
    _description = 'Pickup Delivery Board'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = 'name'

    name = fields.Char(readonly=True, default=lambda self: _('New'), string="Reference")
    service_order = fields.Many2one('field.service', "Service Order")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    customer_id = fields.Many2one('res.partner', string='Name', store=True)
    phone = fields.Char(string='Phone', store=True)
    mobile = fields.Char(string='Mobile', store=True)
    email = fields.Char(string='Email', store=True)
    assigner_user_id = fields.Many2one('res.users', "Assigned By")
    logistic_user_id = fields.Many2one('res.users', "Assign Delivery Man")
    branch_id = fields.Many2one('res.branch', string="Branch",
                                domain=lambda self: [('id', 'in', self.env.user.branch_ids.ids)])
    pickup_street = fields.Char(string="Street")
    pickup_area = fields.Many2one('customer.area.setup', string="Area")
    pickup_district = fields.Many2one('customer.area.setup', string="District")
    pickup_country = fields.Many2one('res.country', string="Country")

    job_type = fields.Selection([
        ('pickup', 'Pickup'),
        ('delivery', 'Delivery'),
    ], string="Job Type")
    max_pickup_time = fields.Float(string="Max Time To Pickup (In Hours)")
    formatted_max_pickup_time = fields.Char(string="Max Time To Pickup (Formatted)",
                                            compute="_compute_formatted_max_pickup_time", store=False)
    distance = fields.Float(string="Distance (In Km)")
    service_remarks = fields.Html(string="Remarks")
    remarks = fields.Char(string="Assigner Remarks")
    product_id = fields.Many2one('product.product', "Service Item")
    assign_date = fields.Datetime(string="Assign Date")
    eta = fields.Datetime(string="ETA")
    priority = fields.Selection([
        ('0', 'Not Defined'),
        ('1', 'Low'),
        ('2', 'Medium'),
        ('3', 'High'),
        ('4', 'Very High'),
        ('5', 'Urgent')], string="Priority")
    state = fields.Selection(
        [('draft', 'Draft'), ('in_progress', 'In Progress'), ('requested_pickup', 'Pickup Requested'), ('picked', 'Picked'), ('handover_requested', 'Handover Requested'),
         ('delivered', 'Delivered'), ('rescheduled', 'Rescheduled'), ('cancelled', 'Cancelled')], string='Status',
        default='draft', readonly=True, tracking=True)
    state_a = fields.Selection(related='state', tracking=False)
    state_b = fields.Selection(related='state', tracking=False)
    reschedule_reason = fields.Text(string="Reschedule Reason")
    cancel_reason = fields.Text(string="Cancel Reason")
    show_btn_verify = fields.Boolean(string='Show Verify Button', compute='_compute_show_btn_verify')
    show_pick_req_btn = fields.Boolean(default=True, compute='is_delivery_job')
    show_validate_pick = fields.Boolean(default=False)
    request_id = fields.Many2one('pickup.delivery.req')
    pman_remarks = fields.Char(string="Remarks")
    logistic_attachment_ids = fields.Many2many('ir.attachment', 'logistic_attachment_rels', string="Attachment")
    product_group_id = fields.Many2one('product.group', string="Product (Group)")
    qty = fields.Float(string="Quantity")
    single_request = fields.Boolean(default=False)
    schedule_date = fields.Date(string="Schedule Date")


    @api.depends('job_type', 'state')
    def _compute_show_btn_verify(self):
        for record in self:
            if (record.job_type == 'pickup' and record.state == 'in_progress') or \
                    (record.job_type == 'delivery' and record.state == 'picked'):
                record.show_btn_verify = True
            else:
                record.show_btn_verify = False

    @api.depends('job_type')
    def is_delivery_job(self):
        for record in self:
            record.show_pick_req_btn = True
            if record.job_type != 'delivery':
                record.show_pick_req_btn = False

    @api.depends('max_pickup_time')
    def _compute_formatted_max_pickup_time(self):
        for record in self:
            if record.max_pickup_time:
                record.formatted_max_pickup_time = f"{record.max_pickup_time} hours"
            else:
                record.formatted_max_pickup_time = "0 hours"

    @api.model
    def create(self, vals):
        res = super(PickupDeliveryBoard, self).create(vals)
        if vals.get('name', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('pickup.delivery.board') or _('New')
            res.name = val
        return res

    def copy(self, default=None):
        default = default or {}
        default['name'] = _('New')
        return super(PickupDeliveryBoard, self).copy(default=default)

    def _create_delivery_picking(self):
        warehouse = self.env.user.allowed_warehouse_ids.filtered(lambda x: x.is_returnable_warehouse == True and x.branch_id.id == self.env.user.branch_id.id and x.is_engineering_warehouse == False)
        location_id = warehouse.lot_stock_id.id
        picking_vals = {
            'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id','=',self.env['stock.warehouse'].sudo().search([('lot_stock_id','=',location_id)],limit=1).id),('code','=','outgoing')],limit=1).id,
            'branch_id': self.env['stock.warehouse'].search(
                [('lot_stock_id', '=', location_id)]).branch_id.id,
            'location_id': location_id,
            'location_dest_id': 5,
            'partner_id': self.service_order.retail.id,
            'name': self.env['ir.sequence'].next_by_code('so.delivery') or _('New'),
            'barcode': self.service_order.order_no,
            'is_logistic_delivery': True,
            'picking_delivery': True,
        }
        picking = self.env['stock.picking'].create(picking_vals)
        move_vals = {
            'so_reference': self.service_order.id,
            'imei_no': self.service_order.imei_no,
            'name': self.service_order.product_id.name,
            'product_id': self.service_order.product_id.id,
            'product_uom_qty': 1,
            'product_uom': self.service_order.product_id.uom_id.id,
            'location_id': location_id,
            'location_dest_id': 5,
            'picking_id': picking.id,
            'transferred_serial_field_for_delivery': self.service_order.imei_no,
        }
        move = self.env['stock.move'].create(move_vals)

        consumed_ids = self.env['so.item.consumption'].sudo().search(
            [('so_id', '=', self.service_order.id), ('consumed_status', '=', 'consumed')])
        val_list = []
        if consumed_ids:
            for consu in consumed_ids:
                vals = {
                    'order_id': consu.so_id.id,
                    'part': consu.part_line_id.part_id.id,
                    'qty': int(consu.consume_quantity),
                    'so_item_consumption_id': consu.id,
                    'good_ct_serial_no': consu.allocated_lot.ids[
                        0] if consu.allocated_lot.ids else False,
                    'bad_ct_serial_no': consu.part_line_id.defective_sno
                }
                val_list.append((0, 0, vals))
        picking.item_consumption_log_ids = val_list

        picking.action_confirm() #MarkAsToDO
        # picking.action_assign()  # CheckAvailability
        picking.state = 'assigned'
        # picking.action_set_quantities_to_reservation() #SetQuantities

        for stock_move in picking.move_ids_without_package:
            stock_move.clear_all_line()
            stock_move.onchange_transferred_serial_field_for_delivery()
        for line in picking.move_ids_without_package.move_line_ids:
            line.picking_id = picking.id
        picking.action_assign()  # CheckAvailability

    def btn_start_kanban(self):
        if self.eta:
            self.state = 'in_progress'
        else:
            self.eta = fields.Datetime.now()
            self.state = 'in_progress'

    def btn_start(self):
        if self.eta:
            self.state = 'in_progress'
        else:
            self.eta = fields.Datetime.now()
            self.state = 'in_progress'

    def btn_pick_req(self):
        if self.service_order:
            self.service_order.show_confirm_pickup = True
            self.state = 'requested_pickup'
            self.show_pick_req_btn = False
        if self.single_request:
            request = self.env['pickup.delivery.req'].sudo().search([('id', '=', self.request_id.id)])
            request.show_handover = True
            self.state = 'requested_pickup'
            self.show_pick_req_btn = False

    def btn_pick_req_kanban(self):
        if self.service_order:
            self.service_order.show_confirm_pickup = True
            self.state = 'requested_pickup'
            self.show_pick_req_btn = False
        if self.single_request:
            request = self.env['pickup.delivery.req'].sudo().search([('id', '=', self.request_id.id)])
            request.show_handover = True
            self.state = 'requested_pickup'
            self.show_pick_req_btn = False

    def btn_validate_pick(self):
        self._create_delivery_picking()
        self.state = 'picked'
        self.show_validate_pick = False

    def btn_reset(self):
        self.state = 'draft'
        self.show_pick_req_btn = True

    def btn_cancel_kanban(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cancel Reason'),
            'res_model': 'pickup.delivery.cancel',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_pickup_delivery_cancel_wizard_form').id,
            'target': 'new',
            'context': {'pickup_delivery_board_id': self.id, }
        }

    def btn_rfh(self):
        if self.service_order:
            self.service_order.is_handed_over = True
            self.state = 'handover_requested'
        if self.single_request:
            request = self.env['pickup.delivery.req'].sudo().search([('id', '=', self.request_id.id)])
            request.show_receive = True
            self.state = 'handover_requested'

    def btn_cancel(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cancel Reason'),
            'res_model': 'pickup.delivery.cancel',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_pickup_delivery_cancel_wizard_form').id,
            'target': 'new',
            'context': {'pickup_delivery_board_id': self.id,}
        }

    def btn_eta_kanban(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('Submit ETA'),
            'res_model': 'eta.action.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_eta_action_wizard_form').id,
            'target': 'new',
            'context': {'pickup_delivery_board_id': self.id,
                        'default_eta_exists': True if self.eta else False,}
        }

    def btn_verify(self):
        otp_config = self.env['otp.config'].search([],limit=1)
        if not otp_config:
            raise ValidationError("OTP Configuration is Missing!")
        if not self.distance:
            raise ValidationError("Missing Distance in KM!")
        if not self.pman_remarks:
            raise ValidationError("Missing Remarks!")
        otp_lifespan = otp_config.otp_lifespan
        otp_trials = otp_config.max_otp_attempt

        return {
            'type': 'ir.actions.act_window',
            'name': _('Customer Verification'),
            'res_model': 'otp.wizard',
            'view_mode': 'form',
            'view_id': self.env.ref('usl_service_erp.view_otp_wizard_form').id,
            'target': 'new',
            'context': {
                'default_pickup_delivery_board_id': self.id,
                'default_customer_id': self.customer_id.id,
                'default_mobile': self.mobile,
                'default_otp_lifespan': otp_lifespan,
                'default_max_otp_attempt': otp_trials,
                'default_service_order_id': self.service_order.id,
                'default_pman_remarks': self.pman_remarks,
                'default_single_request': self.single_request,
                'default_request_id': self.request_id.id,
            }
        }

class PickupDeliveryEtaLog(models.Model):
    _name = "pickup.delivery.eta.log"
    _description = 'Pickup Delivery Eta Log'

    pickup_delivery_id = fields.Many2one('pickup.delivery.board')
    service_order_id = fields.Many2one('field.service')
    pickup_man_id = fields.Many2one('res.users')
    time = fields.Datetime()
    reason = fields.Char()

