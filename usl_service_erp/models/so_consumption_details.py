from collections import defaultdict

from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError


class consumption_details(models.Model):
    _name = 'so.item.consumption'

    so_id = fields.Many2one('field.service',string="Service Order")
    amc_management_id = fields.Many2one('usl.amc.management', string="AMC Management")

    diagnosis_id = fields.Many2one('diagnosis.repair',string="Diagnosis Repair")
    consumed_picking_id = fields.Many2one('stock.picking')
    location_id = fields.Many2one('stock.location',domain="[('id','in',deafault_location_id)]")
    branch_id = fields.Many2one('res.branch')
    so_status = fields.Many2one('repair.status',related="so_id.repair_status1")
    part_line_id = fields.Many2one('add.part')
    product_id = fields.Many2one('product.product',string="Part")
    new_serial = fields.Char(string="New IMEI/Serial")
    previous_serial = fields.Char(string="Previous IMEI/Serial")
    available_quantity = fields.Float(string="Available Quantity")
    consume_quantity = fields.Float(string="Consume Quantity")
    product_type = fields.Selection([('serial', 'By Unique Serial Number'), ('none', 'No Tracking')], related="product_id.tracking")
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    allocated_lot = fields.Many2many('stock.lot', compute="set_allocated_lot",string="Consumed Lots",domain="[('id','in',default_allocated_lot)]")
    manual_consume_lot = fields.Many2many('stock.lot','manual_consume_lot_rel',string="Manual Consumed Lots",domain="[('id','in',default_allocated_lot)]")

    default_allocated_lot = fields.Many2many('stock.lot', compute="set_lot",string="Default Lots")
    lot_id = fields.Many2many('stock.lot', string="UnConsumed Lots", domain="[('id','in',allocated_lot)]")
    return_qty = fields.Float(string="UnConsumed Quantity")
    consumed_picking_state = fields.Selection([('assigned','Assigned'),('confirmed','Confirm'),('done','Done')],related="consumed_picking_id.state")
    consumed_status = fields.Selection([('pending','Pending'),('in_approval','In Approval'),('consumed', 'Consumed'), ('unconsumed', 'UnConsumed'),('reconsumed', 'Reconsumed')],default='pending',
                                      string="Consumed Status")
    partner_id = fields.Many2one('res.partner',related="so_id.customer_id")
    stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type", required=1)
    extra_consumption = fields.Boolean()
    deafault_location_id = fields.Many2many('stock.location',compute="_set_default_location")
    last_purchase_price = fields.Float(string="Last Purchase Price ", compute='_compute_last_purchase_price')
    unit_price = fields.Float(string="Unit Price ")
    is_parts_claimed = fields.Boolean(string="Is Parts Claimed", default=False,store=True)
    is_labour_claimed = fields.Boolean(string="Is Labour Claimed", default=False)

    # @api.onchange('product_id')
    # def onchange_product_id(self):
    #     for rec in self:
    #         if rec.product_id:
    #             rec.unit_price = rec.product_id.standard_price
    #             last_purchase_line = self.env['purchase.order.line'].search([
    #                 ('product_id', '=', rec.product_id.id),
    #                 ('order_id.state', 'in', ['purchase', 'done']),
    #             ], limit=1, order='date_planned desc')
    #
    #             if last_purchase_line:
    #                 rec.last_purchase_price = last_purchase_line.price_unit
    #             else:
    #                 rec.last_purchase_price = 0.0

    def create(self, vals):
        res = super(consumption_details, self).create(vals)

        # if 'diagnosis_id' in vals:
        #     diagnosis = self.env['so.item.consumption'].browse(vals.get('diagnosis_id'))
        #     if diagnosis and diagnosis.so_id and diagnosis.so_id.amc_id:
        #         res.amc_management_id = diagnosis.so_id.amc_id.id
        return res

    @api.depends('product_id')
    def _compute_last_purchase_price(self):
        for rec in self:
            if rec.product_id:
                # Search for the most recent purchase order line for the selected product
                last_purchase_line = self.env['purchase.order.line'].search([
                    ('product_id', '=', rec.product_id.id),
                    ('order_id.state', 'in', ['purchase', 'done']),
                ], limit=1, order='date_planned desc')

                # Set last purchase price from the last found purchase line or default to 0.0
                rec.last_purchase_price = last_purchase_line.price_unit if last_purchase_line else 0.0
            else:
                rec.last_purchase_price = 0.0

    unconsumed_to_consume_lot = fields.Many2many('stock.lot','unconsume_to_consume_lot_rel', string="Consumed Lots",
                                     domain="[('id','in',lot_id)]")
    # default_unconsume_to_consume_lot = fields.Many2many('stock.lot','default_unconsume_to_consume_lot_rel', compute="set_unconsume_to_consume_lot", string="Default Lots")
    unconsume_to_consume_return_qty = fields.Float(string="Consumed Quantity")
    @api.onchange('allocated_lot')
    def set_manual_consume_lot(self):
        for rec in self:
            rec.manual_consume_lot=rec.allocated_lot.ids

    @api.depends('stock_type')
    def _set_default_location(self):
        for rec in self:
            get_user_allowed_warehouse = []
            get_so_branch = rec.diagnosis_id.branch_location_id
            if rec.stock_type == 'warranty':
                # get_warranty_warehouses = self.env['stock.warehouse'].sudo().search(
                #     [('is_warranty_warehouse', '=', True),('is_engineering_warehouse','=',get_so_branch)])
                get_warranty_warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.is_engineering_warehouse==True and x.branch_id.id ==get_so_branch.id)

                get_user_allowed_warehouse = []

                for warranty_warehouse in get_warranty_warehouses:
                    if warranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
                        get_user_allowed_warehouse.append(warranty_warehouse.id)

            if rec.stock_type == 'none':
                get_non_warranty_warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_returnable_warehouse==False and x.is_non_saleable_warehouse==False and x.branch_id.id == get_so_branch.id and x.is_engineering_warehouse==True)
                     # self.env['stock.warehouse'].sudo().search([('operating_unit_id', '=', get_so_department.id), ('is_warranty_warehouse', '=', False),
                     # ('is_non_saleable_warehouse', '=', False), ('is_returnable_warehouse', '=', False),('is_engineering_warehouse','=',get_so_branch)])
                get_user_allowed_warehouse = []
                for nonwarranty_warehouse in get_non_warranty_warehouses:
                    if nonwarranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
                        get_user_allowed_warehouse.append(nonwarranty_warehouse.id)

            get_location = []
            if get_user_allowed_warehouse:
                get_location = self.env['stock.warehouse'].sudo().search(
                    [('id', 'in', get_user_allowed_warehouse)]).lot_stock_id.ids
            if get_location:
                rec.deafault_location_id=get_location
            else:
                rec.deafault_location_id=None

    @api.onchange('stock_type')
    def return_location_domain(self):
        for rec in self:
            get_user_allowed_warehouse = []
            get_so_department = rec.diagnosis_id.department_id
            get_so_branch = rec.diagnosis_id.branch_location_id
            if rec.stock_type == 'warranty':
                get_warranty_warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.is_engineering_warehouse==True and x.branch_id.id == get_so_branch.id)
                # self.env['stock.warehouse'].sudo().search(
                #     [('operating_unit_id', '=', get_so_department.id), ('is_warranty_warehouse', '=', True),('is_engineering_warehouse','=',get_so_branch)])
                get_user_allowed_warehouse = []

                for warranty_warehouse in get_warranty_warehouses:
                    if warranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
                        get_user_allowed_warehouse.append(warranty_warehouse.id)

            if rec.stock_type == 'none':
                get_non_warranty_warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_returnable_warehouse==False and x.is_non_saleable_warehouse==False and x.branch_id.id == get_so_branch.id and x.is_engineering_warehouse==True)
                # get_non_warranty_warehouses = self.env['stock.warehouse'].sudo().search(
                #     [('operating_unit_id', '=', get_so_department.id), ('is_warranty_warehouse', '=', False),
                #      ('is_non_saleable_warehouse', '=', False), ('is_returnable_warehouse', '=', False),('is_engineering_warehouse','=',get_so_branch)])
                get_user_allowed_warehouse = []
                for nonwarranty_warehouse in get_non_warranty_warehouses:
                    if nonwarranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
                        get_user_allowed_warehouse.append(nonwarranty_warehouse.id)


            get_location=[]
            if get_user_allowed_warehouse:
                get_location=self.env['stock.warehouse'].sudo().search([('id','in',get_user_allowed_warehouse)]).lot_stock_id.ids
            if get_location:
                return {'doamin':{'location_id':[('id','in',get_location)]}}
            else:
                return {'doamin': {'location_id': [('id', '=', 0)]}}

    @api.depends('product_id','location_id')
    def set_lot(self):
        for rec in self:
            if rec.product_id.tracking=='serial':
                already_added_in_line=rec.diagnosis_id.consume_item_ids.manual_consume_lot.ids
                get_stock_lot=self.env['stock.quant'].sudo().search([('location_id','=',rec.location_id.id),('product_id','=',rec.product_id.id),
                                                                     ('reserved_quantity','=',0),('id','not in',already_added_in_line)]).lot_id
                rec.default_allocated_lot=get_stock_lot.ids
            else:
                rec.default_allocated_lot=None

    @api.depends('product_id', 'location_id')
    def set_unconsume_to_consume_lot(self):
        for rec in self:
            if rec.product_id.tracking == 'serial':
                already_added_in_line = rec.diagnosis_id.unconsume_item_ids.lot_id.ids
                get_stock_lot = self.env['stock.quant'].sudo().search(
                    [('location_id', '=', rec.location_id.id), ('product_id', '=', rec.product_id.id),
                     ('reserved_quantity', '=', 0), ('id', 'not in', already_added_in_line)]).lot_id
                rec.default_unconsume_to_consume_lot = get_stock_lot.ids
            else:
                rec.default_unconsume_to_consume_lot = None

    def action_consume_stock(self):
        for rec in self:
            rec.action_create_consumption()
            # for result in self.received_stock_request_item_ids:
            qty = rec.consume_quantity
            record = self.env['add.part'].search([('id','=',rec.part_line_id.id)])
            record.write({
                'consume_qty': record.consume_qty + qty,
                'stock_availability': record.stock_availability - qty,
            })



    def action_create_consumption(self):
        for rec in self:
            move_lines=[]
            location_groups = defaultdict(list)
            requisition_model = self.env['stock.picking']
            consumption_data = self.env['so.item.consumption']
            transferred_serial_lot = ""
            if rec.product_id.tracking=='serial':
                for lot in rec.manual_consume_lot - rec.lot_id:
                    if transferred_serial_lot != '':
                        transferred_serial_lot += '\n' + lot.name
                    else:
                        transferred_serial_lot = lot.name

            move_lines.append((0, 0, {
                'product_id': rec.product_id.id,
                'description_picking': rec.product_id.product_tmpl_id.name,
                'name': rec.product_id.product_tmpl_id.name,
                'product_uom': rec.product_id.product_tmpl_id.uom_id.id,
                # 'product_uom_qty': rec.consume_quantity,
                'quantity': rec.consume_quantity,
                'location_id': rec.location_id.id,
                'location_dest_id': 5,
                'partner_id': self.env.user.partner_id.id,
                'ref': "",
                'operating_unit_id': rec.diagnosis_id.department_id.id,
                'transferred_serial_field_for_delivery': transferred_serial_lot,
            }))
            consumption = requisition_model.create({
                'partner_id': self.env.user.partner_id.id,
                'branch_id': self.env.user.branch_id.id,
                'location_id': rec.location_id.id,
                'location_dest_id': 5,
                'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id', '=', self.env[
                    'stock.warehouse'].sudo().search([('lot_stock_id', '=', rec.location_id.id)], limit=1).id),
                                                                                 ('code', '=', 'outgoing')],
                                                                                limit=1).id,
                'move_ids_without_package': move_lines,
                'is_so_consumption_delivery': True,
                'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
                                                                             limit=1).id if rec.stock_type == 'warranty' else
                self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
                'operating_unit_id': rec.diagnosis_id.department_id.id,
                'origin': rec.diagnosis_id.name,
                'is_nonwarranty_so_to_warranty_part': True if (
                            rec.diagnosis_id.warranty.id in self.env['warranty.status'].sudo().search(
                        [('name', '=ilike', 'Non-Warranty%')]).ids and rec.stock_type == 'warranty') else False,

            })

            rec.consumed_picking_id=consumption.id
            consumption.action_assign()
            consumption.action_confirm()

            # consumption.action_set_quantities_to_reservation()

            # if consumption.is_nonwarranty_so_to_warranty_part:
            #     consumption.state = 'submitted_for_approval'
            # else:
            #     consumption.state = 'assigned'

            for stock_move in consumption.move_ids_without_package:
                if stock_move.product_id.tracking == 'serial':
                    stock_move.clear_all_line()
                    stock_move.onchange_transferred_serial_field_for_delivery()
            for line in consumption.move_ids_without_package.move_line_ids:
                line.picking_id = consumption.id
            if consumption.is_nonwarranty_so_to_warranty_part:
                # rec.consumed_status='in_approval'
                # consumption.state = 'submitted_for_approval'
                rec.consumed_status = 'consumed'
                consumption.state = 'assigned'
            else:
                rec.consumed_status = 'consumed'
                consumption.state = 'assigned'

            return True

        #     move_lines = []
        #     for item in items:
        #         stock_move_lines = []
        #         consumption_data = self.env['so.item.consumption']
        #         transferred_serial_lot = ""
        #         if item.product_id.tracking == 'serial':
        #             for lot in item.allocated_lot - item.lot_id:
        #                 if transferred_serial_lot != '':
        #                     transferred_serial_lot += '\n' + lot.name
        #                 else:
        #                     transferred_serial_lot = lot.name
        #
        #
        #
        #         if item.product_id.tracking == 'none':
        #             consumption_data += self.env['so.item.consumption'].sudo().create({
        #                 'so_id': rec.order_id.id,
        #                 'diagnosis_id': rec.id,
        #                 'location_id': item.location_dest_id.id,
        #                 'branch_id': self.env.user.branch_id.id,
        #                 'part_line_id': item.part_line_id.id,
        #                 'product_id': item.product_id.id,
        #                 'consume_quantity': item.demand_qty - item.return_qty,
        #                 'consumed_status': 'consumed',
        #
        #             })
        #
        #         if item.product_id.tracking == 'serial':
        #             allocated_lots = self.env['stock.lot']
        #             for lot in item.allocated_lot - item.lot_id:
        #                 allocated_lots += lot
        #             consumption_data += self.env['so.item.consumption'].sudo().create({
        #                 'so_id': rec.order_id.id,
        #                 'diagnosis_id': rec.id,
        #                 'location_id': item.location_dest_id.id,
        #                 'branch_id': self.env.user.branch_id.id,
        #                 'part_line_id': item.part_line_id.id,
        #                 'product_id': item.product_id.id,
        #                 'consume_quantity': item.demand_qty - item.return_qty,
        #                 'consumed_status': 'consumed',
        #                 'allocated_lot': allocated_lots.ids
        #             })
        #
        #
        #
        #
        #     for line in consumption_data:
        #         line.consumed_picking_id = consumption.id
        #
        #     consumption.action_assign()
        #     consumption.action_confirm()
        #     consumption.state='assigned'
        #     consumption.action_set_quantities_to_reservation()
        #
        #     for stock_move in consumption.move_ids_without_package:
        #         if stock_move.product_id.tracking == 'serial':
        #             stock_move.clear_all_line()
        #             stock_move.onchange_transferred_serial_field_for_delivery()
        #     for line in consumption.move_ids_without_package.move_line_ids:
        #         line.picking_id = consumption.id
        # return True

    def _sync_consumption_move_after_unconsume(self, stock_moves):
        """Release unconsumed stock back to available and remove move from picking when empty."""
        for move in stock_moves.filtered(lambda m: m.state not in ('done', 'cancel')):
            remaining_qty = sum(move.move_line_ids.mapped('quantity'))
            move._do_unreserve()
            if remaining_qty:
                move.product_uom_qty = remaining_qty
                move.move_line_ids.filtered(lambda line: not line.quantity).unlink()
                move._action_assign()
            else:
                move.move_line_ids.unlink()
                move.write({'state': 'draft', 'product_uom_qty': 0})
                move.unlink()

    def uncosume_product(self):
        for rec in self:
            if not rec.consumed_picking_id:
                raise ValidationError(_("No consumption picking found for this line."))
            if rec.return_qty <= 0:
                raise ValidationError(_("Unconsumed quantity must be greater than zero."))

            return_qty = rec.return_qty
            unconsumed_lots = rec.lot_id

            if rec.product_id.tracking=='serial':
                if not unconsumed_lots:
                    raise ValidationError(_("Please select unconsumed serial/lot numbers."))

                allocated_lots = rec.allocated_lot
                consumed_picking = rec.consumed_picking_id
                stock_moves = consumed_picking.move_ids_without_package.filtered(
                    lambda x: x.product_id.id == rec.product_id.id
                )
                for lot in unconsumed_lots:
                    lot_lines = consumed_picking.move_line_ids.filtered(
                        lambda x: x.lot_id.id == lot.id and x.product_id.id == rec.product_id.id
                    )
                    lot_lines.unlink()

                self._sync_consumption_move_after_unconsume(stock_moves)

                if len(allocated_lots)==len(unconsumed_lots):
                    rec.consumed_status = 'unconsumed'
                elif len(allocated_lots)>len(unconsumed_lots):
                    self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.so_id.id,
                            'diagnosis_id': rec.diagnosis_id.id,
                            'location_id': rec.location_id.id,
                            'branch_id': rec.branch_id.id,
                            'part_line_id': rec.part_line_id.id,
                            'product_id': rec.product_id.id,
                            'return_qty': return_qty,
                            'consumed_status': 'unconsumed',
                            'stock_type': rec.stock_type,
                            'lot_id': unconsumed_lots.ids,
                            'consumed_picking_id':rec.consumed_picking_id.id

                        })
                    rec.consume_quantity-=return_qty
                    rec.return_qty=0
                else:
                    raise ValidationError(_("Return quantity must be equal or less then consumed quantity"))

            elif rec.product_id.tracking=='none':
                get_move=rec.consumed_picking_id.move_ids_without_package.filtered(lambda x:x.product_id.id==rec.product_id.id)
                get_move_line = rec.consumed_picking_id.move_line_ids.filtered(
                    lambda x: x.product_id.id == rec.product_id.id)
                for line in get_move_line:
                    if line.quantity - return_qty < 0:
                        raise ValidationError(_("Return quantity must be equal or less then consumed quantity"))
                    line.quantity -= return_qty

                get_move.product_uom_qty = sum(get_move.move_line_ids.mapped('quantity'))
                self._sync_consumption_move_after_unconsume(get_move)

                if rec.consume_quantity==return_qty:
                    rec.consumed_status = 'unconsumed'
                elif rec.consume_quantity>return_qty:
                    self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.so_id.id,
                            'diagnosis_id': rec.diagnosis_id.id,
                            'location_id': rec.location_id.id,
                            'branch_id': rec.branch_id.id,
                            'part_line_id': rec.part_line_id.id,
                            'product_id': rec.product_id.id,
                            'return_qty': return_qty,
                            'consumed_status': 'unconsumed',
                            'stock_type': rec.stock_type,
                            'consumed_picking_id': rec.consumed_picking_id.id

                        })
                    # rec.consume_quantity -= return_qty
                    rec.return_qty = 0
                else:
                    raise ValidationError(_("Return quantity must be equal or less then consumed quantity"))

            # part_rec = self.env['add.part'].search([('id', '=', rec.part_line_id.id)])
            # if part_rec:
            #     part_rec.write({
            #         'consume_qty': part_rec.consume_qty - return_qty,
            #     })

        return True


    # def uncosume_product(self):
    #     for rec in self:
    #         # rec.consumed_picking_id.action_cancel()
    #         rec.consumed_status='unconsumed'
    #         picking = rec.consumed_picking_id
    #         state = picking.state
    #
    #         if state not in ['done', 'cancel']:
    #             picking.action_cancel()
    #             part_rec = self.env['add.part'].search([('id', '=', rec.part_line_id.id)])
    #             part_rec.write({ 'consume_qty': part_rec.consume_qty - rec.return_qty,'stock_availability': part_rec.stock_availability + rec.return_qty })
    #         # rec.consumed_picking_id._do_unreserve()
    #         # rec.consumed_picking_id.state = 'cancel'
    #
    #         # allocated_lots=rec.allocated_lot
    #         # if rec.product_id.tracking=='serial':
    #         #     get_move_line=rec.consumed_picking_id.move_ids_without_package.filtered(lambda x:x.product_id.id==rec.product_id.id)
    #         #     for lot in rec.lot_id:
    #         #         get_picking_lot_line=rec.consumed_picking_id.move_ids_without_package.move_line_ids.filtered(lambda x:x.lot_id.id==lot.id)
    #         #         get_picking_lot_line.checkbox=True
    #         #         # self.env['stock.move'].sudo().search([('id','in',get_picking_lot_line.move_id.ids)]).delete_selected_values()
    #         #         # *******************************************************************
    #         #         move_lines = self.env['stock.move.line']
    #         #         del_ids = []
    #         #         del_virtuals = []
    #         #         for index, pick in enumerate(get_picking_lot_line):
    #         #
    #         #             if pick.ids:
    #         #                 if pick.checkbox == True:
    #         #                     del_ids.append(pick.id)
    #         #
    #         #             else:
    #         #                 # self.move_line_ids._cr.commit()
    #         #                 if rec.checkbox == True:
    #         #                     del_virtuals.append(pick.id)
    #         #
    #         #         if del_ids:
    #         #             for delete in del_ids:
    #         #                 for line in get_picking_lot_line:
    #         #                     if delete == line.id:
    #         #                         query="""select move_id from stock_move_line where id ={}""".format(delete)
    #         #                         self._cr.execute(query=query)
    #         #                         move_id=self._cr.fetchone()
    #         #                         get_stock_move=self.env['stock.move'].sudo().search([('id','=',move_id)])
    #         #                         move_lines += get_picking_lot_line.search([('id', '=', line.ids[0])])
    #         #                         get_picking_lot_line -= line
    #         #                         line.unlink()
    #         #                         get_quantity_to_demand = sum(get_stock_move.move_line_ids.mapped(
    #         #                                 'quantity'))
    #         #                         get_stock_move.quantity = get_quantity_to_demand
    #         #                         # get_stock_move.product_uom_qty = get_quantity_to_demand
    #         #         # *******************************************************************
    #         #     if len(allocated_lots)==len(rec.lot_id):
    #         #         rec.consumed_status = 'unconsumed'
    #         #     elif len(allocated_lots)>len(rec.lot_id):
    #         #         create_new_unconsumed_line=self.env['so.item.consumption'].sudo().create({
    #         #                 'so_id': rec.so_id.id,
    #         #                 'diagnosis_id': rec.diagnosis_id.id,
    #         #                 'location_id': rec.location_id.id,
    #         #                 'branch_id': rec.branch_id.id,
    #         #                 'part_line_id': rec.part_line_id.id,
    #         #                 'product_id': rec.product_id.id,
    #         #                 # 'consume_quantity': rec.consume_quantity,
    #         #                 'return_qty': rec.return_qty,
    #         #                 'consumed_status': 'unconsumed',
    #         #                 'stock_type': rec.stock_type,
    #         #                 'lot_id':rec.lot_id.ids,
    #         #                 # 'allocated_lot':rec.allocated_lot.ids,
    #         #                 'consumed_picking_id':rec.consumed_picking_id.id
    #         #
    #         #             })
    #         #         rec.allocated_lot-=rec.lot_id
    #         #         rec.lot_id=None
    #         #         rec.consume_quantity-=rec.return_qty
    #         #         rec.return_qty=0
    #         #     else:
    #         #         raise ValidationError(_("Return quantity must be equal or less then consumed quantity"))
    #         #
    #         #     # For Create a New Transfer
    #         #     loc_rec = self.env['stock.location'].search([('id', '=', rec.location_id.id)])
    #         #     # branch_id = loc_rec.branch_id.id
    #         #     # location_dest = self.env['stock.location'].search(
    #         #     #     [('branch_id', '=', branch_id), ('operating_unit_id', '=', None)], limit=1)
    #         #     #
    #         #     # picking_type = self.env['stock.picking.type'].search(
    #         #     #     [('default_location_dest_id', '=', location_dest.id), ('code', '=', 'internal')], limit=1)
    #         #
    #         #     branch_id = rec.diagnosis_id.branch_location_id.id
    #         #
    #         #     def_warehouse_id = rec.diagnosis_id.warehouse_id
    #         #     picking_type = self.env['stock.picking.type'].search(
    #         #         [('warehouse_id', '=', def_warehouse_id.id), ('code', '=', 'internal')])
    #         #     location_dest_id = def_warehouse_id.lot_stock_id
    #         #     location_dest = location_dest_id
    #         #
    #         #     operating_unit_id = self.env['operating.unit'].search([], limit=1)
    #         #     stock_type = rec.stock_type
    #         #     if rec.stock_type == "none":
    #         #         stock_type = 'Non-Warranty'
    #         #     stock_type = self.env['stock.type.config'].search(
    #         #         [('name', '=ilike', stock_type), ('is_active', '=', True)], limit=1)
    #         #
    #         #     if location_dest:
    #         #         warehouse_id = def_warehouse_id
    #         #         # warehouse_id = self.env['stock.warehouse'].search([('lot_stock_id', '=', location_dest.id)],limit=1)
    #         #         users_with_location = self.env['res.users'].search([('allowed_warehouse_ids', '=', warehouse_id.id)]) # ('id', 'in', users)
    #         #         user_partner_id = self.env['res.users'].search(
    #         #             [('id', 'in', users_with_location.ids), ('branch_id', '=', branch_id)]).mapped('partner_id').ids
    #         #         partner_id = user_partner_id[0]
    #         #
    #         #         vals = {
    #         #             'partner_id': partner_id,
    #         #             'service_order_id': [(4, rec.so_id.id)],
    #         #             'location_id': rec.location_id.id,
    #         #             'location_dest_id': location_dest.id,
    #         #             'stock_type_id': stock_type.id,
    #         #             'picking_type_id': picking_type.id,
    #         #             'branch_id': branch_id,
    #         #             'operating_unit_id': rec.diagnosis_id.department_id.id,
    #         #             'operating_unit_dest_id': rec.diagnosis_id.department_id.id,
    #         #         }
    #         #         stock_picking_record = self.env['stock.picking'].create(vals)
    #         #         unit_id = self.env['uom.uom'].search([('name', '=', 'Units')]).id
    #         #
    #         #         val_lines = {
    #         #             'picking_id': stock_picking_record.id,
    #         #             'product_id': rec.product_id.id,
    #         #             'product_uom_qty': rec.return_qty,
    #         #             # 'quantity': rec.return_qty,
    #         #             'product_uom': unit_id,
    #         #             'branch_id': rec.branch_id.id,
    #         #         }
    #         #         move_rec = self.env['stock.move'].sudo().create(val_lines)
    #         #         stock_picking_record.action_confirm()
    #         #         move_line_rec = self.env['stock.move.line'].search([('move_id', '=', move_rec.id),('picking_id','=',stock_picking_record.id)])
    #         #
    #         #         lot_ids = self.lot_id
    #         #         if lot_ids:
    #         #             for move_line, lot in zip(move_line_rec, lot_ids):
    #         #                 move_line.write({'lot_id': lot.id})
    #         #
    #         #         # if lot_ids:
    #         #         #     for lot_id in lot_ids:
    #         #         #         val_move_lines = {
    #         #         #             'location_id':move_rec.location_id.id,
    #         #         #             'location_dest_id':move_rec.location_dest_id.id,
    #         #         #             'picking_id': stock_picking_record.id,
    #         #         #             'product_id': rec.product_id.id,
    #         #         #             'lot_id': lot_id.id,
    #         #         #             'product_uom_id': unit_id,
    #         #         #         }
    #         #         #         line_rec = self.env['stock.move.line'].create(val_move_lines)
    #         #
    #         #         move_line_rec = self.env['stock.move.line'].search([('move_id', '=', move_rec.id),('picking_id','=',stock_picking_record.id)])
    #         #         part_rec = self.env['add.part'].search([('id', '=', rec.part_line_id.id)])
    #         #         qty = part_rec.consume_qty - rec.return_qty
    #         #         # if part_rec.consume_qty== 0 :
    #         #         #     qty=0
    #         #         part_rec.write({
    #         #             'consume_qty': qty,
    #         #         })
    #         #         stock_picking_record.state = "approval"
    #         #         stock_picking_record.button_validate()
    #         #
    #         #         # stock_picking_record.button_submit_approval()
    #         #
    #         #
    #         # if rec.product_id.tracking=='none':
    #         #     get_move=rec.consumed_picking_id.move_ids_without_package.filtered(lambda x:x.product_id.id==rec.product_id.id)
    #         #     get_move_line = rec.consumed_picking_id.move_ids_without_package.move_line_ids.filtered(
    #         #         lambda x: x.product_id.id == rec.product_id.id)
    #         #     for line in get_move_line:
    #         #         if line.quantity - rec.return_qty >= 0:
    #         #             line.quantity -= rec.return_qty
    #         #         get_quantity_to_demand = sum(get_move.move_line_ids.mapped(
    #         #             'quantity'))
    #         #         # get_move.quantity = get_quantity_to_demand
    #         #         get_move.product_uom_qty = get_quantity_to_demand
    #         #
    #         #         # *******************************************************************
    #         #     if rec.consume_quantity==rec.return_qty:
    #         #         rec.consumed_status = 'unconsumed'
    #         #     elif rec.consume_quantity>rec.return_qty:
    #         #         create_new_unconsumed_line=self.env['so.item.consumption'].sudo().create({
    #         #                 'so_id': rec.so_id.id,
    #         #                 'diagnosis_id': rec.diagnosis_id.id,
    #         #                 'location_id': rec.location_id.id,
    #         #                 'branch_id': rec.branch_id.id,
    #         #                 'part_line_id': rec.part_line_id.id,
    #         #                 'product_id': rec.product_id.id,
    #         #                 # 'consume_quantity': rec.consume_quantity,
    #         #                 'return_qty': rec.return_qty,
    #         #                 'consumed_status': 'unconsumed',
    #         #                 'stock_type': rec.stock_type,
    #         #                 'consumed_picking_id': rec.consumed_picking_id.id
    #         #
    #         #             })
    #         #         rec.consume_quantity -= rec.return_qty
    #         #         rec.return_qty = 0
    #         #     else:
    #         #         raise ValidationError(_("Return quantity must be equal or less then consumed quantity"))
    #         #
    #         #     # For Create a New Transfer
    #         #     loc_rec = self.env['stock.location'].search([('id', '=', rec.location_id.id)])
    #         #     branch_id = rec.diagnosis_id.branch_location_id.id
    #         #
    #         #     def_warehouse_id = rec.diagnosis_id.warehouse_id
    #         #     picking_type = self.env['stock.picking.type'].search([('warehouse_id','=',def_warehouse_id.id),('code','=','internal')])
    #         #     location_dest_id = def_warehouse_id.lot_stock_id
    #         #     location_dest = location_dest_id
    #         #     # location_dest = self.env['stock.location'].search(
    #         #     #     [('branch_id', '=', branch_id), ('operating_unit_id', '=', None)], limit=1)
    #         #     # picking_type = self.env['stock.picking.type'].search(
    #         #     #     [('default_location_dest_id', '=', location_dest.id), ('code', '=', 'internal')], limit=1)
    #         #
    #         #     operating_unit_id = self.env['operating.unit'].search([],limit= 1)
    #         #     stock_type = rec.stock_type
    #         #     if rec.stock_type == "none":
    #         #         stock_type = 'Non-Warranty'
    #         #     stock_type = self.env['stock.type.config'].search([('name','=ilike',stock_type),('is_active','=', True)], limit=1)
    #         #
    #         #     # users = self.env.ref('usl_service_erp.group_service_engineer').users.ids
    #         #     if location_dest:
    #         #         warehouse_id = def_warehouse_id
    #         #         users_with_location = self.env['res.users'].search([('allowed_warehouse_ids', '=', warehouse_id.id)]) # ('id', 'in', users)
    #         #         user_partner_id = self.env['res.users'].search(
    #         #             [('id', 'in', users_with_location.ids), ('branch_id', '=', branch_id)]).mapped('partner_id').ids
    #         #         partner_id = user_partner_id[0]
    #         #
    #         #
    #         #         vals = {
    #         #             'partner_id': partner_id,
    #         #             'service_order_id': [(4, rec.so_id.id)],
    #         #             'location_id': rec.location_id.id,
    #         #             'stock_type_id': stock_type.id,
    #         #             'picking_type_id': picking_type.id,
    #         #             'branch_id': branch_id,
    #         #             'operating_unit_id': rec.diagnosis_id.department_id.id,
    #         #             'operating_unit_dest_id': rec.diagnosis_id.department_id.id,
    #         #             'location_dest_id': location_dest.id,
    #         #             'is_so_item_unconsumed': True
    #         #         }
    #         #         stoc_picking_record = self.env['stock.picking'].create(vals)
    #         #         unit_id = self.env['uom.uom'].search([('name', '=', 'Units')]).id
    #         #
    #         #         val_lines = {
    #         #             'picking_id': stoc_picking_record.id,
    #         #             'product_id': rec.product_id.id,
    #         #             'product_uom_qty': rec.return_qty,
    #         #             'product_uom': unit_id,
    #         #             'branch_id': rec.branch_id.id,
    #         #         }
    #         #         stock_move_rec = self.env['stock.move'].sudo().create(val_lines)
    #         #
    #         #
    #         #         # stoc_picking_record.action_confirm()
    #         #         # stoc_picking_record.button_submit_approval()
    #         #         stoc_picking_record.button_validate()
    #         #         part_rec = self.env['add.part'].search([('id', '=', rec.part_line_id.id)])
    #         #         part_rec.write({
    #         #             'consume_qty': part_rec.consume_qty - rec.return_qty,
    #         #         })
    #         #         # stoc_picking_record._do_unreserve()
    #         #         stoc_picking_record.state = 'cancel'
    #
    #
    #         # rec.consumed_status='unconsumed'
    #
    #
    #
    #     # return True

    def cosume_unconsume_product(self):
        for rec in self:
            location_groups = defaultdict(list)
            requisition_model = self.env['stock.picking']
            for item in rec:
                if item.unconsume_to_consume_return_qty > 0:
                    location_key = (item.location_id.id, 5)
                    location_groups[location_key].append(item)
            for (location_id, location_dest_id), items in location_groups.items():
                move_lines = []
                for item in items:
                    stock_move_lines = []
                    consumption_data = self.env['so.item.consumption']
                    transferred_serial_lot = ""
                    if item.product_id.tracking == 'serial':
                        for lot in item.unconsumed_to_consume_lot:
                            if transferred_serial_lot != '':
                                transferred_serial_lot += '\n' + lot.name
                            else:
                                transferred_serial_lot = lot.name



                    if item.product_id.tracking == 'none':
                        consumption_data += self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.so_id.id,
                            'diagnosis_id': rec.id,
                            # 'location_id': item.location_dest_id.id,
                            'location_id': item.location_id.id,
                            'branch_id': self.env.user.branch_id.id,
                            'part_line_id': item.part_line_id.id,
                            'product_id': item.product_id.id,
                            'consume_quantity': item.unconsume_to_consume_return_qty,
                            'consumed_status': 'consumed',
                            'stock_type': item.part_line_id.stock_type

                        })

                    if item.product_id.tracking == 'serial':
                        allocated_lots = self.env['stock.lot']
                        for lot in item.unconsumed_to_consume_lot:
                            # stock_move_lines.append((0, 0, {
                            #     'product_id': item.product_id.id,
                            #     'product_uom_id': item.product_id.product_tmpl_id.uom_id.id,
                            #     'qty_done': 1,
                            #     'location_id': item.location_dest_id,
                            #     'location_dest_id': 5,
                            #     'lot_id': lot.id,
                            #     'lot_name': lot.name
                            # }))
                            allocated_lots += lot
                        consumption_data += self.env['so.item.consumption'].sudo().create({
                            'so_id': item.so_id.id,
                            'diagnosis_id': item.diagnosis_id.id,
                            'location_id': item.location_id.id,
                            'branch_id': item.branch_id.id,
                            'part_line_id': item.part_line_id.id,
                            'product_id': item.product_id.id,
                            'consume_quantity': item.unconsume_to_consume_return_qty,
                            'consumed_status': 'consumed',
                            'allocated_lot': item.unconsumed_to_consume_lot.ids,
                            'stock_type': item.stock_type
                        })

                    move_lines.append((0, 0, {
                        'product_id': item.product_id.id,
                        'description_picking': item.product_id.product_tmpl_id.name,
                        'name': item.product_id.product_tmpl_id.name,
                        'product_uom': item.product_id.product_tmpl_id.uom_id.id,
                        # 'product_uom_qty': item.unconsume_to_consume_return_qty,
                        'quantity': item.unconsume_to_consume_return_qty,
                        'location_id': location_id,
                        'location_dest_id':location_dest_id,
                        'partner_id': self.env.user.partner_id.id,
                        'ref': item.product_id.name,
                        'operating_unit_id': rec.diagnosis_id.department_id.id,
                        'transferred_serial_field_for_delivery': transferred_serial_lot,
                    }))
                consumption = requisition_model.create({
                    'partner_id': self.env.user.partner_id.id,
                    'branch_id': self.env.user.branch_id.id,
                    'location_id': location_id,
                    'location_dest_id': location_dest_id,
                    'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id','=',self.env['stock.warehouse'].sudo().search([('lot_stock_id','=',location_id)],limit=1).id),('code','=','outgoing')],limit=1).id,
                    'move_ids_without_package': move_lines,
                    'is_so_consumption_delivery': True,
                    'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
                                                                                 limit=1).id if item.part_line_id.stock_type == 'warranty' else
                    self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
                    'operating_unit_id': rec.diagnosis_id.department_id.id,
                    'origin': rec.diagnosis_id.name,
                    'is_nonwarranty_so_to_warranty_part': True if (
                            rec.diagnosis_id.warranty.id in self.env['warranty.status'].sudo().search(
                        [('name', '=ilike', 'Non-Warranty%')]).ids and rec.stock_type == 'warranty') else False,

                })

                for line in consumption_data:
                    line.consumed_picking_id = consumption.id

                consumption.action_assign()
                consumption.action_confirm()
                # consumption.state='assigned'
                # consumption.action_set_quantities_to_reservation()

                for stock_move in consumption.move_ids_without_package:
                    if stock_move.product_id.tracking == 'serial':
                        stock_move.clear_all_line()
                        stock_move.onchange_transferred_serial_field_for_delivery()
                for line in consumption.move_ids_without_package.move_line_ids:
                    line.picking_id = consumption.id

                if consumption.is_nonwarranty_so_to_warranty_part:
                    consumption_data.consumed_status = 'in_approval'
                    consumption.state = 'submitted_for_approval'
                else:
                    consumption_data.consumed_status = 'consumed'
                    consumption.state = 'assigned'

                if rec.return_qty == rec.unconsume_to_consume_return_qty:
                    rec.unlink()
                else:
                    rec.return_qty -= rec.unconsume_to_consume_return_qty
                    if rec.product_id.tracking == 'serial':
                        rec.lot_id = [(3, lot_id) for lot_id in rec.unconsumed_to_consume_lot.ids]
                        rec.unconsumed_to_consume_lot=None
                        rec.unconsume_to_consume_return_qty=0
        return True

    # def cosume_unconsume_product(self):
    #     for rec in self:
    #         if rec.product_id.tracking == 'serial':
    #             get_move_line = rec.consumed_picking_id.move_ids_without_package.filtered(
    #                 lambda x: x.product_id.id == rec.product_id.id)
    #             for lot in rec.lot_id:
    #                 get_picking_lot_line = rec.consumed_picking_id.move_ids_without_package.move_line_ids.filtered(
    #                     lambda x: x.lot_id.id == lot.id)
    #                 get_picking_lot_line.checkbox = True
    #                 # self.env['stock.move'].sudo().search([('id','in',get_picking_lot_line.move_id.ids)]).delete_selected_values()
    #                 # *******************************************************************
    #                 move_lines = self.env['stock.move.line']
    #                 del_ids = []
    #                 del_virtuals = []
    #                 for index, pick in enumerate(get_picking_lot_line):
    #
    #                     if pick.ids:
    #                         if pick.checkbox == True:
    #                             del_ids.append(pick.id)
    #
    #                     else:
    #                         # self.move_line_ids._cr.commit()
    #                         if rec.checkbox == True:
    #                             del_virtuals.append(pick.id)
    #
    #                 if del_ids:
    #                     for delete in del_ids:
    #                         for line in get_picking_lot_line:
    #                             if delete == line.id:
    #                                 query = """select move_id from stock_move_line where id ={}""".format(delete)
    #                                 self._cr.execute(query=query)
    #                                 move_id = self._cr.fetchone()
    #                                 get_stock_move = self.env['stock.move'].sudo().search([('id', '=', move_id)])
    #                                 # if line.product_id.tracking != 'serial':
    #                                 #     query = """update stock_move set state='draft' where id={}""".format(
    #                                 #         line.move_id.ids[0])
    #                                 #     self._cr.execute(query=query)
    #                                 #     # rec.move_id.write({
    #                                 #     #     'state':'confirmed'
    #                                 #     # })
    #                                 #     get_picking_lot_line -= line
    #                                 #     if line.product_uom_qty-rec.return_qty>=0:
    #                                 #         line.product_uom_qty-=rec.return_qty
    #                                 #     get_quantity_to_demand = sum(get_stock_move.move_line_ids.mapped(
    #                                 #         'product_uom_qty'))
    #                                 #
    #                                 #     get_stock_move.product_uom_qty = get_quantity_to_demand
    #                                 # if line.product_id.tracking=='serial':
    #                                 move_lines += get_picking_lot_line.search([('id', '=', line.ids[0])])
    #                                 # self.env['stock.move.line'].search([('id','=',rec.ids[0])]).sudo().unlink()
    #                                 get_picking_lot_line -= line
    #                                 line.unlink()
    #                                 # get_quantity_to_demand = sum(
    #                                 #     rec.consumed_picking_id.move_ids_without_package.filtered(lambda x:x.product_id==line).move_line_ids.mapped(
    #                                 #         'product_uom_qty'))
    #                                 get_quantity_to_demand = sum(get_stock_move.move_line_ids.mapped(
    #                                     'product_uom_qty'))
    #                                 get_stock_move.product_uom_qty = get_quantity_to_demand
    #                 # *******************************************************************
    #
    #         if rec.product_id.tracking == 'none':
    #             get_move = rec.consumed_picking_id.move_ids_without_package.filtered(
    #                 lambda x: x.product_id.id == rec.product_id.id)
    #             get_move_line = rec.consumed_picking_id.move_ids_without_package.move_line_ids.filtered(
    #                 lambda x: x.product_id.id == rec.product_id.id)
    #             for line in get_move_line:
    #                 if line.product_uom_qty - rec.return_qty >= 0:
    #                     line.product_uom_qty -= rec.return_qty
    #                 get_quantity_to_demand = sum(get_move.move_line_ids.mapped(
    #                     'product_uom_qty'))
    #                 get_move.product_uom_qty = get_quantity_to_demand
    #
    #                 # *******************************************************************
    #
    #         rec.consumed_status = 'unconsumed'

    @api.onchange('lot_id')
    def set_serial_product_qty(self):
        for rec in self:
            if rec.product_id.tracking == 'serial':
                rec.return_qty = len(rec.lot_id)

    @api.onchange('unconsumed_to_consume_lot')
    def set_serial_product_qty_to_unconsume_to_consume(self):
        for rec in self:
            if rec.product_id.tracking == 'serial':
                rec.unconsume_to_consume_return_qty = len(rec.unconsumed_to_consume_lot)

    # @api.depends('company_id')
    # def set_allocated_lot(self):
    #     for rec in self:
    #         get_lots = rec.consumed_picking_id.move_ids_without_package.move_line_ids.lot_id
    #         rec.allocated_lot = get_lots

    @api.depends('company_id')
    def set_allocated_lot(self):
        for rec in self:
            if rec.consumed_picking_id and rec.product_id:
                move_lines = rec.consumed_picking_id.move_ids_without_package.filtered(
                    lambda m: m.product_id.id == rec.product_id.id
                ).mapped('move_line_ids')

                rec.allocated_lot = move_lines.mapped('lot_id')
            else:
                rec.allocated_lot = False

# class consumption_details(models.Model):
#     _name = 'so.item.consumption.details'
#
#     product_id = fields.Many2one('product.product',string="Part")
#     quantity=fields.Float(string="Quantity")
