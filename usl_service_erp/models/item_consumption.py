from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from datetime import datetime


class ItemConsumption(models.Model):
    _name = 'item.consumption'
    _description = 'Item Consumption'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'ref'

    ref = fields.Char(readonly=True, default=lambda self: _('New'), string="Item Consumption")
    order_id = fields.Many2one('field.service', string="Service Order", default=lambda self: self.id, readonly=True)
    imei_no = fields.Char(string='IMEI/Serial No', readonly=False)
    order_date = fields.Datetime(string="Order Date", readonly=False)
    branch_id = fields.Many2one("res.branch", readonly=True)
    customer_id = fields.Many2one('res.partner', related='order_id.customer_id', string="Customer")
    current_branch = fields.Char(string="Current Branch", tracking=True, readonly=True)
    departments = fields.Char(string="Department", readonly=False)
    item_consumption_line_ids = fields.One2many('item.consumption.lines', 'item_consumption_id')
    diagnosis_repair_ids = fields.Many2one('diagnosis.repair')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed')],
        default='draft', string="Status")
    repair_status1 = fields.Char(string='Repair Status', tracking=True)

    @api.model
    def create(self, vals):
        if vals.get('ref', _('New')) == _('New'):
            vals['ref'] = self.env['ir.sequence'].next_by_code('item.consumption') \
                          or _('New')
        res = super(ItemConsumption, self).create(vals)
        return res

    def action_reset_to_draft(self):
        self.state = 'draft'
        for line in self.item_consumption_line_ids:
            line.qty = 1


