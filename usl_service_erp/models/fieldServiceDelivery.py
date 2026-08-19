from email.policy import default
from odoo import api, fields, models, _
import datetime

# from odoo.addons.test_impex.models import field
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
# from odoo.tools.populate import compute


class FieldServiceDelivery(models.Model):
    _inherit = "stock.picking"
    _order = 'scheduled_date'



    picking_delivery = fields.Boolean(default=False)
    service_ids = fields.Many2many('field.service', 'stock_picking_rel', string='Service Order')
    partner_id = fields.Many2one('res.partner', string='Customer')
    remark = fields.Char(string='Remark')
    is_create = fields.Boolean(string='Is Create')
    is_receive_from_so_page = fields.Boolean()
    barcode = fields.Char(string='Scan So Barcode')
    item_consumption_log_ids = fields.One2many(comodel_name='item.consumption.log', inverse_name='stock_picking_id',
                                               string='Item Consumption Lines')
    is_so_delivery = fields.Boolean(string='Is SO Delivery', default=True)
    is_consumption_delivery=fields.Boolean()

    bulk_so = fields.Boolean(default=False)
    origin_branch_id = fields.Many2one('res.branch')

    delivery_btn_flg = fields.Boolean(default=False)
    apporval_perm = fields.Boolean(default=False,compute='_delivery_order_approval')

    cn = fields.Many2one('courier.receive.line', string="Courier CN")
    retail = fields.Many2one('res.partner',string='Corporate/Dealer Name')

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        if self.env.context.get('default_bulk_so'):
            res['branch_id'] = self.env.user.branch_id.id
            delivery = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
                 ('code', '=', 'outgoing')])
            res['picking_type_id']= delivery[:1].id


        return res

    def create(self):
        res = super(FieldServiceDelivery, self).create(self)

    def onchange_delivery_btn(self):
        for rec in self:
            if rec.delivery_btn_flg:
                self.env['stock.warehouse'].search([('is_returnable_warehouse','=',True),('branch_id','=',self.env.branch)])

    @api.depends('state','origin_branch_id','company_id')
    def _delivery_order_approval(self):
        for rec in self:
            so = self.env['field.service'].search([('order_no', '=', rec.barcode)], limit=1)
            if rec.picking_delivery and so:
                branch_id = rec.branch_id.id if rec.branch_id else None
                origin_branch_id = so.origin_branch.id if so.origin_branch else None
                target_branch_id = branch_id if branch_id == origin_branch_id else origin_branch_id

                if target_branch_id:
                    config = self.env['delivery.order.approval.config'].search([
                        ('user_branch', '=', target_branch_id),
                        ('user_name', '=', self.env.user.id)
                    ], limit=1)

                    rec.apporval_perm = self.env.user.id in config.user_name.ids
                else:
                    rec.apporval_perm = False
            else:
                rec.apporval_perm = False


    def delivery_view_render(self):
        tree_id = self.env.ref("usl_service_erp.so_delivery_tree_view")
        form_id = self.env.ref("usl_service_erp.so_delivery_form_view")
        search_id= self.env.ref("usl_service_erp.view_picking_delivery_search_view")
        delivery = self.env['stock.picking.type'].search(
            [('warehouse_id', '=', self.env.user.context_default_warehouse_id.id),
             ('code', '=', 'outgoing')])
        return {
            'type': 'ir.actions.act_window',
            'name': 'Service Order Delivery',
            'view_type': 'form',
            'res_model': 'stock.picking',
            'domain': [
                ('name', 'ilike', 'SOD-')],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form'), (search_id.id, 'search')],
            'context': {'default_picking_type_id': delivery[:1].id,
                        'default_service_ids': self.ids,
                        'default_picking_delivery': True,
                        'default_bulk_so': True,
                        },
            'target': 'current'
        }

    # def _action_done(self):
    #     res = super(FieldServiceDelivery, self)._action_done()
    #     if 'default_picking_delivery' in self.env.context.keys() and self.env.context.get(
    #             'default_picking_delivery') == True:
    #         get_status = self.env['repair.status'].sudo().search(
    #             [('repair_status', '=', 'Closed/Delivered')])
    #         for rec in self.service_ids:
    #             rec.repair_status1 = get_status.id
    #         for val in self:
    #             consumption_so = self.env[('item.consumption')].sudo().search([('order_id', '=', val.service_ids.ids)])
    #             for i in consumption_so.item_consumption_line_ids:
    #                 p = self.env['stock.picking'].search(
    #                     [('name', '=', i.good_ct_serial_picking), ('state', 'not in', ('done', 'cancel'))])
    #                 if p:
    #                     p.move_line_ids_without_package.write({
    #                         'qty_done': i.qty,
    #                     })
    #                     p.button_validate()
    #     return res

    # def action_confirm(self):
    #     res=super(FieldServiceDelivery, self).action_confirm()
    #     for rec in self:
    #         if rec.picking_delivery == True:
    #             for line in rec.move_ids_without_package:
    #                 line.clear_all_line()
    #                 line.transferred_serial_field = str(line.so_reference.imei_no)
    #                 line.get_lot_serial()
    #
    #                 return res
    #         else:
    #             return res

    def _action_done(self):
        res = super(FieldServiceDelivery, self)._action_done()
        if 'default_picking_delivery' in self.env.context.keys() and self.env.context.get(
                'default_picking_delivery') == True:
            for picking in self:

                for rec in picking.move_ids_without_package:
                    # rec.so_reference.delivery_date = self.date_done
                    diagnosis_so = False
                    quality_assurance_so = False
                    if picking.picking_delivery == True:
                        diagnosis_so = self.env[('diagnosis.repair')].sudo().search([('order_id', '=', rec.so_reference.id)])
                        quality_assurance_so = self.env[('quality.assurance')].sudo().search([('order_id', '=', rec.so_reference.id)])
                    # query="""update diagnosis_repair set repair_status_id='{}' where id ={}""".format(self.env['repair.status'].sudo().search( [('transection_type.name', '=', 'Closed/Delivered')]).id,diagnosis_so.id)
                    # self._cr.execute(query=query)
                    # diagnosis_so.write({'repair_status_id': self.env['repair.status'].sudo().search([('transection_type.name', '=', 'Closed/Delivered')]).id})
                    if rec.so_reference.repair_status1.repair_status == 'Product Return To Customer':
                        rec.so_reference.write({
                            'repair_status1': self.env['repair.status'].sudo().search(
                                [('transection_type.name', '=', 'Cancelled/Delivered')]).id,
                            'delivery_date': self.date_done,
                            'delivery_by': self.create_uid.id
                        })
                        if diagnosis_so:
                            query="""update diagnosis_repair set repair_status_id='{}' where id ={}""".format(self.env['repair.status'].sudo().search( [('transection_type.name', '=', 'Cancelled/Delivered')]).id,diagnosis_so.id)
                            self._cr.execute(query=query)
                        if quality_assurance_so:
                            repair_status = self.env['repair.status'].sudo().search(
                                [('transection_type.name', '=', 'Cancelled/Delivered')], limit=1)
                            for qa in quality_assurance_so:
                                query = f"UPDATE quality_assurance SET repair_status_id = {repair_status.id} WHERE id = {qa.id}"
                                self._cr.execute(query)
                    else:
                        rec.so_reference.write({
                            'repair_status1': self.env['repair.status'].sudo().search(
                                [('transection_type.name', '=', 'Closed/Delivered')]).id,
                            'delivery_date': self.date_done,
                            'delivery_by': self.create_uid.id
                        })
                        if diagnosis_so:
                            query = """update diagnosis_repair set repair_status_id='{}' where id ={}""".format(self.env['repair.status'].sudo().search([('transection_type.name', '=', 'Closed/Delivered')]).id, diagnosis_so.id)
                            self._cr.execute(query=query)
                        if quality_assurance_so:
                            repair_status = self.env['repair.status'].sudo().search(
                                [('transection_type.name', '=', 'Closed/Delivered')], limit=1)
                            for qa in quality_assurance_so:
                                query = f"UPDATE quality_assurance SET repair_status_id = {repair_status.id} WHERE id = {qa.id}"
                                self._cr.execute(query)
                for val in picking.item_consumption_log_ids:
                    consumption_so = self.env[('so.item.consumption')].sudo().search([('so_id', '=', val.order_id.id),('consumed_status', '=', 'consumed')])
                    for i in consumption_so:
                        p = self.env['stock.picking'].search(
                            [('id', '=', i.consumed_picking_id.id), ('state', 'not in', ('done', 'cancel'))])
                        if p:
                            p.move_line_ids_without_package.write({
                                'quantity': i.consume_quantity,
                            })
                            p.button_validate()
        return res

    @api.model
    def create(self, vals):
        if 'move_ids_without_package' in vals.keys():
            for line in vals['move_ids_without_package']:
                line[2].pop('product_qty', None)
        res = super(FieldServiceDelivery, self).create(vals)
        if res.picking_delivery == True:
            res.name = self.env['ir.sequence'].next_by_code('so.delivery') or _('New')
        # field service monitoring data start
        for rec in self:
            if rec.service_ids:
                monitoring_line = rec.env['field.service.monitoring.data'].search(
                    [('so_number', '=', rec.service_ids.id)])
                if monitoring_line:
                    monitoring_line.delivery_no = rec.name
                    monitoring_line.delivery_by = rec.env.user.id
                    monitoring_line.delivery_date = rec.create_date
                    if monitoring_line.product_receive_date:
                        monitoring_line.delivery_tat = (monitoring_line.product_receive_date - rec.create_date).days
                    else:
                        monitoring_line.delivery_tat = 0

                    if monitoring_line.expected_deliver_date:
                        monitoring_line.delivery_delay = (monitoring_line.expected_deliver_date - rec.create_date).days
                    else:
                        monitoring_line.delivery_delay = 0

        # field service monitoring data End

        return res

    # def write(self, vals):
    #     if 'move_ids_without_package' in vals.keys():
    #         for line in vals['move_ids_without_package']:
    #             if isinstance(line, list) and len(line) > 2 and isinstance(line[2], dict):
    #                 line[2].pop('product_qty', None)
    #     res = super(FieldServiceDelivery, self).write(vals)
    #     return res

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        for rec in self:
            return {'domain': {
                'service_ids': [('customer_id', '=', rec.partner_id.id), ('repair_status1', '=', 'Ready To Deliver')]}}

    @api.onchange('service_ids')
    def onchange_service_ids(self):
        user = self.env['res.users'].browse(self._context.get('uid'))
        self.move_ids_without_package = [(6, 0, [])]
        line = [(5, 0, 0)]
        for service in self.service_ids:
            if service.branch_name.id != self.env.user.branch_id.id:
                raise UserError(_('Service Order "%s" does not belong to your branch.') % service.display_name)
            for rec in self.env['field.service'].search([('order_no', '=', service.display_name)]):
                lot_ids = self.env['stock.lot'].sudo().search([('name', '=', rec.imei_no),('ref','not ilike','defective%')]).ids if rec.imei_no else []
                vals = (0, 0, {
                    'product_id': rec.product_id.id,
                    'so_reference': rec.ids[0],
                    'description_picking': rec.product_id.product_tmpl_id.name,
                    'name': rec.product_id.product_tmpl_id.name,
                    'product_uom_qty': 1,
                    'product_uom': rec.product_id.product_tmpl_id.uom_id.id,
                    'location_id': self.location_id.id,
                    'location_dest_id': self.location_dest_id.id,
                    'branch_id': user.branch_id.id,
                    'imei_no': rec.imei_no,
                    'lot_ids': [(6, 0, lot_ids)],
                    'is_parts_consumed': rec.is_parts_consumed,
                    'is_billed': rec.is_billed,
                    'repair_status': rec.repair_status1.id,
                })
                line.append(vals)
        self.move_ids_without_package = line

    def button_validate(self):
        # Clean-up the context key at validation to avoid forcing the creation of immediate
        # transfers.
        if not self.branch_id:
            self.branch_id = self.env.user.branch_id

        if not self.is_create:
            return super().button_validate()
        ctx = dict(self.env.context)
        ctx.pop('default_immediate_transfer', None)
        self = self.with_context(ctx)

        # Sanity checks.
        pickings_without_moves = self.browse()
        pickings_without_quantities = self.browse()
        pickings_without_lots = self.browse()
        products_without_lots = self.env['product.product']
        for picking in self:
            if not picking.move_ids and not picking.move_line_ids:
                pickings_without_moves |= picking

            picking.message_subscribe([self.env.user.partner_id.id])
            picking_type = picking.picking_type_id
            precision_digits = self.env['decimal.precision'].precision_get('Product Unit of Measure')
            no_quantities_done = all(
                float_is_zero(move_line.quantity, precision_digits=precision_digits) for move_line in
                picking.move_line_ids.filtered(lambda m: m.state not in ('done', 'cancel')))
            no_reserved_quantities = all(
                float_is_zero(move_line.quantity_product_uom, precision_rounding=move_line.product_uom_id.rounding) for move_line
                in picking.move_line_ids)
            if no_reserved_quantities and no_quantities_done:
                pickings_without_quantities |= picking

            if picking_type.use_create_lots or picking_type.use_existing_lots:
                lines_to_check = picking.move_line_ids
                if not no_quantities_done:
                    lines_to_check = lines_to_check.filtered(
                        lambda line: float_compare(line.quantity, 0, precision_rounding=line.product_uom_id.rounding))
                for line in lines_to_check:
                    product = line.product_id
                    if product and product.tracking != 'none':
                        if not line.lot_name and not line.lot_id:
                            pickings_without_lots |= picking
                            products_without_lots |= product

        if not self._should_show_transfers():
            if pickings_without_moves:
                raise UserError(_('Please add some items to move.'))
            if pickings_without_quantities:
                raise UserError(self._get_without_quantities_error_message())
            if pickings_without_lots:
                raise UserError(_('You need to supply a Lot/Serial number for products %s.') % ', '.join(
                    products_without_lots.mapped('display_name')))
        else:
            message = ""
            if pickings_without_moves:
                message += _('Transfers %s: Please add some items to move.') % ', '.join(
                    pickings_without_moves.mapped('name'))
            if pickings_without_quantities:
                message += _(
                    '\n\nTransfers %s: You cannot validate these transfers if no quantities are reserved nor done. To force these transfers, switch in edit more and encode the done quantities.') % ', '.join(
                    pickings_without_quantities.mapped('name'))
            if pickings_without_lots:
                message += _('\n\nTransfers %s: You need to supply a Lot/Serial number for products %s.') % (
                    ', '.join(pickings_without_lots.mapped('name')),
                    ', '.join(products_without_lots.mapped('display_name')))
            if message:
                raise UserError(message.lstrip())

        # Run the pre-validation wizards. Processing a pre-validation wizard should work on the
        # moves and/or the context and never call `_action_done`.
        if not self.env.context.get('button_validate_picking_ids'):
            self = self.with_context(button_validate_picking_ids=self.ids)
        res = self._pre_action_done_hook()
        if res is not True:
            return res

        # Call `_action_done`.
        if self.env.context.get('picking_ids_not_to_backorder'):
            pickings_not_to_backorder = self.browse(self.env.context['picking_ids_not_to_backorder'])
            pickings_to_backorder = self - pickings_not_to_backorder
        else:
            pickings_not_to_backorder = self.env['stock.picking']
            pickings_to_backorder = self
        pickings_not_to_backorder.with_context(cancel_backorder=True)._action_done()
        pickings_to_backorder.with_context(cancel_backorder=False)._action_done()

        if self.env.user.has_group('stock.group_reception_report') \
                and self.env.user.has_group('stock.group_auto_reception_report') \
                and self.filtered(lambda p: p.picking_type_id.code != 'outgoing'):
            lines = self.move_ids.filtered(lambda m: m.product_id.type == 'product' and m.state != 'cancel' and m.quantity and not m.move_dest_ids)
            if lines:
                # don't show reception report if all already assigned/nothing to assign
                wh_location_ids = self.env['stock.location']._search(
                    [('id', 'child_of', self.picking_type_id.warehouse_id.view_location_id.id),
                     ('usage', '!=', 'supplier')])
                if self.env['stock.move'].search([
                    ('state', 'in', ['confirmed', 'partially_available', 'waiting', 'assigned']),
                    ('product_qty', '>', 0),
                    ('location_id', 'in', wh_location_ids),
                    ('move_orig_ids', '=', False),
                    ('picking_id', 'not in', self.ids),
                    ('product_id', 'in', lines.product_id.ids)], limit=1):
                    action = self.action_view_reception_report()
                    action['context'] = {'default_picking_ids': self.ids}
                    return action

        return True

    @api.onchange('barcode')
    def barcode_scanning(self):
        user = self.env['res.users'].browse(self._context.get('uid'))
        if self.barcode:
            po_line = []
            for rec in self:
                if rec.picking_delivery:
                    # check SO status for delivery
                    get_field_service=self.env['field.service'].sudo().search([('order_no','=',rec.barcode)],limit=1)
                    if get_field_service:
                        get_all_delivery_state_repair_status = self.env['repair.status'].sudo().search(
                            [('is_delivery', '=', True)])
                        # if get_field_service.repair_status1.transection_type.name != 'Ready To Deliver':
                        if get_field_service.repair_status1.id not in get_all_delivery_state_repair_status.ids:
                            raise ValidationError(_("{} already delivered.".format(get_field_service.order_no)))
                        # check SO status for delivery
                        # When deliver SO check it added in any undone picking
                        check_so_has_any_undone_delivery = self.env['stock.move'].sudo().search(
                            [('so_reference', '=', get_field_service.id), ('state', 'not in', ('done', 'cancel'))],limit=1)
                        if check_so_has_any_undone_delivery:
                            raise ValidationError(_("{} already added in {}".format(get_field_service.order_no,check_so_has_any_undone_delivery.picking_id.name)))

                if rec.barcode and not rec.is_cancel_diagnosis_transfer:
                    pro = self.env['field.service'].search([('order_no', '=', rec.barcode)])
                    # if rec.branch_id != pro.branch_name and rec.branch_id:
                    #     raise UserError(_('Service Order "%s" does not belong to your branch.') % rec.barcode)
                    # query="""select stock_picking_id from service_id where field_service_id={}""".format(rec.barcode)
                    # self._cr.execute(query=query)
                    # get_picking=self._cr.fetchall()
                    # get_picking_list=[picking[0] for picking in get_picking]
                    lot_ids = self.env['stock.lot'].sudo().search([('name', '=', pro.imei_no),('ref','not ilike','defective%')]).ids if pro.imei_no else []
                    rec.retail = pro.retail
                    inv = self.env['account.move'].search([('so_number', '=', pro.id)])
                    # collection = self.env['batch.payment'].search([('service_order_id', '=', pro.id)])
                    if pro.warranty_status.is_warranty == False and not inv and not pro.skip_bill:
                        raise UserError(
                            _('This SO "%s" is Non-Warranty Status, Please Invoice first and Collect Payment for Delivery.') % pro.order_no)
                    if pro.repair_status1.repair_status not in ['Product Return To Customer', 'Sales Return(STBL)']:
                        picking = self.env['stock.picking'].sudo().search(
                            [('service_order_id', '=', pro.id), ('active_picking', '=', True)])
                        # if not picking or picking.state != 'done':
                        #     raise ValidationError("Service Order is not Transfered from Delivery Department")
                        del_status = self.env['repair.status'].search([('is_delivery', '=', True)])
                        if not any(status in del_status for status in pro.repair_status1):
                            raise UserError(_('The SO "%s" is not Ready for Delivery.') % rec.barcode)
                        if pro:
                            if rec.branch_id != pro.branch_name and rec.branch_id:
                                raise UserError(_('The SO "%s" is not in this  Branch') % rec.barcode)
                            if self.partner_id and self.partner_id.id != pro.retail.id:
                                raise UserError('Customer name must be same')
                            else:
                                self.partner_id = pro.retail.id
                        else:
                            rec.partner_id
                            raise UserError(_('The SO "%s" is not Ready for Delivery.') % rec.barcode)


                        if pro:
                            consumed_ids = self.env['so.item.consumption'].search(
                                [('so_id', '=', pro.id), ('consumed_status', '=', 'consumed')])
                            val_list = []
                            flag = False
                            if consumed_ids:
                                pro.is_parts_consumed = True
                                for consu in consumed_ids:
                                    vals = {
                                        'order_id': consu.so_id.id,
                                        'part': consu.part_line_id.part_id.id,
                                        'qty': int(consu.consume_quantity),
                                        'so_item_consumption_id': consu.id,
                                        'good_ct_serial_no': consu.allocated_lot.ids[0] if consu.allocated_lot.ids else False,
                                        'bad_ct_serial_no': consu.part_line_id.defective_sno,
                                        'picking_type_id': consu.consumed_picking_id.picking_type_id.id
                                    }
                                    val_list.append((0, 0, vals))
                            flag = False
                            warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x: x.is_engineering_warehouse == False and x.is_returnable_warehouse == True and x.branch_id.id == self.branch_id.id)
                            if warehouses:
                                loc = warehouses.lot_stock_id.id
                                rec.location_id = loc

                                # Fixed: Get warehouse from location
                                if rec.location_id and rec.location_id.warehouse_id:
                                    stock_picking_type = self.env['stock.picking.type'].search([
                                        ('code', '=', 'outgoing'),
                                        ('warehouse_id', '=', rec.location_id.warehouse_id.id)
                                    ], limit=1)  # Added limit=1 for safety
                                    rec.picking_type_id = stock_picking_type.id if stock_picking_type else False
                            # Prevent duplicate line for the same SO: match by so_reference
                            if rec.move_ids_without_package:
                                for x in rec.move_ids_without_package:
                                    if x.so_reference and x.so_reference.id == pro.id:
                                        x.product_uom_qty = 1
                                        # rec.item_consumption_log_ids = val_list
                                        rec.item_consumption_log_ids = [(5, 0, 0)] + val_list
                                        flag = True

                            if not flag:
                                inv = self.env['account.move'].search([('so_number', '=', pro.id),('state','in',['draft', 'posted'])])
                                if len(inv) > 1:
                                    # Check if all moves are either draft or posted
                                    all_draft_or_posted = all(move.state in ['draft', 'posted'] for move in inv)

                                    if all_draft_or_posted:
                                        raise ValidationError(_("Multiple invoices found for this Service Order.Only single invoice would be valid, so please cancel other invoices."))
                                vals_new = {
                                    'product_id': pro.product_id.id,
                                    'so_reference': pro.ids[0],
                                    'repair_status': pro.repair_status1.id,
                                    'description_picking': pro.product_id.product_tmpl_id.name,
                                    'name': pro.product_id.product_tmpl_id.name,
                                    'product_uom_qty': 1,
                                    'product_uom': pro.product_id.product_tmpl_id.uom_id.id,
                                    'location_id': picking.location_dest_id.id,
                                    'location_dest_id': rec.location_dest_id.id,
                                    'imei_no': pro.imei_no,
                                    'lot_ids': [(6, 0, lot_ids)],
                                    'is_parts_consumed': pro.is_parts_consumed,
                                    'is_billed': True if inv.payment_state == 'paid' else False,
                                    'branch_id': user.branch_id.id,
                                }

                                # Append via command to avoid replacing or concatenation errors
                                rec.update({'move_ids_without_package': [(0, 0, vals_new)]})
                                # rec.item_consumption_log_ids = val_list
                                rec.item_consumption_log_ids = [(5, 0, 0)] + val_list
                    elif pro.repair_status1.repair_status in ['Product Return To Customer', 'Sales Return(STBL)']:
                        if pro.is_approved == True:
                            picking = self.env['stock.picking'].sudo().search(
                                [('service_order_id', '=', pro.id), ('active_picking', '=', True)])
                            # if not picking or picking.state != 'done':
                            #     raise ValidationError("Service Order is not Transfered from Delivery Department")
                            del_status = self.env['repair.status'].search([('is_delivery', '=', True)])
                            if not any(status in del_status for status in pro.repair_status1):
                                raise UserError(_('The SO "%s" is not Ready for Delivery.') % rec.barcode)
                            if pro:
                                if rec.branch_id != pro.branch_name and rec.branch_id:
                                    raise UserError(_('The SO "%s" is not in this  Branch') % rec.barcode)
                                if self.partner_id and self.partner_id.id != pro.retail.id:
                                    raise UserError('Customer name must be same')
                                else:
                                    self.partner_id = pro.retail.id
                            else:
                                rec.partner_id
                                raise UserError(_('The SO "%s" is not Ready for Delivery.') % rec.barcode)

                            if pro:
                                consumed_ids = self.env['so.item.consumption'].search(
                                    [('so_id', '=', pro.id), ('consumed_status', '=', 'consumed')])
                                val_list = []
                                if consumed_ids:
                                    pro
                                    pro.is_parts_consumed = True
                                    for consu in consumed_ids:
                                        vals = {
                                            'order_id': consu.so_id.id,
                                            'part': consu.part_line_id.part_id.id,
                                            'qty': int(consu.consume_quantity),
                                            'so_item_consumption_id': consu.id,
                                            'good_ct_serial_no': consu.allocated_lot.ids[0] if consu.allocated_lot.ids else False,
                                            'bad_ct_serial_no': consu.part_line_id.defective_sno
                                        }
                                        val_list.append((0, 0, vals))
                                flag = False
                                # rec.location_id = picking.location_dest_id
                                warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x: x.is_engineering_warehouse == False and x.is_returnable_warehouse == True and x.branch_id.id == self.branch_id.id)
                                loc = warehouses.lot_stock_id.id
                                rec.location_id = loc
                                # Prevent duplicate line for the same SO: match by so_reference
                                if rec.move_ids_without_package:
                                    for x in rec.move_ids_without_package:
                                        if x.so_reference and x.so_reference.id == pro.id:
                                            x.product_uom_qty = 1
                                            # rec.item_consumption_log_ids = val_list
                                            rec.item_consumption_log_ids = [(5, 0, 0)] + val_list

                                            flag = True

                                if not flag:
                                    inv = self.env['account.move'].search([('so_number', '=', pro.id),('state','in',['draft', 'posted'])])
                                    if len(inv) > 1:
                                        # Check if all moves are either draft or posted
                                        all_draft_or_posted = all(move.state in ['draft', 'posted'] for move in inv)
                                        if all_draft_or_posted:
                                            raise ValidationError(_("Multiple invoices found for this Service Order. Only single invoice would be valid, so please cancel other invoices"))
                                    vals_new = {
                                        'product_id': pro.product_id.id,
                                        'so_reference': pro.ids[0],
                                        'repair_status': pro.repair_status1.id,
                                        'description_picking': pro.product_id.product_tmpl_id.name,
                                        'name': pro.product_id.product_tmpl_id.name,
                                        'product_uom_qty': 1,
                                        'product_uom': pro.product_id.product_tmpl_id.uom_id.id,
                                        'location_id': picking.location_dest_id.id,
                                        'location_dest_id': rec.location_dest_id.id,
                                        'imei_no': pro.imei_no,
                                        'lot_ids': [(6, 0, lot_ids)],
                                        'is_parts_consumed': pro.is_parts_consumed,
                                        'is_billed': True if inv.payment_state == 'paid' else False,
                                        'branch_id': user.branch_id.id,
                                    }

                                    # Append via command to avoid replacing or concatenation errors
                                    rec.update({'move_ids_without_package': [(0, 0, vals_new)]})
                                    # rec.item_consumption_log_ids = val_list
                                    rec.item_consumption_log_ids = [(5, 0, 0)] + val_list

                        else:
                            raise UserError(_('This SO "%s" is not Ready for Delivery.Please Approved First') % rec.barcode)
                    else:
                        rec.barcode = ''

    #
    # @api.onchange('barcode')
    # def _compute_item_consumption_log(self):
    #     for rec in self:
    #         if rec.barcode:
    #             # item_lines = self.env['item.consumption'].sudo().search([
    #             #     ('order_id', '=', rec.barcodeselect * from so_item_consumption)
    #             # ])
    #             item_lines = self.env['so.item.consumption'].search(
    #                 [('so_id', '=', self.env['field.service'].search([('order_no','=',rec.barcode)]).id), ('consumed_status', '=', 'consumed')])
    #             existing_log_lines = rec.item_consumption_log_ids.filtered(lambda l: l.order_id.order_no == rec.barcode)
    #             if existing_log_lines:
    #                 raise UserError(_('The SO "%s" has already been scanned and processed.') % rec.barcode)
    #             log_lines = []
    #             for consu in item_lines:
    #                 #for item_line in line.item_consumption_line_ids:
    #                     log_lines.append((0, 0, {
    #                         'order_id': consu.so_id.id,
    #                         'part':consu.part_line_id.part_id.id,
    #                         'qty':int(consu.consume_quantity),
    #                         'so_item_consumption_id': consu.id,
    #                         'good_ct_serial_no': consu.allocated_lot.ids[
    #                             0] if consu.allocated_lot.ids else False,
    #                         'bad_ct_serial_no': consu.part_line_id.defective_sno
    #                     }))
    #             rec.item_consumption_log_ids = log_lines
    #         else:
    #             rec.item_consumption_log_ids = False

    @api.onchange('move_ids_without_package')
    def _onchange_move_ids_without_package(self):
        for rec in self:
            if rec._origin and rec._origin.id:
                stock_picking_id = rec._origin.id
            else:
                stock_picking_id = rec.id
            log_lines = self.env['item.consumption.log'].search([('stock_picking_id', '=', stock_picking_id)])
            current_so_references = rec.move_ids_without_package.mapped('so_reference.id')
            for log_line in log_lines:
                if log_line.order_id.id not in current_so_references:
                    log_line.unlink()

    # @api.onchange('move_ids_without_package')
    # def onchange_move_ids_without_package_so_reference(self):
    #     for rec in self:
    #         log_lines = []
    #         for move in rec.move_ids_without_package:
    #             if move.so_reference:
    #                 item_lines = self.env['item.consumption'].sudo().search([('order_id', '=', move.so_reference.id)])
    #                 if item_lines:
    #                     for line in item_lines:
    #                         for item_line in line.item_consumption_line_ids:
    #                             log_lines_val = {
    #                                 'stock_picking_id': rec.id,
    #                                 'order_id': line.order_id.id,
    #                                 'part': item_line.part.id,
    #                                 'qty': item_line.qty,
    #                                 'bad_ct_serial_no': item_line.bad_ct_serial_no,
    #                                 'good_ct_serial_no': item_line.good_ct_serial_no.id,
    #                             }
    #                             log_lines.append((0, 0, log_lines_val))
    #         self.item_consumption_log_ids = log_lines

    # @api.onchange('move_ids_without_package')
    # def _compute_move_ids_without_package_so_reference(self):
    #     for rec in self:
    #         existing_references = rec.move_ids_without_package.mapped('so_reference.id')
    #
    #         for move_line in rec.move_ids_without_package:
    #             if move_line.so_reference and existing_references.count(move_line.so_reference.id) > 1:
    #                 raise UserError(_('The SO "%s" has already been processed.') % move_line.so_reference.display_name)


