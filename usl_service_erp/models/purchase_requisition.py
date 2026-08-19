from odoo import models, fields, api, _
from odoo.exceptions import AccessError, UserError
from datetime import datetime

# from odoo.tools.populate import compute


class InheritPurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    part_line_id = fields.Many2one('add.part')
    service_order_id = fields.Many2one('field.service')

    def button_confirm(self):
        res = super(InheritPurchaseOrder, self).button_confirm()
        for rec in self:
            competitive_statement = self.env['competitive.statement'].search([('name', '=', rec.origin)])
            log_data = self.env['service.transaction.log'].sudo().search([
                ('service_order_id', '=', competitive_statement.requisition_id.service_order_id.id),
                ('service_type', '=', competitive_statement.requisition_id.service_order_id.service_type.id)
            ])
            for log in log_data:
                user_name = self.env.user.partner_id.name
                if log.purchase_approval_approve_by_name:
                    log.purchase_approval_approve_by_name += ', ' + user_name
                else:
                    log.purchase_approval_approve_by_name = user_name
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if log.purchase_approval_approve_date:
                    log.purchase_approval_approve_date += ' | ' + current_time
                else:
                    log.purchase_approval_approve_date = current_time
            picking_ids = self.env['stock.picking'].search([('origin', '=', rec.name)])
            if rec.service_order_id and rec.part_line_id:
                for picking in picking_ids:
                    picking.write({
                        'is_from_add_part_line': True,
                        'part_line_id': rec.part_line_id.id,
                        'service_order_id': rec.service_order_id.ids,
                    })
        return res

class UslPurchaseRequisition(models.Model):
    _inherit = 'usl.purchase.requisition'

    part_line_id = fields.Many2one('add.part')
    service_order_id = fields.Many2one('field.service')
    stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type")
    price_query_chat_ids = fields.One2many('price.query.chat', 'pq_no', string="Price Query Chat")

    def name_get(self):
        result = []
        for rec in self:
            name = f"{rec.name} ({rec.service_order_id.order_no})" if rec.service_order_id else rec.name
            result.append((rec.id, name))
        return result

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        args = args or []
        domain = ['|', ('name', operator, name), ('service_order_id.order_no', operator, name)]
        records = self.search(domain + args, limit=limit)
        return records.name_get()

    @api.onchange('product_id')
    def _onchange_product_id(self):
        for rec in self:
            if rec.product_id:
                rec.part_no_id = rec.product_id.part_number_id

    @api.model
    def create(self, vals):
        res = super(UslPurchaseRequisition, self).create(vals)

        # # for rec in self:
        # existing_part_rec = self.env['add.part'].search([('id', '=', vals['part_line_id'])])
        #
        # if vals.get('part_line_id') and vals.get('service_order_id'):
        #     user_partner_rec = self.env['res.partner'].search([('id', '=', self.env.user.partner_id.id)])
        #     self.env['line.transaction.log'].create({
        #         'transaction_id': vals['part_line_id'],
        #         'transaction_type': 'price_query',
        #         'part_id': existing_part_rec.part_id.id,
        #         'pq_create_by': self.env.user.id,
        #         'pq_create_by_name': user_partner_rec.name,
        #         'pq_create_date': datetime.now(),
        #         'service_order_id':vals['service_order_id'],
        #     })

        return res
        #
        # -----------------------------
        # When user selects a chat
        # -----------------------------
    price_query_chat_id = fields.Many2one(
        'price.query.chat',
        string="Price Query",
        domain="[('pq_no', '=', False)]"
    )

    # Remove all previous chats and set only the selected one
    @api.onchange('price_query_chat_id', 'price_query_chat_id.message_ids')
    def _onchange_price_query_chat_id(self):
        if self.price_query_chat_id:
            # Remove all previous chats and set only the selected one
            self.price_query_chat_ids = [(5, 0, 0), (4, self.price_query_chat_id.id)]

            # Clear the selection field
            # self.price_query_chat_id = False

    # 🔹 When PR is created
    # @api.model
    # def create(self, vals):
    #     res = super().create(vals)
    #
    #     if vals.get('price_query_chat_id'):
    #         self.env['price.query.chat'].browse(vals['price_query_chat_id']).write({
    #             'pq_no': res.id
    #         })
    #
    #     return res
    #
    # # 🔹 When PR is updated
    # def write(self, vals):
    #     res = super().write(vals)
    #
    #     if vals.get('price_query_chat_id'):
    #         for rec in self:
    #             rec.price_query_chat_id.write({
    #                 'pq_no': rec.id
    #             })
    #
    #     return res



