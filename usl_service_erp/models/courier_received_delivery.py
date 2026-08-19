
from odoo import api, fields, models
from odoo.tools import ormcache
class CourierReceivedDelivery(models.Model):
    _name = 'courier.received.delivery'
    _description = 'Courier Received Delivery'
    _rec_name = 'delivery_cn_number'

    courier_id = fields.Many2one('courier.service',string="Courier Name", required=True)
    crdn = fields.Char(string="Delivery Number", required=True, copy=False, readonly=True, default=lambda self: ('New'))
    receive_cn = fields.Char(string="Received CN", compute='_compute_receive_cn', store=True)
    so_type = fields.Selection([('serial', 'Serial'), ('non_serial', 'Non-Serial') ], string="SO Type")
    so_serial = fields.Many2one('field.service', string="SO Serial")
    so_non_serial = fields.Many2one('stock.picking', string="SO Non-Serial")
    so_delivery_no = fields.Char(string="So Delivery No", store=True, readonly=True)
    delivery_product = fields.Many2one('product.product', string="Delivery Product", store=True, readonly=True)
    serial_number = fields.Char(string="Serial Number", compute="_compute_serial_number", store=True,)
    item_brand= fields.Many2one('product.brand', string="Item Brand", store=True, readonly=True)
    total_qty = fields.Float(string="Total QTY", store=True)
    delivery_cn_number = fields.Char(string="Delivery Courier CN")
    delivery_date = fields.Datetime(string="Delivery Date", default=fields.Datetime.now)
    delivery_by = fields.Char(string="Delivery By", readonly=True, default=lambda self: self.env.user.name)
    booking_date = fields.Date(string="Booking Date", default=fields.Date.context_today, required=True)
    booked_by = fields.Char(string="Booked By", required=True)
    remarks = fields.Text(string="Remarks")
    customer_name = fields.Char(compute="_compute_customer_name", store=True, string="Customer Name")
    customer_address = fields.Char(compute="_compute_customer_address", store=True, string="Customer Address")
    customer_mobile = fields.Char(compute="_compute_customer_mobile", store=True, string="Customer Mobile")
    customer_email = fields.Char(compute="_compute_customer_email", store=True, string="Customer Email")
    contact_person = fields.Char(related='courier_id.contact_person', string="Contact Person")
    courier_address = fields.Char(related='courier_id.address', string="Courier Address")
    courier_mobile = fields.Char(related='courier_id.mobile_no', string="Courier Mobile")
    courier_email = fields.Char(related='courier_id.email', string="Courier Email")
    state = fields.Selection([('draft', 'Draft'), ('confirmed', 'Confirmed')], default='draft', string='Status', required=True)
    so_serial_ids = fields.Many2many(
        'field.service',
        string="SO Serials",
    )
    so_non_serial_ids = fields.Many2many('stock.picking', string="SO Non-Serials",)
    line_ids = fields.One2many('courier.received.delivery.line', 'delivery_id', string="Delivery Lines")
    @api.onchange('so_serial')
    def _onchange_so_serial(self):
        if self.so_serial:
            domain = [('so_reference', '=', self.so_serial.id)]
            moves = self.env['stock.move'].search(domain)
            delivery_picking = moves.mapped('picking_id').filtered(lambda p: p.state == 'done' and p.picking_delivery is True)[:1]
            if delivery_picking:
                self.so_delivery_no = delivery_picking.name
                stockMove = self.env['stock.move'].search([('picking_id', '=', delivery_picking.id)], limit=1)
                self.delivery_product = stockMove.product_id
                self.total_qty = stockMove.product_qty
                productId = self.env['product.product'].search([('id', '=', stockMove.product_id.id)])
                tmpltId = self.env['product.template'].search([('id', '=', productId.product_tmpl_id.id)])
                productBrand = self.env['product.brand'].search([('id', '=', tmpltId.brand_id.id)])
                self.item_brand = productBrand.id
            else:
                self.so_delivery_no = ""
                self.delivery_product = ""
                self.total_qty = ""
                self.item_brand = ""

    @api.onchange('so_non_serial')
    def _onchange_so_non_serial(self):
        if self.so_non_serial:
            stockPicking = self.env['stock.picking'].search([('origin', '=', self.so_non_serial.name)], limit=1)
            if stockPicking:
                self.so_delivery_no = stockPicking.name
                stockMove = self.env['stock.move'].search([('picking_id', '=', stockPicking.id)], limit=1)
                self.delivery_product = stockMove.product_id
                self.total_qty = stockMove.product_qty
                productId = self.env['product.product'].search([('id', '=', stockMove.product_id.id)])
                tmpltId = self.env['product.template'].search([('id', '=', productId.product_tmpl_id.id)])
                productBrand = self.env['product.brand'].search([('id', '=', tmpltId.brand_id.id)])
                self.item_brand = productBrand.id
            else:
                self.so_delivery_no =""
                self.delivery_product = ""
                self.total_qty = ""
                self.item_brand = ""

    def action_confirm(self):
        for rec in self:
            rec.state = 'confirmed'

    # @api.model
    # def create(self, vals):
    #     if vals.get('crdn', 'New') == 'New':
    #         vals['crdn'] = self.env['ir.sequence'].next_by_code('courier.service') or 'New'
    #     return super(CourierReceivedDelivery, self).create(vals)

    @api.depends('so_type','so_serial')
    def _compute_serial_number(self):
        for rec in self:
            if rec.so_type == 'serial':
                rec.serial_number = rec.so_serial.imei_no

    # @api.constrains('so_type', 'so_serial', 'so_non_serial')
    # def _check_required_fields(self):
    #     for rec in self:
    #         if rec.so_type == 'serial' and not rec.so_serial:
    #             raise ValidationError("SO Serial is required when SO Type is 'Serial'.")
    #         elif rec.so_type == 'non_serial' and not rec.so_non_serial:
    #             raise ValidationError("SO Non-Serial is required when SO Type is 'Non-Serial'.")

    @api.depends('so_type', 'so_serial', 'so_non_serial')
    def _compute_customer_name(self):
        for record in self:
            if record.so_type == 'serial':
                record.customer_name = record.so_serial.customer_id.name
            elif record.so_type == 'non_serial':
                record.customer_name = record.so_non_serial.partner_id.name
            else:
                record.customer_name = ''

    @api.depends('so_type', 'so_serial', 'so_non_serial')
    def _compute_customer_address(self):
        for record in self:
            if record.so_type == 'serial':
                record.customer_address = record.so_serial.customer_id.contact_address
            elif record.so_type == 'non_serial':
                record.customer_address = record.so_non_serial.partner_id.contact_address
            else:
                record.customer_address = ''

    @api.depends('so_type', 'so_serial', 'so_non_serial')
    def _compute_customer_mobile(self):
        for record in self:
            if record.so_type == 'serial':
                record.customer_mobile = record.so_serial.customer_id.phone
            elif record.so_type == 'non_serial':
                record.customer_mobile = record.so_non_serial.partner_id.phone
            else:
                record.customer_mobile = ''

    @api.depends('so_type', 'so_serial', 'so_non_serial')
    def _compute_customer_email(self):
        for record in self:
            if record.so_type == 'serial':
                record.customer_email = record.so_serial.customer_id.email
            elif record.so_type == 'non_serial':
                record.customer_email = record.so_non_serial.partner_id.email
            else:
                record.customer_email = ''

    @api.depends('so_type', 'so_serial', 'so_non_serial')
    def _compute_receive_cn(self):
        for record in self:
            if record.so_type == 'serial':
                record.receive_cn = record.so_serial.cn.cn_number
            elif record.so_type == 'non_serial':
                record.receive_cn = record.so_non_serial.cn.cn_number


        # -------------------------------------------------------------------------
        # Default get
        # -------------------------------------------------------------------------
    @api.model
    def default_get(self, fields_list):
        """Populate lines when record is created with SOs in context."""
        res = super().default_get(fields_list)

        so_serial_ids = self.env.context.get('default_so_serial_ids')
        so_non_serial_ids = self.env.context.get('default_so_non_serial_ids')

        lines = [(5, 0, 0)]

        if so_serial_ids:
            if isinstance(so_serial_ids, int):
                so_serial_ids = [so_serial_ids]
            serial_orders = self.env['field.service'].browse(so_serial_ids)
            lines += self._prepare_lines_from_services(serial_orders)

        if so_non_serial_ids:
            if isinstance(so_non_serial_ids, int):
                so_non_serial_ids = [so_non_serial_ids]
            non_serial_orders = self.env['stock.picking'].browse(so_non_serial_ids)
            lines += self._prepare_lines_from_pickings(non_serial_orders)

        if lines != [(5, 0, 0)]:
            res['line_ids'] = lines

        return res

    # -------------------------------------------------------------------------
    # Onchange
    # -------------------------------------------------------------------------
    @api.onchange('so_serial_ids', 'so_non_serial_ids')
    def _onchange_so_ids(self):
        """Populate lines on change of SO selections."""
        lines = [(5, 0, 0)]

        if self.so_serial_ids:
            lines += self._prepare_lines_from_services(self.so_serial_ids)

        if self.so_non_serial_ids:
            lines += self._prepare_lines_from_pickings(self.so_non_serial_ids)

        self.line_ids = lines

    # -------------------------------------------------------------------------
    # Helpers
    # -------------------------------------------------------------------------
    def _prepare_lines_from_services(self, service_orders):
        """Build line dicts from field.service records (serial orders)."""
        lines = []
        for rec in service_orders:
            # find related picking
            received_cn = ''
            received_cn = rec._origin.cn.cn_number
            domain = [('so_reference', '=', rec._origin.id)]
            moves = self.env['stock.move'].sudo().search(domain)
            delivery_picking = moves.mapped('picking_id').filtered(
                lambda p: p.state == 'done' and p.picking_delivery is True
            )[:1]

            so_delivery_no = ''
            delivery_product = False
            total_qty = 0
            item_brand = False

            if delivery_picking:
                so_delivery_no = delivery_picking.name
                stock_move = self.env['stock.move'].search([('picking_id', '=', delivery_picking.id)], limit=1)
                if stock_move:
                    delivery_product = stock_move.product_id.id
                    total_qty = stock_move.product_qty
                    if stock_move.product_id.product_tmpl_id.brand_id:
                        item_brand = stock_move.product_id.product_tmpl_id.brand_id.id

            lines.append((0, 0, {
                'so_delivery_no': so_delivery_no,
                'serial_number': rec.imei_no,
                'delivery_product': delivery_product,
                'item_brand': item_brand,
                'total_qty': total_qty or 1,
                'customer_name': rec.customer_id.name if rec.customer_id else '',
                'customer_address': rec.customer_id.contact_address if rec.customer_id else '',
                'customer_mobile': rec.customer_id.phone if rec.customer_id else '',
                'customer_email': rec.customer_id.email if rec.customer_id else '',
                'receive_cn': received_cn,
            }))
        return lines

    def _prepare_lines_from_pickings(self, pickings):
        """Build line dicts from stock.picking records (non-serial)."""
        lines = []
        for picking in pickings:
            for move in picking.move_ids_without_package:
                productId = self.env['product.product'].search([('id', '=', move.product_id.id)])
                tmpltId = self.env['product.template'].search([('id', '=', productId.product_tmpl_id.id)])
                productBrand = self.env['product.brand'].search([('id', '=', tmpltId.brand_id.id)])
                lines.append((0, 0, {
                    'so_delivery_no': picking.name,
                    'delivery_product': move.product_id.id if move.product_id else False,
                    'item_brand': productBrand.id,
                    'total_qty': move.product_uom_qty,
                    'customer_name': picking.partner_id.name if picking.partner_id else '',
                    'customer_address': picking.partner_id.contact_address if picking.partner_id else '',
                    'customer_mobile': picking.partner_id.phone if picking.partner_id else '',
                    'customer_email': picking.partner_id.email if picking.partner_id else '',
                }))
        return lines

    @api.model
    @ormcache('self._uid')
    def _get_excluded_serial_ids(self):
        """Get excluded serial IDs with caching."""
        deliveries = self.env['courier.received.delivery'].sudo().search([])
        used_from_m2m = deliveries.mapped('so_serial_ids').ids
        used_from_m2one = deliveries.mapped('so_serial').ids if 'so_serial' in deliveries._fields else []
        return list(set(used_from_m2m + used_from_m2one))

    @api.model
    @ormcache('self._uid')
    def _get_excluded_non_serial_ids(self):
        """Get excluded non-serial IDs with caching."""
        deliveries = self.env['courier.received.delivery'].sudo().search([])
        used_from_m2m = deliveries.mapped('so_non_serial_ids').ids
        used_from_m2one = deliveries.mapped('so_non_serial').ids if 'so_non_serial' in deliveries._fields else []
        return list(set(used_from_m2m + used_from_m2one))

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        """Override fields_get to provide dynamic domain."""
        res = super().fields_get(allfields, attributes)

        if 'so_serial_ids' in res:
            exclude_ids = self._get_excluded_serial_ids()
            res['so_serial_ids']['domain'] = [
                ('service_type', '=', 'Courier Service'),
                ('repair_status1.repair_status', '=', 'Closed/Delivered'),
                ('id', 'not in', exclude_ids)
            ]
        if 'so_serial' in res:
            exclude_ids = self._get_excluded_serial_ids()
            res['so_serial']['domain'] = [
                ('service_type', '=', 'Courier Service'),
                ('repair_status1.repair_status', '=', 'Closed/Delivered'),
                ('id', 'not in', exclude_ids)
            ]

        if 'so_non_serial_ids' in res:
            exclude_ids = self._get_excluded_non_serial_ids()
            res['so_non_serial_ids']['domain'] = [
                ('name', 'ilike', 'NSPD'),
                ('id', 'not in', exclude_ids)
            ]
        if 'so_non_serial' in res:
            exclude_ids = self._get_excluded_non_serial_ids()
            res['so_non_serial']['domain'] = [
                ('name', 'ilike', 'NSPD'),
                ('id', 'not in', exclude_ids)
            ]

        return res

    @api.model
    def create(self, vals):
        if vals.get('crdn', 'New') == 'New':
            vals['crdn'] = self.env['ir.sequence'].next_by_code('courier.received.delivery') or 'New'
        res = super().create(vals)

        if vals.get('so_serial_ids'):
            serial_ids = []
            for command in vals['so_serial_ids']:
                if command[0] == 6:  # replace all
                    serial_ids += command[2]
                elif command[0] == 4:  # add single
                    serial_ids.append(command[1])
            if serial_ids:
                serial_orders = self.env['field.service'].browse(serial_ids)
                res.line_ids = [(5, 0, 0)] + res._prepare_lines_from_services(serial_orders)

        if vals.get('so_non_serial_ids'):
            picking_ids = []
            for command in vals['so_non_serial_ids']:
                if command[0] == 6:
                    picking_ids += command[2]
                elif command[0] == 4:
                    picking_ids.append(command[1])
            if picking_ids:
                non_serial_orders = self.env['stock.picking'].browse(picking_ids)
                res.line_ids = [(5, 0, 0)] + res._prepare_lines_from_pickings(non_serial_orders)

        return res

    def write(self, vals):
        res = super().write(vals)
        for rec in self:
            if 'so_serial_ids' in vals:
                serial_ids = []
                for command in vals['so_serial_ids']:
                    if command[0] == 6:
                        serial_ids += command[2]
                    elif command[0] == 4:
                        serial_ids.append(command[1])
                if serial_ids:
                    serial_orders = rec.env['field.service'].browse(serial_ids)
                    rec.line_ids = [(5, 0, 0)] + rec._prepare_lines_from_services(serial_orders)

            if 'so_non_serial_ids' in vals:
                picking_ids = []
                for command in vals['so_non_serial_ids']:
                    if command[0] == 6:
                        picking_ids += command[2]
                    elif command[0] == 4:
                        picking_ids.append(command[1])
                if picking_ids:
                    non_serial_orders = rec.env['stock.picking'].browse(picking_ids)
                    rec.line_ids = [(5, 0, 0)] + rec._prepare_lines_from_pickings(non_serial_orders)

        return res


class CourierReceivedDeliveryLine(models.Model):
    _name = 'courier.received.delivery.line'
    _description = 'Courier Received Delivery Line'

    delivery_id = fields.Many2one('courier.received.delivery', string="Delivery", ondelete='cascade')

    so_delivery_no = fields.Char(string="SO Delivery No", readonly=True)
    delivery_product = fields.Many2one('product.product', string="Delivery Product", readonly=True)
    serial_number = fields.Char(string="Serial Number", readonly=True)
    item_brand = fields.Many2one('product.brand', string="Item Brand", readonly=True)
    total_qty = fields.Float(string="Total QTY", readonly=True)

    receive_cn = fields.Char(string="Received CN")

    customer_name = fields.Char(string="Customer Name", readonly=True)
    customer_address = fields.Char(string="Customer Address", readonly=True)
    customer_mobile = fields.Char(string="Customer Mobile", readonly=True)
    customer_email = fields.Char(string="Customer Email", readonly=True)
    delivery_cn_number = fields.Char(string="Delivery Courier CN", required=True)
    delivery_date = fields.Datetime(string="Delivery Date", default=fields.Datetime.now,)