class StockMoveInherit(models.Model):
    _inherit = 'stock.move'

    collection_button_flag = fields.Boolean(default=False, compute='_get_collection_button_flag')
    btn_active = fields.Boolean(default=True)
    default_so_delivery_lots=fields.Many2many('stock.lot',compute="compute_so_delivery_lot")

    def _get_collection_button_flag(self):
        for rec in self:
            inv = self.env['account.move'].search([('so_number', '=', rec.so_reference.id),('state','in',['draft', 'posted'])])
            if rec.so_reference.invoice_count > 0:
                rec.collection_button_flag = True
                if inv.payment_state == 'paid':
                    self.btn_active = False

            else:
                rec.collection_button_flag = False

    def collection_btn(self):
        inv = self.env['account.move'].search([('so_number', '=', self.so_reference.id),('state','in',['draft', 'posted'])])
        if inv.payment_state == 'paid':
            pass
        else:
            payment = sum([x.amount for x in self.env['account.payment'].search(
                [('service_order_id', '=', self.so_reference.id), ('is_reconciled', '=', True)])])
            context = {
                'default_service_order_id': self.so_reference.id,
                'default_ref': self.so_reference.order_no,
                'default_partner_id': self.so_reference.retail.id,
                'default_amount': inv.amount_total - payment,
                'default_collection_for_delivery': True,
                'default_branch_id': self.so_reference.branch_name.id
            }
            return {
                'name': 'Collection Payment',
                'type': 'ir.actions.act_window',
                'res_model': 'advance.payment.wizard',
                'view_mode': 'form',
                'context': context,
                'target': 'new',
                'domain': [],
            }

    @api.depends('imei_no')
    def compute_so_delivery_lot(self):
        for rec in self:
            lot_ids = self.env['stock.lot'].sudo().search([('name', '=', rec.imei_no),('ref','not ilike','defective%')]).ids if rec.imei_no else []
            rec.default_so_delivery_lots=lot_ids