class InheritCompetitiveStatement(models.Model):
    _inherit = 'competitive.statement'

    is_from_add_part = fields.Boolean()

    @api.onchange('requisition_id')
    def onchange_requisition_id(self):
        res = super(InheritCompetitiveStatement, self).onchange_requisition_id()
        requisition_id = self.env['usl.purchase.requisition'].search([('id', '=', self.requisition_id.id)])
        if requisition_id.part_line_id and requisition_id.service_order_id:
            self.is_from_add_part = True
        else:
            self.is_from_add_part = False

        return res

    def create_purchase_order(self):
        res = super(InheritCompetitiveStatement, self).create_purchase_order()
        for rec in self:
            log_data = self.env['service.transaction.log'].sudo().search([
                ('service_order_id', '=', rec.requisition_id.service_order_id.id),
                ('service_type', '=', rec.requisition_id.service_order_id.service_type.id)
            ])
            for log in log_data:
                user_name = self.env.user.partner_id.name
                if log.purchase_approval_raise_by_name:
                    log.purchase_approval_raise_by_name += ', ' + user_name
                else:
                    log.purchase_approval_raise_by_name = user_name
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if log.purchase_approval_date:
                    log.purchase_approval_date += '| ' + current_time
                else:
                    log.purchase_approval_date = current_time
            requisition_id = self.env['usl.purchase.requisition'].search([('id', '=', self.requisition_id.id)])
            if requisition_id.part_line_id and requisition_id.service_order_id:
                self.is_from_add_part = True
            else:
                self.is_from_add_part = False
            if rec.is_from_add_part:
                purchase_order_ids = self.env['purchase.order'].search([('origin', '=', rec.name), ('is_from_prq', '=', True)])
                stock_type =  rec.requisition_id.part_line_id.diagnosis_id.warranty.name + '%'
                if rec.requisition_id.stock_type == 'none':
                    stock_type_id = self.env['stock.type.config'].search([('name', '=ilike', 'Non-Warranty' )])
                else:
                    stock_type_id = self.env['stock.type.config'].search([('name', '=ilike', rec.requisition_id.stock_type)])
                for order in purchase_order_ids:
                    order.write({
                        'stock_type_id': stock_type_id.id,
                        'part_line_id': rec.requisition_id.part_line_id.id,
                        'service_order_id': rec.requisition_id.service_order_id.id,
                        # 'stock_type_id': rec.requisition_id.stock_type
                    })
        return res