class ItemConsumptionLines(models.Model):
    _name = "item.consumption.lines"
    _description = "Item Consumption Lines"

    item_consumption_id = fields.Many2one('item.consumption')
    part = fields.Many2one('product.product', string="Part", tracking=True, required=True)
    part_check = fields.Integer(string="Stock Availability", compute='_compute_available_part')
    qty = fields.Integer(string="Quantity", default=1, readonly=True)
    consumption_status = fields.Selection(
        [('used', 'Used'),
         ('unused', 'Unused')],
        string="Consumption Status", readonly="True"
    )
    bad_ct_serial_no = fields.Char(string="Bad CT/Serial No")
    good_ct_serial_no = fields.Many2one('stock.lot', string="Good CT/Serial No",
                                        domain="[('id','in',good_ct)]")
    good_ct = fields.Many2many('stock.lot', compute="_get_good_ct")
    task_status1 = fields.Many2one('repair.status', string="Task Status")
    remark = fields.Char(string="Remark")
    good_ct_serial_picking = fields.Char(string="Good CT Picking")
    bad_ct_serial_picking = fields.Char(string="Bad CT Picking")
    rep_seq = fields.Char(string='Token')


    @api.model
    def write(self, vals):
        res = super(ItemConsumptionLines, self).write(vals)
        try:
            if vals['remark']:
                remarks = self.env['remarks.history'].search([('order_id', '=', self.item_consumption_id.order_id.id)])
                if not remarks.id:
                    remark1 = self.env['remarks.history'].create({'order_id': self.item_consumption_id.order_id.id})
                    self.env['remarks.lines'].create({'remark_id': remark1.id,
                                                      'remarks': self.remark,
                                                      'remarked_by': self.env.user.id,
                                                      'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                                      'remarked_place': 'Item Consumption',
                                                      })
                else:
                    value = []
                    vals = (0, 0, {
                        'remarks': self.remark,
                        'remark_id': remarks.id,
                        'remarked_by': self.env.user.id,
                        'remarked_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'remarked_place': 'Item Consumption',
                    })
                    value.append(vals)
                    remarks.remarks_lines_ids = value
                return res
        except:
            return res

    @api.depends('part')
    def _get_good_ct(self):
        for rec in self:
            location_id = rec.env.user.context_default_warehouse_id.lot_stock_id.id
            product_id = rec.part.id
            stock_quant_data = self.env['stock.quant'].search([
                ('location_id', '=', location_id),
                ('product_id', '=', product_id),
                ('reserved_quantity', '=', 0),
            ])
            get_assign_lot = self.env['item.consumption.lines'].search(
                [('part', '=', product_id)]).good_ct_serial_no.ids

            get_eng_location_lot = self.env['stock.lot'].search([('id', 'in', stock_quant_data.lot_id.ids)])
            get_saved_lot = self.env['stock.lot'].search([('id', 'in', get_assign_lot)])
            existing_consumption_lot = self.env['stock.lot'].search(
                [('id', 'in', rec.item_consumption_id.item_consumption_line_ids.good_ct_serial_no.ids)])

            actual_lots = get_eng_location_lot - get_saved_lot - existing_consumption_lot
            rec.good_ct = actual_lots

    @api.onchange('part')
    def _onchange_part(self):
        for rec in self:
            location_id = rec.env.user.context_default_warehouse_id.lot_stock_id.id
            product_id = rec.part.id
            stock_quant_data = self.env['stock.quant'].search([
                ('location_id', '=', location_id),
                ('product_id', '=', product_id),
                ('reserved_quantity', '=', 0),
            ])
            get_assign_lot = self.env['item.consumption.lines'].search(
                [('part', '=', product_id)]).good_ct_serial_no.ids
            get_eng_location_lot = self.env['stock.lot'].search([('id', 'in', stock_quant_data.lot_id.ids)])
            get_saved_lot = self.env['stock.lot'].search([('id', 'in', get_assign_lot)])
            existing_consumption_lot = self.env['stock.lot'].search(
                [('id', 'in', rec.item_consumption_id.item_consumption_line_ids.good_ct_serial_no.ids)])
            actual_lots = get_eng_location_lot - get_saved_lot - existing_consumption_lot
            return {'domain': {'good_ct_serial_no': [('id', '=', actual_lots.ids)]}}

    @api.depends('part')
    def _compute_available_part(self):
        for rec in self:
            location_id = rec.part.warehouse_id.lot_stock_id.id
            rec.part_check = rec.part.with_context({'location': location_id}).free_qty

    def _show_available_product(self):
        for rec in self:
            location_id = rec.part.warehouse_id.lot_stock_id.id
            product_id = rec.part.id
            stock_quant_data = self.env['stock.quant'].search([
                ('location_id', '=', location_id),
                ('product_id', '=', product_id),
                ('reserved_quantity', '=', 0),
            ])
            return [('id', 'in', stock_quant_data.lot_id.ids)]

    def action_confirm(self):
        for rec in self:
            res = self.env['diagnosis.repair'].search([('order_id', '=', rec.item_consumption_id.order_id.id)])
            for line in rec:
                if line.consumption_status != 'used' and line.consumption_status != 'unused':
                    # for good ct
                    location_id = rec.env.user.context_default_warehouse_id.lot_stock_id.id
                    product_id = line.part.id
                    lot_id = line.good_ct_serial_no

                    picking_type_gd_ct = self.env['stock.picking.type'].search(
                        [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                         ('code', '=', 'outgoing')]).id

                    stock_quant_data = self.env['stock.quant'].search([
                        ('location_id', '=', location_id),
                        ('product_id', '=', product_id),
                        ('lot_id', '=', lot_id.id)
                    ])

                    stock_quant_data.reserved_quantity += line.qty

                    stock_picking_create_good_ct = self.env['stock.picking'].create({
                        'location_id': location_id,
                        'location_dest_id': 5,
                        'picking_type_id': picking_type_gd_ct,
                        'partner_id': line.item_consumption_id.order_id.customer_id.id,
                        'company_id': self.env.user.company_id.id,
                        'user_id': self.env.user.id,
                    })

                    create_stock_move_good_ct = self.env['stock.move'].create({
                        'company_id': stock_picking_create_good_ct.company_id.id,
                        'location_id': stock_picking_create_good_ct.location_id.id,
                        'location_dest_id': 5,
                        'product_id': product_id,
                        'product_uom_qty': line.qty,
                        'picking_id': stock_picking_create_good_ct.id,
                        'name': line.part.name,
                        'product_uom': line.part.product_tmpl_id.uom_id.id,
                    })

                    create_stock_move_line_good_ct = self.env['stock.move.line'].create({
                        'company_id': stock_picking_create_good_ct.company_id.id,
                        'location_id': stock_picking_create_good_ct.location_id.id,
                        'location_dest_id': 5,
                        'product_id': product_id,
                        'product_uom_qty': line.qty,
                        'lot_id': lot_id.id,
                        'lot_name': lot_id.name,
                        'picking_id': stock_picking_create_good_ct.id,
                        'product_uom_id': create_stock_move_good_ct.product_uom.id,
                        'move_id': create_stock_move_good_ct.id,
                    })

                    line.consumption_status = 'used'
                    stock_picking_create_good_ct.action_confirm()
                    line.good_ct_serial_picking = stock_picking_create_good_ct.name

                    # Parts storing on Returnable Damage Stock with lot for bad ct
                    location_id_returnable_damage = self.env['stock.location'].search(
                        [('branch_id', '=', self.item_consumption_id.branch_id.id),
                         ('is_returnable_damage', '=', True)], limit=1).id

                    picking_type_bad_ct = self.env['stock.picking.type'].search(
                        [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                         ('code', '=', 'incoming')], limit=1).id

                    available_product_lot = self.env['stock.lot'].search([
                        ('product_id', '=', product_id),
                        ('product_uom_id', '=', line.part.product_tmpl_id.uom_id.id),
                        ('name', '=', line.bad_ct_serial_no),
                        ('company_id', '=', self.env.user.company_id.id)])

                    if available_product_lot:
                        available_bad_product = self.env['stock.quant'].search([
                            ('location_id', 'not in', [4, 5]),
                            ('product_id', '=', product_id),
                            ('lot_id', '=', available_product_lot.id)
                        ])

                        if available_bad_product:
                            raise ValidationError(_("Available Same Lot"))
                        else:
                            stock_picking_create_bad_ct = self.env['stock.picking'].create({
                                'location_id': 5,
                                'location_dest_id': location_id_returnable_damage,
                                'picking_type_id': picking_type_bad_ct,
                                'partner_id': line.item_consumption_id.order_id.customer_id.id,
                                'company_id': self.env.user.company_id.id,
                                'user_id': self.env.user.id,
                            })

                            create_stock_move_bad_ct = self.env['stock.move'].create({
                                'company_id': stock_picking_create_bad_ct.company_id.id,
                                'location_id': 5,
                                'location_dest_id': stock_picking_create_bad_ct.location_dest_id.id,
                                'product_id': product_id,
                                'product_uom_qty': line.qty,
                                'picking_id': stock_picking_create_bad_ct.id,
                                'name': line.part.name,
                                'product_uom': line.part.product_tmpl_id.uom_id.id,
                                'bad_ct_serial_no': line.bad_ct_serial_no,
                            })

                            create_stock_move_line_bad_ct = self.env['stock.move.line'].create({
                                'company_id': stock_picking_create_bad_ct.company_id.id,
                                'location_id': 5,
                                'location_dest_id': stock_picking_create_bad_ct.location_dest_id.id,
                                'product_id': product_id,
                                'product_uom_qty': 0,
                                'qty_done': line.qty,
                                'lot_name': available_product_lot.name,
                                'picking_id': stock_picking_create_bad_ct.id,
                                'product_uom_id': create_stock_move_bad_ct.product_uom.id,
                                'move_id': create_stock_move_bad_ct.id,
                            })
                            stock_picking_create_bad_ct.action_confirm()
                            stock_picking_create_bad_ct.button_validate()
                            line.bad_ct_serial_picking = stock_picking_create_bad_ct.name
                    else:
                        stock_picking_create_new_bad_ct = self.env['stock.picking'].create({
                            'location_id': 5,
                            'location_dest_id': location_id_returnable_damage,
                            'picking_type_id': picking_type_bad_ct,
                            'partner_id': line.item_consumption_id.order_id.customer_id.id,
                            'company_id': self.env.user.company_id.id,
                            'user_id': self.env.user.id,
                        })

                        create_stock_move_new_bad_ct = self.env['stock.move'].create({
                            'company_id': stock_picking_create_new_bad_ct.company_id.id,
                            'location_id': 5,
                            'location_dest_id': stock_picking_create_new_bad_ct.location_dest_id.id,
                            'product_id': product_id,
                            'product_uom_qty': line.qty,
                            'picking_id': stock_picking_create_new_bad_ct.id,
                            'name': line.part.name,
                            'product_uom': line.part.product_tmpl_id.uom_id.id,
                            'bad_ct_serial_no': line.bad_ct_serial_no,
                        })

                        create_stock_move_line_new_bad_ct = self.env['stock.move.line'].create({
                            'company_id': stock_picking_create_new_bad_ct.company_id.id,
                            'location_id': 5,
                            'location_dest_id': stock_picking_create_new_bad_ct.location_dest_id.id,
                            'product_id': product_id,
                            'product_uom_qty': 0,
                            'qty_done': line.qty,
                            'product_uom_id': create_stock_move_new_bad_ct.product_uom.id,
                            'picking_id': stock_picking_create_new_bad_ct.id,
                            'lot_name': line.bad_ct_serial_no,
                            'move_id': create_stock_move_new_bad_ct.id
                        })

                        stock_picking_create_new_bad_ct.action_confirm()
                        stock_picking_create_new_bad_ct.button_validate()
                        line.bad_ct_serial_picking = stock_picking_create_new_bad_ct.name
                    for x in res.diagnosis_repair_lines_ids:
                        if x.rep_seq == line.rep_seq:
                            x.is_consumed = True
            self.item_consumption_id.state = 'confirmed'

    def cancel_consumption(self):
        for rec in self:
            res = self.env['diagnosis.repair'].search([('order_id', '=', rec.item_consumption_id.order_id.id)])
            if rec.consumption_status == 'used':
                product_id = rec.part.id

                # Good CT Cancel
                picking_id_good_ct = self.env['stock.picking'].sudo().search([('name', '=', rec.good_ct_serial_picking)])
                picking_id_good_ct.action_cancel()

                # Bad CT Cancel
                picking_id_bad_ct = rec.env['stock.picking'].sudo().search([('product_id', '=', product_id),
                                                                            ('name', '=', rec.bad_ct_serial_picking)]).id
                move_line_id_bad_ct = rec.env['stock.move.line'].sudo().search([('picking_id', '=', picking_id_bad_ct)])
                location_id_returnable_damage = self.env['stock.location'].search(
                    [('branch_id', '=', self.item_consumption_id.branch_id.id),
                     ('is_returnable_damage', '=', True)], limit=1).id
                picking_type_bad_ct_cancel = self.env['stock.picking.type'].search(
                    [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                     ('code', '=', 'outgoing')]).id

                stock_picking_create_bad_ct_cancel = self.env['stock.picking'].create({
                    'location_id': location_id_returnable_damage,
                    'location_dest_id': 5,
                    'picking_type_id': picking_type_bad_ct_cancel,
                    'partner_id': rec.item_consumption_id.order_id.customer_id.id,
                    'company_id': self.env.user.company_id.id,
                    'user_id': self.env.user.id,
                    'origin': rec.bad_ct_serial_picking,
                })

                create_stock_move_bad_ct_cancel = self.env['stock.move'].create({
                    'company_id': stock_picking_create_bad_ct_cancel.company_id.id,
                    'location_id': stock_picking_create_bad_ct_cancel.location_id.id,
                    'location_dest_id': 5,
                    'product_id': product_id,
                    'product_uom_qty': rec.qty,
                    'picking_id': stock_picking_create_bad_ct_cancel.id,
                    'name': rec.part.name,
                    'product_uom': rec.part.product_tmpl_id.uom_id.id,
                    'bad_ct_serial_no': rec.bad_ct_serial_no,
                })

                create_stock_move_line_bad_ct_cancel = self.env['stock.move.line'].create({
                    'company_id': stock_picking_create_bad_ct_cancel.company_id.id,
                    'location_id': stock_picking_create_bad_ct_cancel.location_id.id,
                    'location_dest_id': 5,
                    'product_id': product_id,
                    'product_uom_qty': 0,
                    'qty_done': rec.qty,
                    'product_uom_id': create_stock_move_bad_ct_cancel.product_uom.id,
                    'picking_id': stock_picking_create_bad_ct_cancel.id,
                    'lot_id': move_line_id_bad_ct.lot_id.id,
                    'lot_name': rec.bad_ct_serial_no,
                    'move_id': create_stock_move_bad_ct_cancel.id
                })
                stock_picking_create_bad_ct_cancel.action_confirm()
                stock_picking_create_bad_ct_cancel.button_validate()
                rec.bad_ct_serial_picking = stock_picking_create_bad_ct_cancel.name
                rec.qty = 0
                rec.consumption_status = 'unused'
                rec.bad_ct_serial_no = None
                rec.good_ct_serial_no = None
                for x in res.diagnosis_repair_lines_ids:
                    if x.rep_seq == rec.rep_seq:
                        x.is_consumed = False


class StockMoveLine(models.Model):
    _inherit = 'stock.move'

    bad_ct_serial_no = fields.Char(string="Bad CT/Serial No")
