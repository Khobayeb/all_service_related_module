from email.policy import default

from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
# from odoo.tools.populate import compute
from collections import defaultdict


class NonSerialProductReceiveFromCustomerInherit(models.Model):
    _inherit = "stock.picking"
    _order = 'name desc'

    sale_returned = fields.Boolean(default=False)
    non_serial_custom = fields.Boolean(default=False)
    non_serial_receive = fields.Char(readonly=True, default=lambda self: _('New'), string="Non Serial Receive Sl. No")
    receive_date = fields.Date(default=fields.Datetime.now, string="Receive Date", tracking=True)
    branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    currency = fields.Many2one('res.currency', string="Currency")
    delivery_count = fields.Integer(string='Delivery Count', compute="_compute_delivery_count")
    reference_1 = fields.Char(string="Reference")
    remark = fields.Text(string="Remark")
    is_receive = fields.Char(readonly=True, default=lambda self: _('New'), string="Is Receive")
    nspr_claim_tag = fields.Boolean(default=False)
    nspr_return_tag = fields.Boolean(default=False)
    nspr_sales_return_tag = fields.Boolean(default=False)
    nspr_delivery_tag = fields.Boolean(default=False)
    nspr_partially_tag = fields.Boolean(default=False)
    is_delivery = fields.Boolean(default=False)
    nspr_return_from_parent = fields.Boolean(default=False)
    nspr_transfer = fields.Boolean(default=False)
    nsp_status = fields.Selection([
        ('pending', 'Pending'),
        ('nsp_received', 'NSP Received'),
        ('nsp_transit', 'Parts in Transit'),
        ('nsp_requisition', 'Requisition Submitted'),
        ('nsp_item_received', 'Stock Received'),
        ('partially', 'Partially Closed'),
        ('sales_returned', 'Sales Returned'),
        ('return_to_customer', 'Return To Customer'),
        ('delivered', 'Delivered')], default='pending',
        string="NSP Status", tracking=True, compute="_compute_nsp_status")
    location_dest_id = fields.Many2one('stock.location', "Destination Location")
    has_kits = fields.Boolean(compute='_compute_has_kits')
    stock_request_item_ids = fields.One2many('stock.request.item', 'request_picking_id', string='Stock Request Item',domain=[('is_alternative_product', '=', False),('available_alternative_product','=',False)])
    alternative_request_item_ids = fields.One2many('stock.request.item', 'request_picking_id', string='Alternative Stock',domain=[('is_alternative_product', '=', True),('available_alternative_product','=',False)])
    available_alternative_item_ids = fields.One2many('stock.request.item', 'request_picking_id', string='Alternative Stock',domain=[('available_alternative_product', '=', True)])
    is_request_requisition = fields.Boolean(string='Is Request Requisition', default=False)
    is_return_requisition = fields.Boolean(string='Is Request Requisition', default=False)
    is_so_consumption_delivery = fields.Boolean(string='Is Consumption Delivery', default=False)

    nspr_return_count = fields.Integer(string="NSPR Returns", compute="_compute_nspr_return_count")
    is_submit_requisition = fields.Boolean(string='Is Submit Requisition', default=False)
    allocate_by = fields.Many2one('res.partner', string="Allocated By")
    delivery_location = fields.Many2one('stock.location', string='Delivery From',domain="[('id','in',delivery_location_ids)]")
    delivery_location_ids = fields.Many2many('stock.location', string='Delivery From', compute='_compute_partner_location_id')
    requisition_no = fields.Char(string='NSPR Reference')
    nsp_item_received = fields.Boolean(default=False, store=True)
    nsp_transit = fields.Boolean(default=False, store=True)
    is_requisition = fields.Boolean(default=False, compute='_compute_is_requisition', store=True)
    is_alternative_requisition = fields.Boolean(default=False, compute='_compute_is_alternative_requisition', store=True)
    total_confirm_requisition_nmbr = fields.Float(string='Total Requisition Product', compute='_compute_total_confirm_requisition', store=True)
    total_cancel_requisition_nmbr = fields.Float(string='Total Cancel Product', compute='_compute_total_cancel_requisition', store=True)
    total_assigned_requisition_nmbr = fields.Float(string='Total Allocation Product',compute='_compute_total_assigned_requisition', store=True)
    total_done_requisition_nmbr = fields.Float(string='Total Received Product', compute='_compute_total_done_requisition', store=True)
    confirm_alternative_requisition_nmbr = fields.Float(string='Total Requisition Product',compute='_compute_total_confirm_alternative_requisition', store=True)
    cancel_alternative_requisition_nmbr = fields.Float(string='Total Cancel Product',compute='_compute_total_cancel_alternative_requisition', store=True)
    assigned_alternative_requisition_nmbr = fields.Float(string='Total Allocation Product',compute='_compute_total_assigned_alternative_requisition', store=True)
    done_alternative_requisition_nmbr = fields.Float(string='Total Received Product',compute='_compute_total_done_alternative_requisition', store=True)
    receive_button = fields.Boolean(default=False, compute='receive_button_value', store=True)
    alternative_receive_button = fields.Boolean(default=False, compute='alternative_receive_button_value', store=True)
    submit_requisition = fields.Boolean(default=False, store=True)
    sales_return_count = fields.Integer(string="Returns", compute="_compute_nspr_sales_return_count")
    alternative_page = fields.Boolean(string="Show Alternative", compute="_compute_show_alternative_page",store=True)
    stock_request_page = fields.Boolean(string="Show Stock Request", compute="_compute_show_alternative_page",store=True)
    available_alternative_page = fields.Boolean(string="Available Alternative Stock", compute="_compute_show_alternative_page",store=True)

    # QMS Data Field
    qms_no = fields.Char(string='QMS No')
    qms_create_date = fields.Char(string='QMS Create Date')
    visitor_phone = fields.Char(string='Visitor Phone')
    visitor_name = fields.Char(string='Visitor Name')
    customer_type = fields.Char(string='Customer Type')
    product_ctg = fields.Char(string='Product Category')

    cn = fields.Many2one('courier.receive.line', string="Courier CN")
    show_qms_info = fields.Boolean(compute="_compute_qms_info_show")
    nspr_invoice_count = fields.Integer(string="NSPR Returns", compute="_compute_nspr_invoice_count")
    nspr_invoice_button = fields.Boolean(string="NSPR Inoice", compute="action_nspr_invoice_button")
    requisition_lot_assign_permission = fields.Boolean(compute="lot_assign_permission", default=False)

    @api.depends('branch_id')
    def _compute_qms_info_show(self):
        for rec in self:
            rec.show_qms_info = False
            if rec.branch_id and rec.branch_id.qms_information:
                rec.show_qms_info = True


    @api.depends('stock_request_item_ids','alternative_request_item_ids')
    def _compute_show_alternative_page(self):
        for rec in self:
            rec.alternative_page = any( item.is_alternative_product for item in rec.alternative_request_item_ids)
            rec.available_alternative_page = any( item.available_alternative_product for item in rec.available_alternative_item_ids)
            rec.stock_request_page = bool(rec.stock_request_item_ids)

    def _compute_nspr_sales_return_count(self):
        for picking in self:
            picking.sales_return_count=self.env['nsp.sales.return'].search_count([('nsp_id', 'in', self.ids)])

    def _compute_nspr_return_count(self):
        for picking in self:
            # Search for pickings where the origin starts with "Return of " followed by the current picking's name
            picking.nspr_return_count = self.env['stock.picking'].search_count([
                ('nspr_return_from_parent', '=', True),
                ('origin', 'ilike', 'Return of %{}'.format(picking.name))
            ])

    def action_view_nspr_returns(self):
        nspr_returns = self.env['stock.picking'].search([
            ('nspr_return_from_parent', '=', True),
            ('origin', 'ilike', 'Return of %{}'.format(self.name))
        ])
        action = self.env.ref('stock.action_picking_tree_all').read()[0]
        action['domain'] = [('id', 'in', nspr_returns.ids)]
        action['context'] = dict(self.env.context, create=False)
        return action

    @api.onchange('non_serial_custom')
    def _onchange_non_serial_custom(self):
        for rec in self:
            if rec.non_serial_custom:
                rec.branch_id = self.env.user.branch_id.id
            else:
                rec.branch_id = False

    @api.onchange('branch_id')
    def _onchange_branch_id(self):
        status = self.env['repair.status'].search([('repair_status', '=ilike', 'Transfer To Branch%')], limit=1)
        if self.branch_id and self.destination_type == status.id:
            returnable_warehouses = self.env['stock.warehouse'].search(
                [('branch_id', '=', self.branch_id.id), ('is_returnable_warehouse', '=', True)])
            picking_type_ids = self.env['stock.picking.type'].search(
                [('warehouse_id', 'in', returnable_warehouses.ids), ('sequence_code', '=', 'INT')])
            return {'domain': {'picking_type_id': [('id', 'in', picking_type_ids.ids)]}}

        if self.non_serial_custom:
            for rec in self:
                if rec.branch_id:
                    warehouses = self.env['stock.warehouse'].search([
                        ('is_returnable_warehouse', '=', True),
                        ('branch_id', '=', rec.branch_id.id),
                        ('is_engineering_warehouse','=', False),
                    ])

                    if warehouses:
                        location_ids = warehouses.mapped('lot_stock_id').ids
                        domain = {'location_dest_id': [('id', 'in', location_ids)]}
                        rec.location_dest_id = location_ids[0] if location_ids else False
                        rec.stock_type_id = warehouses.stock_type
                        rec.picking_type_id = warehouses.in_type_id
                        domain['picking_type_id'] = [('id', 'in', warehouses.in_type_id.ids)]
                        rec._onchange_picking_type_id()
                        return {'domain': domain}
                    else:
                        rec.location_dest_id = False
                        return {'domain': {'location_dest_id': [('id', '=', False)]}}
                else:
                    rec.location_dest_id = False
                    return {'domain': {'location_dest_id': [('id', '=', False)]}}

        elif self.non_serial_delivery:
            for rec in self:
                if rec.branch_id:
                    warehouses = self.env['stock.warehouse'].search([
                        ('is_warranty_warehouse', '=', True),
                        ('branch_id', '=', rec.branch_id.id)
                    ])

                    if warehouses:
                        location_ids = warehouses.mapped('lot_stock_id').ids
                        domain = {'location_dest_id': [('id', 'in', location_ids)]}

                        # rec.location_dest_id = location_ids[0] if location_ids else False
                        rec.stock_type_id = warehouses.stock_type
                        # rec.picking_type_id = warehouses.in_type_id
                        return {'domain': domain}
                    else:
                        rec.location_dest_id = False
                        return {'domain': {'location_dest_id': [('id', '=', False)]}}
                else:
                    rec.location_dest_id = False
                    return {'domain': {'location_dest_id': [('id', '=', False)]}}

    @api.depends('move_ids')
    def _compute_has_kits(self):
        for picking in self:
            if self.env['ir.model.fields'].sudo().search([('name', '=', 'bom_line_id'), ('model', '=', 'stock.move')]):
                picking.has_kits = any(picking.move_ids.mapped('bom_line_id'))
            else:
                picking.has_kits = False

    @api.model
    def create(self, vals):
        res = super(NonSerialProductReceiveFromCustomerInherit, self).create(vals)
        if vals.get('non_serial_receive', _('New')) == _('New'):
            if res.picking_type_id.code == 'incoming' \
                    and res.non_serial_custom == True:
                val = self.env['ir.sequence'].next_by_code('non.serial.product.receive') or _('New')
                res.name = val
        for line in res.move_ids_without_package:
            line.branch_id = res.branch_id.id
            line.origin = res.name
        self.env['nspr.parts.transfer'].create({
            'picking_id': res.id,
            'picking_name': res.name,
        })
        return res

    def _compute_nsp_status(self):
        for rec in self:
            received_nsp = self.env['stock.picking'].search([('non_serial_custom', '=', True), ('id', '=', rec.id)],
                                                            limit=1)

            if received_nsp.nspr_partially_tag:
                rec.nsp_status = 'partially'
            elif received_nsp.nspr_return_tag:
                rec.nsp_status = 'return_to_customer'
            elif received_nsp.nspr_sales_return_tag:
                rec.nsp_status = 'sales_returned'
            elif received_nsp.nspr_delivery_tag:
                rec.nsp_status = 'delivered'
            elif received_nsp.nsp_transit:
                rec.nsp_status = 'nsp_transit'
            elif received_nsp.submit_requisition:
                rec.nsp_status = 'nsp_requisition'
            elif received_nsp.nsp_item_received:
                rec.nsp_status = 'nsp_item_received'
            elif received_nsp.state == 'done':
                rec.nsp_status = 'nsp_received'
            else:
                rec.nsp_status = 'pending'

    @api.depends('state')
    def _compute_delivery_count(self):
        for rec in self:
            delivery_count = self.env['stock.picking'].search_count([('origin', '=', rec.name)])
            rec.delivery_count = delivery_count

    @api.onchange("partner_id")
    def onchange_partner(self):
        if self.non_serial_custom:
            warehouses = self.env['stock.warehouse'].search([
                ('is_returnable_warehouse', '=', True),
                ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.env.company.id)
            ])
            picking_type = self.env['stock.picking.type'].search(
                [('warehouse_id', 'in', warehouses.ids),
                 ('code', '=', 'incoming')])
            return {'domain': {'picking_type_id': [('id', 'in', picking_type.ids)]}}
        elif self.non_serial_delivery:
            warehouses = self.env['stock.warehouse'].search([
                ('is_warranty_warehouse', '=', True), ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.env.company.id)
            ])
            picking_type = self.env['stock.picking.type'].search(
                [('warehouse_id', 'in', warehouses.ids),
                 ('code', '=', 'outgoing')])
            return {'domain': {'picking_type_id': [('id', 'in', picking_type.ids)]}}

        else:
            return super().onchange_partner()

    def action_sales_return(self):
        self.sale_returned = True
        return

    def action_non_serial_delivery(self):
        self.ensure_one()
        # self.location_id = self.delivery_location.id
        line = []
        for rec in self:
            non_serial_product_receive_id = self.env['stock.picking'].search([('name', '=', rec.name)])
            user = self.env['res.users'].browse(self._context.get('uid'))
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', rec.branch_id.id),
                ('company_id', '=', user.company_id.id),
                ('is_warranty_warehouse', '=', True),
            ])
            picking_type = self.env['stock.picking.type'].search(
                [('company_id', '=', user.company_id.id),('default_location_src_id', '=', self.delivery_location.id),
                 ('code', '=', 'outgoing')],limit=1)
            stock_type = self.env['stock.type.config'].search([('name', '=', 'Warranty')], limit=1)
            get_warranty_warehouse = []
            line = [(5, 0, 0)]

            all_returns = self.env['stock.picking'].search(
                [('origin', 'ilike', 'Return of %{}'.format(self.name))])
            total_return_qty = sum(all_returns.mapped('move_ids_without_package.quantity'))
            all_deliveries = self.env['stock.picking'].search([('origin', '=', self.name)])
            total_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package.quantity'))
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.id)])
            # total_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids'))
            original_qty = sum(self.move_ids_without_package.mapped('quantity'))


            # Loop through each move line in the current record
            for i in rec.move_ids_without_package:
                alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('is_alternative_product', '=', True),('nspr_picking_state','=','done'),('request_picking_id','=',self.id)],limit=1)
                available_alternative_product = self.env['stock.request.item'].search(
                    [('main_product_id', '=', i.product_id.id), ('available_alternative_product', '=', True),('request_picking_id', '=', self.id)], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                        product = available_alternative_product.product_id
                else:
                    product = i.product_id


                    # Calculate remaining quantity for the current move line's product
                original_line_qty = i.quantity  # Original quantity done for this move line

                # Filter related returns and deliveries by product_id to get the relevant quantities
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(
                    lambda x: x.product == i.product_id).mapped('done'))
                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(
                        lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(
                        lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(
                        lambda x: x.product_id == product).mapped('quantity'))

                total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(
                    lambda x: x.product_id == i.product_id).mapped('quantity'))

                # Calculate the remaining quantity for the specific move line's product
                remaining_line_qty = original_line_qty - (
                        total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty
                )
                if remaining_line_qty <= 0:
                    continue
                last_purchase_line = self.env['purchase.order.line'].search([
                    ('product_id', '=', i.product_id.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                ], limit=1, order='date_planned desc')
                # Append the move line to the lines list with the correct remaining quantity and details
                vals = (0, 0, {
                    'received_product_id': product.id,
                    'received_product_qty': original_line_qty,
                    'product_id': product.id,
                    'description_picking': i.product_id.product_tmpl_id.name,
                    'name': i.product_id.product_tmpl_id.name,
                    'product_uom': i.product_id.uom_id.id,
                    'product_uom_qty': remaining_line_qty,  # Remaining quantity for this specific product
                    'picking_type_id': i.picking_type_id.id,
                    'location_id': self.delivery_location.id,  # Source location
                    'location_dest_id': 5,  # Adjust this dynamically if needed
                    'branch_id': i.branch_id.id,
                    'unit_price':i.product_id.standard_price,
                    'last_purchase_price':last_purchase_line.price_unit,
                })
                line.append(vals)

            # Return the action to open a form view for creating a delivery picking
            return {
                'name': _('Delivery'),
                'view_mode': 'form',
                'res_model': 'stock.picking',
                'views': [(self.env.ref('usl_service_erp.view_non_serial_product_delivery_form').id, 'form')],
                'type': 'ir.actions.act_window',
                'context': {
                    'default_partner_id': non_serial_product_receive_id.partner_id.id,
                    'default_stock_type_id': stock_type.id,
                    'default_origin': non_serial_product_receive_id.name,
                    'default_move_ids_without_package': line,
                    'default_non_serial_delivery': True,
                    'default_branch_id' : non_serial_product_receive_id.branch_id.id,
                    # 'domain': {'picking_type_id': [('id', 'in', picking_type.ids)]}
                    'default_picking_type_id':  picking_type.id
                },
            }

    def action_test(self):
        engineers = self.env['nsp.sales.return'].search([('nsp_id', '=', self.id)])
        if engineers:

            result = self.env["ir.actions.actions"]._for_xml_id('usl_service_erp.action_nsp_sales_return')
            # override the context to get rid of the default filtering on operation type
            result['context'] = {'default_nsp_id': self.id,
                                 'default_reference_1':self.name}
            res = self.env.ref('usl_service_erp.view_nsp_sales_return_form', False)
            form_view = [(res and res.id or False, 'form')]
            result['views'] = form_view + [(state, view) for state, view in result.get('views', []) if
                                           view != 'form']
            # result['res_id'] = engineers.id
            return result
        else:
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'nsp.sales.return',
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.view_nsp_sales_return_form').id,
                'context': {'default_nsp_id': self.id,
                            'default_reference_1':self.name}
            }

    def action_view_sales_returns(self):
        # Search for sales returns related to this picking
        sales_returns = self.env['nsp.sales.return'].search([('nsp_id', 'in', self.ids)])

        # Return action to open sales return records in a list view
        return {
            'name': _('Sales Returns'),
            'type': 'ir.actions.act_window',
            'res_model': 'nsp.sales.return',
            'view_mode': 'list,form',
            'domain': [('id', 'in', sales_returns.ids)],
            # 'context': {'default_nsp_id': self.id},
            'context': dict(self.env.context, default_origin=self.name, create=False)
        }

    def action_delivery(self):
        self.ensure_one()
        # Search for related deliveries based on the origin
        delivered_non_serial_products = self.env['stock.picking'].search([('origin', '=', self.name)])

        # Return action to open the deliveries in a list view
        return {
            'name': _('Non-Serial Product Deliveries'),
            'type': 'ir.actions.act_window',
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'domain': [('id', 'in', delivered_non_serial_products.ids)],
            'context': dict(self.env.context, default_origin=self.name, create=False)
        }

    def action_create_requisition(self):
        self.is_submit_requisition = True
        self.submit_requisition = True
        self.nsp_transit = False
        requisition_model = self.env['stock.picking']
        location_groups = defaultdict(list)
        valid_items = self.stock_request_item_ids.filtered(
            lambda item: item.nspr_picking_state not in ['cancel', 'confirmed', 'assigned', 'done'])
        if not valid_items:
            raise ValidationError(_('No valid items to create a requisition. All items have already been processed.'))

        # Group valid items by location and destination
        for item in valid_items:
            location_key = (item.location_id.id, item.location_dest_id.id)
            location_groups[location_key].append(item)

        requisitions = []

        for (location_id, location_dest_id), items in location_groups.items():
            move_lines = []

            for item in items:
                move_lines.append((0, 0, {
                    'product_id': item.product_id.id,
                    'description_picking': item.product_id.product_tmpl_id.name,
                    'name': item.product_id.product_tmpl_id.name,
                    'product_uom': item.product_id.product_tmpl_id.uom_id.id,
                    'product_uom_qty': item.demand_qty,
                    'location_id': item.location_id.id,
                    'location_dest_id': item.location_dest_id.id,
                    'partner_id': self.env.user.partner_id.id,
                    'ref': item.reference,
                }))

            requisition = requisition_model.create({
                'requisition_no': self.name,
                'partner_id': self.env.user.partner_id.id,
                'branch_id': self.env.user.branch_id.id,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
                'picking_type_id': self.env.ref('stock.picking_type_internal').id,
                'move_ids_without_package': move_lines,
            })
            requisition.is_request_requisition = True
            requisition.state = 'confirmed'
            requisitions.append(requisition)
            for item in items:
                item.requisition_picking_id = requisition.id
                item.nspr_picking_state = requisition.state
                item.requisition_status = 'pending'
                item.button_hide = True

        if requisitions:
            message_id = self.env['done.message'].create(
                {'message': 'Your Requisitions have been submitted successfully!'})
            return {
                'name': 'Message',
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'done.message',
                'res_id': message_id.id,
                'target': 'new'
            }
    def action_create_alternative_requisition(self):
        self.is_submit_requisition = True
        self.submit_requisition = True
        self.nsp_transit = False
        requisition_model = self.env['stock.picking']
        location_groups = defaultdict(list)
        valid_items = self.alternative_request_item_ids.filtered(
            lambda item: item.nspr_picking_state not in ['cancel', 'confirmed', 'assigned', 'done'] and item.is_alternative_product==True)
        if not valid_items:
            raise ValidationError(_('No valid items to create a requisition. All items have already been processed.'))

        # Group valid items by location and destination
        for item in valid_items:
            location_key = (item.location_id.id, item.location_dest_id.id)
            location_groups[location_key].append(item)

        requisitions = []

        for (location_id, location_dest_id), items in location_groups.items():
            move_lines = []

            for item in items:
                move_lines.append((0, 0, {
                    'product_id': item.product_id.id,
                    'description_picking': item.product_id.product_tmpl_id.name,
                    'name': item.product_id.product_tmpl_id.name,
                    'product_uom': item.product_id.product_tmpl_id.uom_id.id,
                    'product_uom_qty': item.demand_qty,
                    'location_id': item.location_id.id,
                    'location_dest_id': item.location_dest_id.id,
                    'partner_id': self.env.user.partner_id.id,
                    'ref': item.reference,
                }))

            requisition = requisition_model.create({
                'requisition_no': self.name,
                'partner_id': self.env.user.partner_id.id,
                'branch_id': self.env.user.branch_id.id,
                'location_id': location_id,
                'location_dest_id': location_dest_id,
                'picking_type_id': self.env.ref('stock.picking_type_internal').id,
                'move_ids_without_package': move_lines,
            })
            requisition.is_request_requisition = True
            requisition.state = 'confirmed'
            requisitions.append(requisition)
            for item in items:
                item.requisition_picking_id = requisition.id
                item.nspr_picking_state = requisition.state
                item.requisition_status = 'pending'
                item.button_hide = True

        if requisitions:
            message_id = self.env['done.message'].create(
                {'message': 'Your Requisitions have been submitted successfully!'})
            return {
                'name': 'Message',
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'done.message',
                'res_id': message_id.id,
                'target': 'new'
            }

    def action_confirm_custom(self):
        for rec in self:
            for stock_move in rec.move_ids_without_package:
                if stock_move.product_id.tracking == 'serial' and stock_move.product_uom_qty != stock_move.quantity:
                    raise ValidationError(
                        _("Demand and done quantity must be same, Please allocated lot/serial for each quantity of product:\n" + stock_move.product_id.name))
            rec.allocate_by = self.env.user.partner_id.id
            # rec.action_assign()
            rec.action_confirm()
            request_items = self.env['stock.request.item'].search([('requisition_picking_id', '=', rec.id)])
            for item in request_items:
                item.nspr_picking_state = rec.state
                item.requisition_status = 'allocated'
                item.cancel_request_line = True
                item.button_hide = True

    def action_receive_item(self):
        self.ensure_one()
        requisition = self.env['stock.picking'].search([('is_request_requisition', '=', True), ('requisition_no', '=', self.name)])
        items_data = []
        for item in self.stock_request_item_ids:
            if item.nspr_picking_state == 'assigned':
                items_data.append({
                    'product_id': item.product_id.id,
                    'demand_qty': item.demand_qty,
                    'requisition_picking_id': item.requisition_picking_id.id
                })
        return {
            'type': 'ir.actions.act_window',
            'name': 'Product Received',
            'view_mode': 'form',
            'res_model': 'product.received.wizard',
            'target': 'new',
            'context': {
                'default_ref': self.name,
                'default_picking_id': self.id,
                'default_items_data': items_data if items_data else [],
            }
        }
    def action_receive_alternative_item(self):
        self.ensure_one()
        requisition = self.env['stock.picking'].search([('is_request_requisition', '=', True), ('requisition_no', '=', self.name)])
        items_data = []
        for item in self.alternative_request_item_ids:
            if item.nspr_picking_state == 'assigned':
                items_data.append({
                    'product_id': item.product_id.id,
                    'demand_qty': item.demand_qty,
                    'requisition_picking_id': item.requisition_picking_id.id
                })
        return {
            'type': 'ir.actions.act_window',
            'name': 'Product Received',
            'view_mode': 'form',
            'res_model': 'product.received.wizard',
            'target': 'new',
            'context': {
                'default_ref': self.name,
                'default_picking_id': self.id,
                'default_items_data': items_data if items_data else [],
            }
        }

    @api.depends('branch_id')
    def _compute_partner_location_id(self):
        """Sets the Delivery location IDs based on the selected branch."""
        for rec in self:
            if self.non_serial_custom:
                if self.branch_id:
                    warranty_warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True),('branch_id', '=', rec.branch_id.id), ('is_engineering_warehouse','=',False)])
                    get_location_ids = warranty_warehouses.mapped('lot_stock_id')
                    delivery_location_id = self.env['stock.location'].search([('usage', '=', 'internal'), ('active', '=', True), ('id', 'in', get_location_ids.ids)]).ids
                    rec.delivery_location_ids = [(6, 0, delivery_location_id)]
                else:
                    rec.delivery_location_ids = [(6, 0, [])]
    @api.depends('stock_request_item_ids.nspr_picking_state', 'stock_request_item_ids.requisition_status')
    def _compute_is_requisition(self):
        for record in self:
            filtered_items = record.stock_request_item_ids.filtered(
                lambda r: r.product_id.id in record.move_ids_without_package.mapped('product_id.id') and r.requisition_status == 'pending' and (r.nspr_picking_state is None or r.nspr_picking_state == False))
            total_demand_qty = sum(item.demand_qty for item in filtered_items)
            if total_demand_qty:
                record.is_requisition = False
                record.nsp_transit = True
            else:
                record.is_requisition = True
                record.nsp_transit = False

    @api.depends('alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.requisition_status')
    def _compute_is_alternative_requisition(self):
        for record in self:
            filtered_items = record.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.requisition_status == 'pending' and (r.nspr_picking_state is None or r.nspr_picking_state == False) and r.is_alternative_product==True)
            total_demand_qty = sum(item.demand_qty for item in filtered_items)
            if total_demand_qty:
                record.is_alternative_requisition = False
                record.nsp_transit = True
            else:
                record.is_alternative_requisition = True
                record.nsp_transit = False

    @api.depends('stock_request_item_ids.nspr_picking_state', 'stock_request_item_ids.demand_qty')
    def _compute_total_confirm_requisition(self):
        for record in self:
            confirmed_items = record.stock_request_item_ids.filtered(
                lambda r: r.nspr_picking_state in ['confirmed', 'assigned', 'done', 'cancel'])
            record.total_confirm_requisition_nmbr = sum(item.demand_qty for item in confirmed_items)

    @api.depends('stock_request_item_ids.nspr_picking_state', 'stock_request_item_ids.demand_qty')
    def _compute_total_cancel_requisition(self):
        for record in self:
            canceled_items = record.stock_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'cancel')
            record.total_cancel_requisition_nmbr = sum(item.demand_qty for item in canceled_items)

    @api.depends('stock_request_item_ids.nspr_picking_state', 'stock_request_item_ids.demand_qty')
    def _compute_total_assigned_requisition(self):
        for record in self:
            assigned_items = record.stock_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'assigned')
            record.total_assigned_requisition_nmbr = sum(item.demand_qty for item in assigned_items)

    @api.depends('stock_request_item_ids.nspr_picking_state', 'stock_request_item_ids.demand_qty')
    def _compute_total_done_requisition(self):
        for record in self:
            done_items = record.stock_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'done')
            record.total_done_requisition_nmbr = sum(item.demand_qty for item in done_items)

    @api.depends('alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.demand_qty')
    def _compute_total_confirm_alternative_requisition(self):
        for record in self:
            confirmed_items = record.alternative_request_item_ids.filtered(
                lambda r: r.nspr_picking_state in ['confirmed', 'assigned', 'done', 'cancel'] and r.is_alternative_product==True)
            record.confirm_alternative_requisition_nmbr = sum(item.demand_qty for item in confirmed_items)

    @api.depends('alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.demand_qty')
    def _compute_total_cancel_alternative_requisition(self):
        for record in self:
            canceled_items = record.alternative_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'cancel' and r.is_alternative_product==True)
            record.cancel_alternative_requisition_nmbr = sum(item.demand_qty for item in canceled_items)

    @api.depends('alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.demand_qty')
    def _compute_total_assigned_alternative_requisition(self):
        for record in self:
            assigned_items = record.alternative_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'assigned' and r.is_alternative_product==True)
            record.assigned_alternative_requisition_nmbr = sum(item.demand_qty for item in assigned_items)

    @api.depends('alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.demand_qty')
    def _compute_total_done_alternative_requisition(self):
        for record in self:
            done_items = record.alternative_request_item_ids.filtered(lambda r: r.nspr_picking_state == 'done' and r.is_alternative_product==True)
            record.done_alternative_requisition_nmbr = sum(item.demand_qty for item in done_items)

    @api.depends('total_assigned_requisition_nmbr')
    def receive_button_value(self):
        for record in self:
            if record.total_assigned_requisition_nmbr > 0:
                record.receive_button = True
            else:
                record.receive_button = False

    @api.depends('assigned_alternative_requisition_nmbr')
    def alternative_receive_button_value(self):
        for record in self:
            if record.assigned_alternative_requisition_nmbr > 0:
                record.alternative_receive_button = True
            else:
                record.alternative_receive_button = False

    @api.onchange('qms_no')
    def onchange_qms_no(self):
        for rec in self:
            if rec.qms_no:
                record = self.env['queue.management.system'].search([('name', '=', rec.qms_no)])
                if record:
                    rec.qms_create_date = record.qms_create_date
                    rec.visitor_phone = record.visitor_num
                    rec.visitor_name = record.visitor_name
                    rec.customer_type = record.customer_type
                    rec.product_ctg = record.product_ctg
                else:
                    raise ValidationError( _('No valid QMS No is found. Please, Try another one'))

    @api.depends('state','non_serial_custom','nspr_delivery_tag','assigned_alternative_requisition_nmbr','alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.demand_qty','alternative_request_item_ids.nspr_picking_state', 'alternative_request_item_ids.requisition_status','nsp_status')
    def action_nspr_invoice_button(self):
        self.nspr_invoice_button = False
        self.ensure_one()

        all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.name))])
        all_deliveries = self.env['stock.picking'].search([('origin', '=', self.name)])
        all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.id)])

        lines = []
        for move in self.move_ids_without_package:
            # --- check alternative / available alternative ---
            alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id), ('is_alternative_product', '=', True),('nspr_picking_state', '=', 'done'), ('request_picking_id', '=', self.id)], limit=1)
            available_alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id),('available_alternative_product', '=', True), ('request_picking_id', '=', self.id)], limit=1)
            product = move.product_id
            if alternative_product:
                product = alternative_product.product_id
            elif available_alternative_product:
                product = available_alternative_product.product_id

            # --- calculate remaining qty for THIS move.product ---
            original_line_qty = move.quantity

            total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == move.product_id).mapped('done'))
            total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))
            total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))
            remaining_line_qty = original_line_qty - (total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty)

            # --- add One2many line ---
            price_diff = 0
            if alternative_product or available_alternative_product:
                main_price = product.list_price or 0.0
                alt_price = move.product_id.list_price or 0.0
                price_diff = alt_price - main_price
            if price_diff > 0:
                self.nspr_invoice_button = True



    def action_view_alternative_product_invoice(self):
        self.ensure_one()
        all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.name))])
        all_deliveries = self.env['stock.picking'].search([('origin', '=', self.name)])
        all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.id)])

        lines = []
        for move in self.move_ids_without_package:
            # --- check alternative / available alternative ---
            alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id),('is_alternative_product', '=', True),
                ('nspr_picking_state', '=', 'done'),('request_picking_id', '=', self.id)], limit=1)

            available_alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', move.product_id.id),('available_alternative_product', '=', True),('request_picking_id', '=', self.id)], limit=1)
            existing_invoices = self.env['account.move'].search([('ref', '=', self.name), ('move_type', '=', 'out_invoice'), ('state', '!=', 'cancel')])
            existing_invoice_lines = existing_invoices.mapped('invoice_line_ids')


            product = move.product_id
            if alternative_product:
                product = alternative_product.product_id
            elif available_alternative_product:
                product = available_alternative_product.product_id
            # else:
            #     product = move.product_id

            # --- calculate remaining qty for THIS move.product ---
            original_line_qty = move.quantity

            total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == move.product_id).mapped('done'))
            total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))
            total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == move.product_id).mapped('quantity'))

            remaining_line_qty = original_line_qty - (total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty)
            invoiced_qty = sum(existing_invoice_lines.filtered(lambda l: l.product_id == product).mapped('quantity'))
            # --- add One2many line ---
            price_diff = product.lst_price - move.product_id.lst_price
            if price_diff <= 0:
                continue
            if alternative_product or available_alternative_product:
                lines.append((0, 0, {
                    'product_id': move.product_id.id,
                    'alternative_product_id': product.id,
                    'product_qty': total_line_deliveries_qty-invoiced_qty,
                }))

        return {
            'type': 'ir.actions.act_window',
            'name': _('NSPR Invoice'),
            'view_mode': 'form',
            'res_model': 'nspr.invoice.wizard',
            'target': 'new',
            'context': {
                'default_picking_id': self.id,
                'default_wizard_line_ids': lines,
                'default_is_alternative': True,
            }
        }

    def action_view_invoice(self):
            return {
                'type': 'ir.actions.act_window',
                'name': 'View Invoice',
                'res_model': 'account.move',
                'view_mode': 'list,form',
                'domain': [('ref', 'ilike', self.name)],
            }

    def _compute_nspr_invoice_count(self):
        for rec in self:
            invoice_count = self.env['account.move'].search_count([('ref', '=', rec.name)])
            rec.nspr_invoice_count = invoice_count

    def button_validate(self):
        res = super(NonSerialProductReceiveFromCustomerInherit, self).button_validate()

        if self.non_serial_custom:
            for rec in self:
                # if hasattr(rec.move_ids_without_package,
                #            'total_warranty_stock_qty') and rec.move_ids_without_package.total_warranty_stock_qty > 0:
                # Check if any move has warranty stock
                has_warranty_stock = any(
                    move.total_warranty_stock_qty > 0
                    for move in rec.move_ids_without_package
                    if hasattr(move, 'total_warranty_stock_qty')
                )

                if has_warranty_stock:
                    # Prepare move lines
                    move_lines = []

                    all_returns = self.env['stock.picking'].search(
                        [('origin', 'ilike', 'Return of %{}'.format(self.name))])
                    all_deliveries = self.env['stock.picking'].search([('origin', '=', self.name)])
                    all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.id)])

                    # Get delivery location and picking type
                    picking_type = self.env['stock.picking.type'].search([
                        ('company_id', '=', self.env.company.id),
                        ('default_location_src_id', '=', self.delivery_location.id),
                        ('code', '=', 'outgoing')
                    ], limit=1)

                    stock_type = self.env['stock.type.config'].search([('name', '=', 'Warranty')], limit=1)

                    for move in rec.move_ids_without_package:
                        # Check for alternative products
                        alternative_product = self.env['stock.request.item'].search([
                            ('main_product_id', '=', move.product_id.id),
                            ('is_alternative_product', '=', True),
                            ('nspr_picking_state', '=', 'done'),
                            ('request_picking_id', '=', self.id)
                        ], limit=1)

                        available_alternative_product = self.env['stock.request.item'].search([
                            ('main_product_id', '=', move.product_id.id),
                            ('available_alternative_product', '=', True),
                            ('request_picking_id', '=', self.id)
                        ], limit=1)

                        if alternative_product:
                            product = alternative_product.product_id
                        elif available_alternative_product:
                            product = available_alternative_product.product_id
                        else:
                            product = move.product_id

                        # Calculate remaining quantity
                        original_line_qty = move.quantity

                        total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(
                            lambda x: x.product == move.product_id).mapped('done')) if all_sales_return else 0

                        total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(
                            lambda x: x.product_id == product).mapped('quantity')) if all_deliveries else 0

                        total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(
                            lambda x: x.product_id == move.product_id).mapped('quantity')) if all_returns else 0

                        remaining_line_qty = original_line_qty - (
                                total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty
                        )

                        # Get last purchase price
                        last_purchase_line = self.env['purchase.order.line'].search([
                            ('product_id', '=', move.product_id.id),
                            ('order_id.state', 'in', ['purchase', 'done']),
                        ], limit=1, order='date_planned desc')

                        # Create move line dictionary - use proper field names
                        move_line_vals = {
                            'product_id': product.id,
                            'name': move.product_id.product_tmpl_id.name,
                            'product_uom': move.product_id.uom_id.id,
                            'product_uom_qty': remaining_line_qty,
                            'location_id': self.delivery_location.id,
                            'location_dest_id': self.partner_id.property_stock_customer.id if self.partner_id else False,
                            'branch_id': self.branch_id.id,
                        }

                        # Add optional fields only if they exist
                        if hasattr(move.product_id, 'standard_price'):
                            move_line_vals['unit_price'] = move.product_id.standard_price

                        if last_purchase_line:
                            move_line_vals['last_purchase_price'] = last_purchase_line.price_unit

                        # Add to move lines list with proper ORM command
                        move_lines.append((0, 0, move_line_vals))

                    if move_lines:  # Only create delivery if there are items to deliver
                        # Create delivery picking with minimal required fields first
                        delivery_vals = {
                            'partner_id': self.partner_id.id,
                            'origin': self.name,
                            'non_serial_delivery': True,
                            'branch_id': self.branch_id.id,
                        }

                        # Add optional fields if they exist
                        if stock_type:
                            delivery_vals['stock_type_id'] = stock_type.id

                        if picking_type:
                            delivery_vals['picking_type_id'] = picking_type.id
                            delivery_vals['location_id'] = self.delivery_location.id
                            delivery_vals[
                                'location_dest_id'] = self.partner_id.property_stock_customer.id if self.partner_id else False

                        # Create the picking first without moves
                        delivery_picking = self.env['stock.picking'].create(delivery_vals)

                        # Now add the moves separately
                        for move_command in move_lines:
                            self.env['stock.move'].create({
                                'picking_id': delivery_picking.id,
                                **move_command[2]  # Unpack the move values
                            })

                        # Auto-reserve stock if available
                        delivery_picking.action_confirm()

                        # Check if we can auto-assign/reserve
                        try:
                            delivery_picking.action_assign()
                        except:
                            # If auto-assign fails, just continue
                            pass

                        # Return action to view the created delivery


        return res

    @api.depends('company_id','is_request_requisition')
    def lot_assign_permission(self):
        for rec in self:
            user = self.env.user
            if rec.is_request_requisition:
                if user.branch_id.id == rec.branch_id.id:
                    if user.has_groups('usl_service_erp.group_all_stock_admin'):
                        rec.requisition_lot_assign_permission = True
                    else:
                        rec.requisition_lot_assign_permission = False
                else:
                    rec.requisition_lot_assign_permission = False


class StockLocationInherit(models.Model):
    _inherit = 'stock.location'

    is_returnable_damage = fields.Boolean(string="Is a Returnable Damage?")