class InheritStockPicking(models.Model):
    _inherit = 'stock.picking'

    is_send_to_engineer_location = fields.Boolean()
    def button_validate(self):
        res = super(InheritStockPicking, self).button_validate()
        for rec in self:
            if rec.is_from_add_part_line:
                branch_id = rec.part_line_id.diagnosis_id.branch_location_id
                department_id = rec.part_line_id.diagnosis_id.department_id
                # warehouse_id = self.env['stock.warehouse'].search([
                #     ('branch_id', '=', branch_id.id),('is_engineering_warehouse','=',True),
                #     ('stock_type', '=', rec.stock_type_id.id)
                # ])
                # location_dest_id = warehouse_id.lot_stock_id
                # picking_type_id = warehouse_id.int_type_id
                location_dest_id = rec.part_line_id.warehouse_location.id
                warehouse = self.env['stock.warehouse'].search([('lot_stock_id', '=', location_dest_id)])
                picking_type_id = warehouse.int_type_id
                # picking_type_id = self.env['stock.warehouse'].search(['lot_stock_id','=',location_dest_id]).int_type_id
                engineer_id = self.env['diagnosis.repair.lines'].search([
                    ('diagnosis_repair', '=', rec.part_line_id.diagnosis_id.id),
                    ('symptoms', '=', rec.part_line_id.symptom_id.id)
                ]).engineer.partner_id

                prepare_line= []
                for line in rec.move_ids:
                    prepare_line.append((0, 0, {
                        'origin': rec.name,
                        'name': line.product_id.product_tmpl_id.name,
                        'product_id': line.product_id.id,
                        'product_uom_qty': line.quantity,
                        'product_uom': line.product_id.uom_id.id,
                        'location_id': rec.location_dest_id.id,
                        'location_dest_id':  location_dest_id,
                    }))

                vals = {
                    'origin': rec.name,
                    'part_line_id': rec.part_line_id.id,
                    'partner_id': engineer_id.ids[0],
                    'picking_type_id': picking_type_id.id,
                    'location_id': rec.location_dest_id.id,
                    'stock_type_id': rec.stock_type_id.id,
                    'branch_id': branch_id.id,
                    'location_dest_id': location_dest_id,
                    'operating_unit_id': rec.operating_unit_id.id,
                    'operating_unit_dest_id': department_id.id,
                    'is_send_to_engineer_location': True,
                    'move_ids': prepare_line
                }
                new_picking_id = self.env['stock.picking'].create(vals)
                if new_picking_id:
                    new_picking_id.action_confirm()
                    # new_picking_id.action_set_quantities_to_reservation()
                    new_picking_id.button_submit_approval()
                if rec.part_line_id:
                    rec.part_line_id.write({
                        'receive_picking_id': new_picking_id.id,
                    })
        return res


    # def action_confirm(self):
    #     for rec in self:
    #         if rec.is_send_to_engineer_location:
    #             picking_id = self.env['stock.picking'].search([('is_from_add_part_line', '=', True), ('part_line_id', '=', rec.part_line_id.id)])
    #             product_lot = {}
    #             for line in picking_id.move_ids:
    #                 if line.product_id.tracking == 'serial':
    #                     product_lot[line.product_id] = line.lot_ids
    #                 else:
    #                     product_lot[line.product_id] = line.product_uom_qty
    #
    #
    #             move_line_records = []
    #             for line in rec.move_ids:
    #                 rec.state = 'assigned'
    #                 line.state = rec.state
    #                 if line.product_id.tracking == 'serial':
    #                     for product_id, lot_ids in product_lot.items():
    #                         if product_id.id == line.product_id.id:
    #                             for lot_id in lot_ids:
    #                                 move_line_vals = {
    #                                     'move_id': line.id,
    #                                     'product_id': product_id.id,
    #                                     'picking_id': rec.id,
    #                                     'lot_id': lot_id.id,
    #                                     'product_uom_id': line.product_id.uom_id.id,
    #                                     'product_uom_qty': 1,
    #                                     'location_id': line.location_id.id,
    #                                     'location_dest_id': line.location_dest_id.id,
    #                                 }
    #                                 move_line_records.append(move_line_vals)
    #                                 # if the product is serial then update the stock_quant
    #                                 # reserved_quantity based on lot_ids where qty is one by one
    #                                 stock_quant = self.env['stock.quant'].search([
    #                                     ('product_id', '=', line.product_id.id),
    #                                     ('lot_id', '=', lot_id.id),
    #                                     ('location_id', '=', line.location_id.id)
    #                                 ])
    #                                 if stock_quant:
    #                                     stock_quant.write({
    #                                         'reserved_quantity': 1,
    #                                     })
    #                                 else:
    #                                     # Create a new stock_quant record if it doesn't exist
    #                                     stock_quant = self.env['stock.quant'].create({
    #                                         'lot_id': lot_id.id,
    #                                         'product_id': line.product_id.id,
    #                                         'location_id': line.location_id.id,
    #                                         'reserved_quantity': 1,
    #                                     })
    #
    #                 else:
    #                     for product_id, qty in product_lot.items():
    #                         move_line_vals = {
    #                             'move_id': line.id,
    #                             'product_id': product_id.id,
    #                             'picking_id': rec.id,
    #                             'lot_id': False,
    #                             'product_uom_id': line.product_id.uom_id.id,
    #                             'product_uom_qty': qty,
    #                             'location_id': line.location_id.id,
    #                             'location_dest_id': line.location_dest_id.id,
    #                         }
    #                         move_line_records.append(move_line_vals)
    #
    #                         # if the product is non-serial then update the stock_quant
    #                         # reserved_quantity with the product_uom_qty
    #                         stock_quant = self.env['stock.quant'].search([
    #                             ('product_id', '=', line.product_id.id),
    #                             ('location_id', '=', line.location_id.id)
    #                         ])
    #                         if stock_quant:
    #                             for data in stock_quant:
    #                                 data.write({
    #                                     'reserved_quantity': data.reserved_quantity + qty,
    #                                 })
    #
    #                         break
    #             self.env['stock.move.line'].create(move_line_records)
    #
    #         else:
    #             super(InheritStockPicking, self).action_confirm()