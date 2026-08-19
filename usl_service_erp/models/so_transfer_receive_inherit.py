GLOBAL_REPAIR_STATUS_NAME = None
from email.policy import default

from odoo import api, fields, models, _
from datetime import date
from odoo.exceptions import UserError, ValidationError
from collections import defaultdict


class StockPickingOperation(models.Model):
    _inherit = "stock.picking"
    _order = 'name desc'
    serial = fields.Char(string='Order No', required=True, copy=False, readonly=True,
                         default=lambda self: _('New'))
    is_service_order_show = fields.Boolean(string="Service Order Show", default= True)

    service_order_id = fields.Many2many('field.service', 'service_id', string="Service Order", ondelete='cascade', domain="[('repair_status1.is_transfer', '=', True),('branch_name', '=', branch_id)]")
    transfer_to_branch = fields.Many2one('res.branch', string="To Branch", Tracking=True)
    contact_person = fields.Many2one('res.partner', Tracking=True)
    custom_operation_receive = fields.Boolean(default=False)
    custom_operation_transfer = fields.Boolean(default=False)
    smrt_btn_receive = fields.Boolean(default=False)
    smrt_btn_transfer = fields.Boolean(default=False)
    service_order_ref = fields.Char(string="Service Order Ref", related="service_order_id.order_no", store=True, index=True)
    picking_type_id = fields.Many2one(
        'stock.picking.type', 'Operation Type',
        readonly=False,

        default=lambda self: self._set_operation_type_id(),
        states={'draft': [('readonly', False)]})
    received = fields.Boolean(related='service_order_id.receive_customer', string="received status")
    branch_id = fields.Many2one('res.branch', default=lambda self: self._get_branch(), domain=lambda self: self._get_branch_domain())
    dest_type = fields.Selection([
        ('branch', 'Branch'),
        ('department', 'Department')

    ], string="Destination Type")

    destination_type = fields.Many2one('repair.status', "Destination Type",default=lambda self: self._get_destination_type(), domain=lambda self: self._get_destination_type_domain())
    dept = fields.Many2one('field.service.department', string='Department', tracking=True)
    picking_created_user = fields.Many2one('res.users', string='Contact Person', default=lambda self: self.env.user.id)
    # picking_created_user = fields.Many2one('res.users', string='Branch')
    receive_approve = fields.Boolean(compute='_transfer_receive_approve', string='approve', default=False)
    transfer_confirmation_approval = fields.Boolean(compute='_transfer_confirmation_approval', string='confirm',
                                                    default=False)
    remarks = fields.Html(string="Remarks")

    is_dept_show = fields.Boolean(compute="_set_is_dept_show")

    qa_transfer = fields.Boolean(default=False)
    qa_transfer_validate = fields.Boolean(default=False, compute='qa_transfer_validation')

    int_dept_transfer_flag = fields.Boolean(default=False)
    int_dept_transfer_validate = fields.Boolean(default=False, compute='qa_transfer_validation')

    qa_return_transfer_flag = fields.Boolean(default=False)
    qa_delivery_transfer_flag = fields.Boolean(default=False)

    active_picking = fields.Boolean(default=False)
    item_consumption_ids = fields.One2many(comodel_name='so.transfer.consumption.line', inverse_name='picking_id',
                                           string='Item Consumption')
    addons_ids = fields.One2many('additional.items.transfer', 'picking_id', "Addons")
    item_consumption_transfer = fields.Boolean(default=False)
    diagnosis_id = fields.Many2one('diagnosis.repair')
    is_cancel_diagnosis_transfer = fields.Boolean()
    part_line_id = fields.Many2one('add.part')
    is_from_add_part_line = fields.Boolean()
    diagnosis_line_id = fields.Many2one('diagnosis.repair.lines')
    special_notes_ids = fields.One2many('special.items.transfer', 'picking_id', "Addons")

    @api.onchange('branch_id','company_id','operating_unit_dest_id','transfer_to_branch','service_order_id')
    def _get_stock_type(self):
        for rec in self:
            if rec.custom_operation_transfer:
                warehouse_data = self.env['stock.warehouse'].search([('branch_id', '=', self.branch_id.id),('company_id', '=', self.env.user.company_id.id), ('is_returnable_warehouse', '=', True)], limit=1)
                self.stock_type_id = warehouse_data.stock_type.id




    @api.onchange('operating_unit_id','branch_id')
    def _get_service_orders(self):
        so_ids = []
        if self.branch_id and self.operating_unit_id:
            transferable = self.env['repair.status'].search([('is_transfer','=',True)])
            so_ids = self.env['field.service'].search(
                [('departments', '=', self.operating_unit_id.id),('branch_name','=',self.branch_id.id),('receive_customer','=',True),('repair_status1','in',transferable.ids)]).ids

        return {'domain': {'service_order_id': [('id', 'in', so_ids)]}}

    def _get_branch_domain(self):
        if self.env.user.id:
            user_branches = self.env.user.branch_ids
            return [('id', 'in', user_branches.ids)]
    def _get_branch(self):
        if self.env.user.id:
            user_branch = self.env.user.branch_id
            if user_branch:
                return user_branch.id
            else:
                return False

    def qa_transfer_validation(self):
        for rec in self:
            # if rec.service_order_id.so_temp_block == True and rec.int_dept_transfer_flag==True and self.env.user.has_group('usl_service_erp.group_QA_manager'):
            if rec.int_dept_transfer_flag == True and self.env.user.has_group(
                    'usl_service_erp.group_QA_manager'):
                rec.qa_transfer_validate = True
                rec.int_dept_transfer_validate = True
            else:
                rec.qa_transfer_validate = False
                rec.int_dept_transfer_validate = False

    @api.depends('destination_type')
    def _set_is_dept_show(self):
        if self.destination_type:
            if 'department'.upper() in self.destination_type.transection_type.name.upper():
                self.is_dept_show = True
            else:
                self.is_dept_show = False
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', self.branch_id.id),
                ('company_id', '=', self.env.company.id), ('is_returnable_warehouse', '=', True),('is_engineering_warehouse', '=', False)
            ], limit=1)
            picking_type = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', warehouse_data.id),
                 ('code', '=', 'internal')], limit=1)
            self.picking_type_id = picking_type.id
        else:
            self.is_dept_show = False

    # def get_branch(self):
    #     user = self.env['res.users'].search([('partner_id', '=', self.partner_id.id)])
    #     self.picking_created_user_branch = user.id

    def _get_destination_type_domain(self):
        # qc_trnafer_list = ['Transfer To QC', 'Transfer From QC (QA Return)', 'Transfer To Delivery']
        # if 'default_int_dept_transfer_flag' in self.env.context.keys() and self.env.context.get(
        #         'default_int_dept_transfer_flag') == True:
        #     get_transfer_transection_type = self.env['transection.type'].sudo().search(
        #         [('name', 'in', qc_trnafer_list)])
        # else:
        #     get_transfer_transection_type = self.env['transection.type'].sudo().search(
        #         [('name', 'ilike', 'transfer%'), ('name', 'not in', qc_trnafer_list)])
        # get_repair_status = self.env['repair.status'].sudo().search(
        #     [('transection_type', 'in', get_transfer_transection_type.ids)])
        repair_status_name = self.env.context.get('default_destination_repair_status')
        if repair_status_name:
            record = self.env['repair.status'].sudo().search([
                ('repair_status', '=', repair_status_name)
            ], limit=1)
            if record:
                return record.id
        get_repair_status = self.env['repair.status'].sudo().search([
            ('repair_status','in',('Transfer To Branch','Transfer To Department','Transfer To Delivery Department','Transfer To QC Department'))])

        return [('id', 'in', get_repair_status.ids)]

    def _get_destination_type(self):
        """Return the default destination type based on context"""
        global GLOBAL_REPAIR_STATUS_NAME  # 🔸 declare it global to modify
        repair_status_name = self.env.context.get('default_destination_repair_status')
        GLOBAL_REPAIR_STATUS_NAME = repair_status_name
        if repair_status_name:
            record = self.env['repair.status'].sudo().search([
                ('repair_status', '=', repair_status_name)
            ], limit=1)
            if record:
                return record.id  # ✅ Return ID here
        return False

    def _transfer_confirmation_approval(self):
        for rec in self:
            if rec.is_cancel_diagnosis_transfer:
                rec.transfer_confirmation_approval = True
            elif rec.qa_return_transfer_flag:
                rec.transfer_confirmation_approval = True
            else:
                x = self.env['transfer.confirm.approval.config'].search(
                    [('user_branch', '=', rec.branch_id.id), ('user_name', '=', self.env.user.id)])
                if self.env.user.id in x.user_name.ids:
                    rec.transfer_confirmation_approval = True
                else:
                    rec.transfer_confirmation_approval = False

    @api.depends('partner_id', 'transfer_to_branch', 'operating_unit_dest_id')
    def _transfer_receive_approve(self):
        current_user = self.env.user
        for picking in self:
            approve = False

            # ✅ Condition 1: partner_id exists → only for that partner's linked user
            if picking.partner_id and picking.partner_id.user_ids:
                if current_user in picking.partner_id.user_ids:
                    approve = True

            # ✅ Condition 2: otherwise, check approval config for logged-in user
            elif picking.transfer_to_branch and picking.operating_unit_dest_id:
                configs = self.env['receive.approval.config'].search([
                    ('user_branch', '=', picking.transfer_to_branch.id),
                    ('active', '=', True)
                ])
                for config in configs:
                    if current_user in config.user_name:
                        if picking.operating_unit_dest_id in current_user.operating_unit_ids:
                            approve = True
                            break

            picking.receive_approve = approve

    # def _transfer_receive_approve(self):
    #     for rec in self:
    #         if rec.partner_id.id == self.env.user.partner_id.id:
    #             rec.receive_approve = True
    #         else:
    #             rec.receive_approve = False



            # rec.receive_approve = False
            # # user = self.env['res.users'].search([('partner_id', '=', rec.partner_id.id)])
            # x = self.env['receive.approval.config'].search(
            #     [('user_branch', '=', rec.transfer_to_branch.id), ('user_name', '=', self.env.user.id)])
            # if self.env.user.id in x.user_name.ids:
            #     # this condition is checked for operating unit and the login user and contact person are same
            #     if rec.operating_unit_dest_id.id in (
            #             self.env.user.operating_unit_ids + self.env.user.default_operating_unit_id).ids and rec.partner_id.id == self.env.user.partner_id.id:
            #         if rec.state == 'done':
            #             rec.receive_approve = False
            #         else:
            #             rec.receive_approve = True
            #     else:
            #         rec.receive_approve = False
            # else:
            #     if self.env.user.has_group('usl_service_erp.group_QA_manager'):
            #         if rec.int_dept_transfer_flag == True:
            #             rec.receive_approve = True
            #         if rec.qa_return_transfer_flag == True:
            #             rec.receive_approve = True
            #         if rec.qa_delivery_transfer_flag == True:
            #             rec.receive_approve = True
            #         else:
            #             rec.receive_approve = False



    # @api.onchange('dest_type')
    # def _onchange_dest_type(self):
    #     domain = []
    #     if self.dest_type == 'branch':
    #         self.transfer_to_branch = False
    #         branch = self.env['res.branch'].sudo().search(
    #             [('id', '!=', self.env.user.branch_id.id)])
    #         a = [('id', 'in', branch.ids)]
    #         domain = {'transfer_to_branch': a}
    #     elif self.dest_type == 'department':
    #         branch = self.env['res.branch'].sudo().search([])
    #         a = [('id', 'in', branch.ids)]
    #         self.transfer_to_branch = self.env.user.branch_id.id
    #         self.dept = self.service_order_id.departments.id
    #         domain = {'transfer_to_branch': a}
    #     return {'domain': domain}

    # @api.onchange('location_id', 'location_dest_id')
    # def _onchange_locations(self):
    #     (self.move_ids | self.move_ids_without_package).update({
    #         "location_id": self.location_id,
    #         "location_dest_id": self.location_dest_id
    #     })

    @api.onchange('destination_type')
    def _onchange_destination_type(self):
        domain = []
        if self.destination_type:
            if 'branch'.upper() in self.destination_type.transection_type.name.upper():
                self.dest_type = 'branch'
                self.transfer_to_branch = False
                branch = self.env['res.branch'].sudo().search(
                    [('id', '!=', self.env.user.branch_id.id)])
                a = [('id', 'in', branch.ids)]
                domain = {'transfer_to_branch': a}
            elif 'department'.upper() in self.destination_type.transection_type.name.upper():
                self.dest_type = 'department'
                branch = self.env['res.branch'].sudo().search([])
                a = [('id', 'in', branch.ids)]
                self.transfer_to_branch = self.env.user.branch_id.id
                self.dept = self.service_order_id.departments.id
                domain = {'transfer_to_branch': a}
            elif 'qc'.upper() in self.destination_type.transection_type.name.upper() or 'delivery'.upper() in self.destination_type.transection_type.name.upper():
                self.transfer_to_branch = self.env.user.branch_id.id
                self.dept = self.service_order_id.departments.id

            # if self.env.user:
            #     branch_ids = self.env.user.branch_ids
            #     returnable_warehouses = self.env['stock.warehouse'].search([('branch_id', 'in', branch_ids.ids),('is_returnable_warehouse','=',True)])
            #     picking_type_ids = self.env['stock.picking.type'].search([('warehouse_id', 'in', returnable_warehouses.ids), ('sequence_code', '=', 'INT')])
            #     domain.update({'picking_type_id': [('id', 'in', picking_type_ids.ids)]})

            return {'domain': domain}

    def _action_done(self):
        res = super(StockPickingOperation, self)._action_done()

        for rec in self.service_order_id:
            if self.picking_type_id.code == 'internal' and self.custom_operation_transfer == True:
                if self.branch_id != self.transfer_to_branch:
                    rec.so_transfer = True
                    rec.current_branch = self.transfer_to_branch.id
                    rec.branch_name = self.transfer_to_branch.id
                    rec.item_receive_status = "Transfered"
            elif self.picking_type_id.code == 'incoming' and self.custom_operation_receive == True:
                rec.receive_customer = True
                rec.item_receive_branch = self.branch_id.id
                rec.product_receive_date = self.scheduled_date
                rec.item_receive_status = "Received"
        return res

    @api.model
    def default_get(self, fields_list):
        """Populate lines when record is created with multiple service_order_ids in context."""
        res = super().default_get(fields_list)
        service_order_ids = self.env.context.get('default_service_order_id')
        if service_order_ids:
            # if single id is passed as int, convert to list for safety
            if isinstance(service_order_ids, int):
                service_order_ids = [service_order_ids]
            service_orders = self.env['field.service'].browse(service_order_ids)
            res.update(self._prepare_lines_from_services(service_orders))
        return res

    @api.onchange('service_order_id')
    def onchange_service_order(self):
        if self.service_order_id:
            conflict_messages = []
            get_so_in_undone_picking=self.env['stock.picking'].sudo().search([
                ('service_order_id', 'in', [self.service_order_id[-1].ids[0]]),
                ('state', 'not in', ['done', 'cancel']),
                ('id', '!=', self.ids[0] if self.ids else False),
                ('is_so_item_unconsumed', '!=', True),
                '|', '|', '|', '|', '|',
                ('custom_operation_transfer', '=', True),
                ('qa_transfer', '=', True),
                ('custom_operation_receive', '=', True),
                ('qa_return_transfer_flag', '=', True),
                ('qa_delivery_transfer_flag', '=', True),
                ('is_cancel_diagnosis_transfer', '=', True),
            ], limit=1)

            get_so_in_undone_picking_move = self.env['stock.move'].sudo().search([
                ('so_reference', 'in', [self.service_order_id[-1].ids[0]]),
                ('state', 'not in', ['done', 'cancel']),
                ('picking_id', '!=', self.ids[0] if self.ids else False),
                ('picking_id.is_so_item_unconsumed', '!=', True),
                '|', '|', '|', '|', '|',
                ('picking_id.custom_operation_transfer', '=', True),
                ('picking_id.qa_transfer', '=', True),
                ('picking_id.custom_operation_receive', '=', True),
                ('picking_id.qa_return_transfer_flag', '=', True),
                ('picking_id.qa_delivery_transfer_flag', '=', True),
                ('picking_id.is_cancel_diagnosis_transfer', '=', True),
            ], limit=1)
            if get_so_in_undone_picking:
                conflict_messages.append(_("{} service order already assign in transection: {}".format(self.service_order_id[-1].order_no,get_so_in_undone_picking.name)))
                remaining_so_ids = self.service_order_id.filtered(lambda x: x.ids[0] not in self.service_order_id[-1].ids).ids
                return {
                    'value': {
                        'service_order_id': [(6, 0, remaining_so_ids)] if remaining_so_ids else False,
                    },
                    'warning': {
                        'title': _('Validation Error'),
                        'message': '\n'.join(conflict_messages)
                    }
                }
            if get_so_in_undone_picking_move:
                conflict_messages.append(
                    _("{} service order already assign in transection: {}".format(self.service_order_id[-1].order_no,
                                                                                  get_so_in_undone_picking_move.picking_id.name)))
                remaining_so_ids = self.service_order_id.filtered(
                    lambda x: x.ids[0] not in self.service_order_id[-1].ids).ids
                return {
                    'value': {
                        'service_order_id': [(6, 0, remaining_so_ids)] if remaining_so_ids else False,
                    },
                    'warning': {
                        'title': _('Validation Error'),
                        'message': '\n'.join(conflict_messages)
                    }
                }


                # self.service_order_id=[(3,self.service_order_id[-1].ids[0])]
                # raise ValidationError(_("{} service order already assign in transection: {}".format(self.service_order_id[-1].order_no,get_so_in_undone_picking.name)))
            values = self._prepare_lines_from_services(self.service_order_id)
            self.addons_ids = values.get('addons_ids', [(5, 0, 0)])
            self.item_consumption_ids = values.get('item_consumption_ids', [(5, 0, 0)])
            self.move_ids_without_package = values.get('move_ids_without_package', [(5, 0, 0)])
            self.special_notes_ids = values.get('special_notes_ids', [(5, 0, 0)])
        else:
            self.move_ids_without_package = [(5, 0, 0)]
            self.item_consumption_ids = [(5, 0, 0)]
            self.addons_ids = [(5, 0, 0)]
            self.special_notes_ids = [(5, 0, 0)]

    # @api.onchange('service_order_id')
    # def onchange_service_order(self):
    #     if self.service_order_id:
    #         # Check each service order for conflicts in other transactions
    #         conflict_so_ids = []
    #         conflict_messages = []
    #         for so in self.service_order_id:
    #             get_so_in_undone_picking = self.env['stock.picking'].sudo().search(
    #                 [('service_order_id', 'in', [so.ids[0]]),
    #                  ('state', 'not in', ['done', 'cancel']),
    #                  ('id', '!=', self.ids[0] if self.ids else False)], limit=1)
    #             if get_so_in_undone_picking:
    #                 conflict_so_ids.append(so.id)
    #                 conflict_messages.append(_("Service order {} already assigned in transaction: {}").format(so.order_no, get_so_in_undone_picking.name))
    #
    #         # If there are conflicts, remove only those and show warning
    #         if conflict_so_ids:
    #             # Remove conflicting service orders from the field
    #             remaining_so_ids = self.service_order_id.filtered(lambda x: x.id not in conflict_so_ids).ids
    #             return {
    #                 'value': {
    #                     'service_order_id': [(6, 0, remaining_so_ids)] if remaining_so_ids else False,
    #                 },
    #                 'warning': {
    #                     'title': _('Validation Error'),
    #                     'message': '\n'.join(conflict_messages)
    #                 }
    #             }
    #
    #         # If no conflicts, proceed with normal processing
    #         values = self._prepare_lines_from_services(self.service_order_id)
    #         return {
    #             'value': {
    #                 'addons_ids': values.get('addons_ids', [(5, 0, 0)]),
    #                 'item_consumption_ids': values.get('item_consumption_ids', [(5, 0, 0)]),
    #                 'move_ids_without_package': values.get('move_ids_without_package', [(5, 0, 0)]),
    #                 'special_notes_ids': values.get('special_notes_ids', [(5, 0, 0)])
    #             }
    #         }
    #     else:
    #         return {
    #             'value': {
    #                 'move_ids_without_package': [(5, 0, 0)],
    #                 'item_consumption_ids': [(5, 0, 0)],
    #                 'addons_ids': [(5, 0, 0)],
    #                 'special_notes_ids': [(5, 0, 0)]
    #             }
    #         }

    def _prepare_lines_from_services(self, service_orders):
        """Accept multiple service_order records, return combined lines."""
        user = self.env.user
        move_lines = [(5, 0, 0)]
        consumption_lines = [(5, 0, 0)]
        addons_lines = [(5, 0, 0)]
        special_notes_ids = [(5, 0, 0)]

        # Loop over all service orders
        for service_order in service_orders:
            # Product lines: find all 'field.service' records with same order_no
            field_services = self.env['field.service'].search([('order_no', '=', service_order.order_no)])
            # Create a unique procurement group for this service order
            # group = self.env['procurement.group'].create({
            #     'name': service_order.order_no,
            # })
            for rec in field_services:
                lot = self.env['stock.lot'].search([
                    ('name', '=', rec.imei_no),
                    ('product_id', '=', rec.product_id.id),
                    ('ref', '!=', 'defective serial no')
                ], limit=1)
                move_lines.append((0, 0, {
                    'product_id': rec.product_id.id,
                    'product_flag': 'so_product',
                    'description_picking': rec.product_id.product_tmpl_id.name,
                    'name': rec.product_id.product_tmpl_id.name,
                    'order_ref': rec.customer_id.id,
                    'product_uom': rec.product_id.product_tmpl_id.uom_id.id,
                    'location_id': self.location_id.id if self.id else False,
                    'location_dest_id': self.location_dest_id.id if self.id else False,
                    'serial_no': rec.imei_no,
                    'branch_id': user.branch_id.id,
                    'order_id': rec.id,
                    'product_uom_qty': 1,
                    'company_id': user.company_id.id,
                    'state': 'draft',
                    'package_level_id': False,
                    'picking_type_entire_packs': False,
                    #  THIS PREVENTS MERGE
                    'move_ref': rec.order_no,
                    # 'group_id': group.id,
                    'lot_ids': [(6, 0, lot.ids)] if lot else False,
                }))

            # Consumption lines for this service_order
            consumed = self.env['so.item.consumption'].sudo().search([('so_id', '=', service_order.order_no),('consumed_status', 'in',('consumed','reconsumed', 'in_approval'))])
            for consumed in consumed:
                consumption_lines.append((0, 0, {
                    'so_id': consumed.so_id.id,
                    'diagnosis_consume_line_id': consumed.id,
                    'consumption_id': consumed.consumed_picking_id.id,
                    'part_id': consumed.product_id.id,
                    'stock_type': consumed.stock_type,
                    'location_id': consumed.location_id.id,
                    'consume_quantity': consumed.consume_quantity,
                    'lot_ids': consumed.allocated_lot.ids,
                    'consumed_status': consumed.consumed_status,
                }))

            # Addons lines for this service_order
            addons = self.env['additional.items'].sudo().search([('order_id', '=', service_order.ids[0])])
            for addons in addons:
                addons_lines.append((0, 0, {
                    'order_id': addons.order_id.id,
                    'item_id': addons.item_id.id,
                    'qty': addons.qty,
                    'remarks': addons.remarks,
                }))

            # Special Note for this service_order
            notes = self.env['special.notes'].sudo().search([('order_id', '=', service_order.ids[0])])
            for notes in notes:
                special_notes_ids.append((0, 0, {
                    'order_id': notes.order_id.id,
                    'wui': notes.wui,
                    'wup': notes.wup,
                    'bui': notes.bui,
                    'bup': notes.bup,
                }))

        return {
            'move_ids_without_package': move_lines,
            'item_consumption_ids': consumption_lines,
            'addons_ids': addons_lines,
            'special_notes_ids': special_notes_ids,
        }

    # ***********changing location_dest_id depends on transfer_to_branch************
    @api.onchange("transfer_to_branch")
    def onchange_transfer_to_branch(self):
        if self.transfer_to_branch:
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', self.transfer_to_branch.id),
                ('company_id', '=', self.company_id.id), ('is_returnable_warehouse', '=', True),('is_engineering_warehouse','=',False)
            ], limit=1)
            self.location_dest_id = warehouse_data.lot_stock_id.id

    @api.onchange('location_id', 'location_dest_id')
    def _onchange_locations(self):
        res = {}
        # Add your custom logic first
        if self.service_order_id and self.location_dest_id and ( self.custom_operation_transfer or self.qa_transfer or self.is_cancel_diagnosis_transfer or self.qa_return_transfer_flag):
            dest_warehouse = self.env['stock.warehouse'].search([('lot_stock_id', '=', self.location_dest_id.id)], limit=1)
            if dest_warehouse:
                users = self.env['res.users'].search([('allowed_warehouse_ids', 'in', dest_warehouse.ids)])
                res['domain'] = {'partner_id': [('id', 'in', users.partner_id.ids)]}
        return res

    # @api.onchange('location_id', 'location_dest_id')
    # def _onchange_locations(self):
    #     for rec in self:
    #         if rec.service_order_id:
    #             if rec.custom_operation_transfer or rec.qa_transfer or rec.is_cancel_diagnosis_transfer or rec.qa_return_transfer_flag:
    #                 if rec.location_dest_id:
    #                     dest_warehouse_id = self.env['stock.warehouse'].search([('lot_stock_id', '=', rec.location_dest_id.id)])
    #                     user_ids = self.env['res.users'].search([('allowed_warehouse_ids', 'in', dest_warehouse_id.ids)])
    #                     return {'domain': {'partner_id': [('id', 'in', user_ids.partner_id.ids)]}}
    #         else:
    #             return super(StockPickingOperation, self)._onchange_locations()

    @api.onchange("partner_id")
    def onchange_partner(self):
        if self.picking_type_id.code == 'internal' and self.custom_operation_transfer == True:
            user = self.env['res.users'].search([('partner_id', '=', self.partner_id.id)])
            warehouse_data = self.env['stock.warehouse'].search([
                ('branch_id', '=', self.transfer_to_branch.id),
                ('company_id', '=', user.company_id.id),('is_engineering_warehouse','=',False)
            ], limit=1)
            self.picking_created_user = user.id
            picking_type = self.env['stock.picking.type'].search(
                [('warehouse_id', '=', warehouse_data.id),
                 ('code', '=', 'incoming')], limit=1).default_location_dest_id
            # self.location_dest_id = picking_type

    @api.model
    def create(self, vals):
        if 'dest_type' in vals.keys() and vals.get('dest_type') == 'branch' and 'item_consumption_ids' in vals.keys():
            for consumption in vals['item_consumption_ids']:
                if not consumption[2].get('dest_location_id'):
                    raise ValidationError("Destination location for consumed items cannot be empty while Branch Transfer!")
        if 'dest_type' in vals.keys() and vals.get('dest_type') == 'department':
            print(vals.get('dest_type'))
            if self.transfer_to_branch.id != self.branch_id.id:
                raise ValidationError("You cannot perform this action. Please select a same branch for the transfer!")
            # if self.operating_unit_id.id == self.operating_unit_dest_id.id:
            #      raise ValidationError( "You cannot perform this action. Transfer within the same Department is not allowed!")
        res = super(StockPickingOperation, self).create(vals)
        if vals.get('serial', _('New')) == _('New'):
            if res.picking_type_id.code == 'incoming' and res.custom_operation_receive == True:
                val = self.env['ir.sequence'].next_by_code('so.receive') or _('New')
                res.name = val
            if res.picking_type_id.code == 'internal' and res.int_dept_transfer_flag == True:
                val = self.env['ir.sequence'].next_by_code('so.transfer') or _('New')
                res.name = val
                res.service_order_id.so_temp_block = True

            elif res.picking_type_id.code == 'internal' and res.custom_operation_transfer == True:
                val = self.env['ir.sequence'].next_by_code('so.transfer') or _('New')
                user = self.env['res.users'].search([('partner_id', '=', res.partner_id.id)])
                res.picking_created_user = user.id
                res.name = val


                # Remove Approval System

                # config_ids = self.env['transfer.confirm.approval.config'].search(
                #     [('user_branch', '=', self.env.user.branch_id.id),
                #      ('user_name', '=', self.env.user.id),
                #      ('active', '=', True)])
                # if config_ids:
                #     pass
                # else:
                #     self.env['transfer.confirm.approval.config'].create(
                #         {'user_branch': self.env.user.branch_id.id,
                #          'user_name': self.env.user,
                #          'active': True})

        # # field service monitoring data start
        for rec in res:
        #     if rec.service_order_id:
        #         monitoring_data = rec.env['field.service.monitoring.data'].search(
        #             [('so_number', '=', rec.service_order_id.id)])
        #
            if rec.non_serial_delivery == True:
                parent_picking = self.env['stock.picking'].search([
                    ('name', '=', rec.origin)
                ])
                if parent_picking.non_serial_custom:
                    # Calculate total return quantity for all products
                    all_returns = self.env['stock.picking'].search([
                        ('origin', 'ilike', 'Return of %{}'.format(parent_picking.name))
                    ])
                    total_return_qty = sum(all_returns.mapped('move_ids_without_package.quantity'))

                    # Calculate total delivered quantity for all products
                    all_deliveries = self.env['stock.picking'].search([('origin', '=', parent_picking.name)])
                    total_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package.quantity'))
                    present_delivery_total = sum(all_deliveries.mapped('move_ids_without_package.product_uom_qty'))

                    # Calculate total sales return quantity for all products
                    all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', parent_picking.id)])
                    total_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids.done'))

                    # Calculate original quantity from the parent picking
                    original_qty = sum(parent_picking.move_ids_without_package.mapped('quantity'))

                    # Total quantity and remaining quantity
                    total_qty = total_return_qty + total_deliveries_qty + total_sales_return_qty
                    remaining_qty = original_qty - total_qty

                    # Mark as delivery if there are any deliveries
                    if present_delivery_total > 0:
                        rec.is_delivery = True
                    # product_warranty_qty = {
                    #     move.product_id: move.total_warranty_stock_qty
                    #     for move in parent_picking.move_ids_without_package
                    # }

                    move_ids = rec.move_ids_without_package
                    # Initialize a variable to hold total available quantity
                    total_available_qty = 0
                    requested_qty = 0
                    product_warranty_qty = defaultdict(float)


                    # Iterate over each move to calculate available quantity
                    for move in move_ids:
                        # Search for quants based on the product and delivery location of the move
                        quants = self.env['stock.quant'].sudo().search([
                            ('product_id', '=', move.product_id.id),
                            ('location_id', '=', move.location_id.id)
                        ])

                        # Calculate available quantity for this move and sum it up
                        total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)

                        # product_warranty_qty = {
                        #     move.product_id: total_available_qty
                        # #     for move in parent_picking.move_ids_without_package
                        # }
                        product_warranty_qty[move.product_id] = total_available_qty  # Ensure it accumulates, not overwrites

                    # Aggregate the total requested quantity by product
                    requested_qty_by_product = defaultdict(float)
                    for move in rec.move_ids_without_package:
                        requested_qty_by_product[move.product_id] = move.product_uom_qty

                    # Track products with insufficient stock
                    insufficient_stock_products = []

                    # Validate each product's total requested quantity against available stock
                    for product, requested_qty in requested_qty_by_product.items():
                        product_warranty_stock = product_warranty_qty.get(product, 0)  # Default to 0 if not found

                        # Check if the requested quantity exceeds the available stock
                        if requested_qty > product_warranty_stock:
                            insufficient_stock_products.append(
                                (product.display_name, product_warranty_stock, requested_qty)
                            )
                        if requested_qty > remaining_qty:
                            raise UserError(_('You cannot deliver more than the received or remaining quantity.If you want, please add a quantity less than or equal to your stock:\n'
                                '"%s" Remaining quantity:- "%s"  Requested quantity:- "%s"' %
                                (product.display_name, remaining_qty, requested_qty)
                            ))
                    # Raise an error if any product has insufficient stock
                    if insufficient_stock_products:
                        error_message = "The following products have insufficient stock.Cannot deliver more than your stock.If you want, Please Add Qty less than or equal to your stock:\n"
                        error_message += "\n".join(
                            f"- {name}: Available = {available}, Delivered = {requested}"
                            for name, available, requested in insufficient_stock_products
                        )
                        raise UserError(_(error_message))

                    # for product, requested_qty in requested_qty_by_product.items():
                    #     product_warranty_stock = product_warranty_qty.get(product, 0)
                    #     if requested_qty > remaining_qty:
                    #         raise UserError(_('You cannot Delivery more than the received or remaining quantity. If you want, Please Add Qty less than or equal to your stock:\n'
                    #                           '"%s".\n''Maximum returnable quantity: %s' % (product.display_name, total_qty)
                    #                           ))
                    elif requested_qty == remaining_qty :
                        parent_picking.nspr_delivery_tag = True
                    elif requested_qty < remaining_qty :
                        parent_picking.nspr_partially_tag = True
        #
        #             # # Group the total warranty stock quantity by product
        #             # product_warranty_qty = {
        #             #     move.product_id: move.total_warranty_stock_qty
        #             #     for move in parent_picking.move_ids_without_package
        #             # }
        #             #
        #             # # Track if all products have enough stock
        #             # insufficient_stock_products = []
        #             #
        #             # # Validate each product line in the move_ids_without_package
        #             # for move in rec.move_ids_without_package:
        #             #     product = move.product_id
        #             #
        #             #     # Get available warranty stock for the product, default to 0 if not found
        #             #     product_warranty_stock = product_warranty_qty.get(product, 0)
        #             #
        #             #     # Check if the requested quantity is available
        #             #     if move.product_uom_qty > product_warranty_stock:
        #             #         insufficient_stock_products.append(
        #             #             (product.display_name, product_warranty_stock, move.product_uom_qty)
        #             #         )
        #             #
        #             # # If any product has insufficient stock, raise an error with detailed info
        #             # if insufficient_stock_products:
        #             #     error_message = "The following products have insufficient stock:\n"
        #             #     for product_name, available_qty, requested_qty in insufficient_stock_products:
        #             #         error_message += f"- {product_name}: Available = {available_qty}, Requested = {requested_qty}\n"
        #             #     raise UserError(_(error_message))
        #
        #             # If all products are valid, set the delivery tag if remaining quantity matches
        #             # if all(move.product_uom_qty == remaining_qty for move in rec.move_ids_without_package):
        #             #     parent_picking.nspr_delivery_tag = True
        #
        #
        #
        #         # if parent_picking.non_serial_custom:
        #         #     all_returns = self.env['stock.picking'].search(
        #         #         [('origin', 'ilike', 'Return of %{}'.format(parent_picking.name))])
        #         #     total_return_qty = sum(all_returns.mapped('move_ids_without_package.quantity'))
        #         #     all_deliveries = self.env['stock.picking'].search([('origin', '=', parent_picking.name)])
        #         #     total_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package.quantity'))
        #         #     present_delivey_total = sum(all_deliveries.mapped('move_ids_without_package.product_uom_qty'))
        #         #     all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', parent_picking.id)])
        #         #     total_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids.done'))
        #         #     original_qty = sum(parent_picking.move_ids_without_package.mapped('quantity'))
        #         #
        #         #     total_qty = total_return_qty + total_deliveries_qty + total_sales_return_qty
        #         #     remaining_qty = original_qty-total_qty
        #         #     if present_delivey_total > 0:
        #         #         rec.is_delivery = True
        #         #
        #         #     for move in rec.move_ids_without_package:
        #         #         if move.product_uom_qty > remaining_qty:
        #         #             raise UserError(_('Cannot deliver more than what was received.'))
        #         #         elif move.product_uom_qty == remaining_qty:
        #         #             parent_picking.nspr_delivery_tag = True
        #
        #
        #
        #         if monitoring_data:
        #             if rec.custom_operation_transfer:
        #                 monitoring_data.rbt_no = rec.name
        #                 monitoring_data.dest_type = rec.dest_type
        #                 monitoring_data.dept = rec.dept
        #                 monitoring_data.tbr_by = rec.env.user.id
        #                 monitoring_data.transfer_to_branch = rec.transfer_to_branch
        #                 monitoring_data.rbt_date = rec.create_date
        #                 monitoring_data.branch_transfer_delay = (
        #                                                                 rec.create_date - monitoring_data.product_receive_date).days or 0
        #
        #             if rec.custom_operation_receive:
        #                 monitoring_data.rbt_no = rec.name
        #                 monitoring_data.tbr_by = rec.env.user.id
        #                 monitoring_data.assign_date = rec.create_date
        #
        # # field service monitoring data End
        return res

    def action_transfer_order_receive_operation(self):
        form_id = self.env.ref('usl_service_erp.view_picking_form_field_service_transfer_order_receive').id,
        tree_id = self.env.ref('usl_service_erp.view_picking_tree_field_service_transfer_order_receive').id,
        user = self.env['res.users'].browse(self._context.get('uid'))
        return {
            'type': 'ir.actions.act_window',
            'name': _('Transfered Orders Receive'),
            'view_mode': 'list,form',
            'res_model': 'stock.picking',
            'domain': [('transfer_to_branch', '=', user.branch_id.id), ('state', '=', 'assigned')],
            'views': [(tree_id, 'list'), (form_id, 'form')],
            'target': 'current',
        }

    def _notify_users(self):
        # user = self.env['res.users'].search([('partner_id', '=', self.partner_id.id)], limit=1)
        self.env['custom.notification'].create_notification(
            # user_ids=user.ids,
            branch_id=self.env.user.branch_id.id,
            message=f"{self.name} has been submitted for your approval.",
            res_model='stock.picking',
            res_id=self.id
        )

    def _remove_notification(self):
        notification = self.env['custom.notification'].search([
            ('res_model', '=', 'stock.picking'),
            ('res_id', '=', self.id)
        ])
        if notification:
            notification.unlink()

    def action_confirm(self):
        for rec in self:
            # if rec.operating_unit_id.id == rec.service_order_id.current_department.id:
            #     raise ValidationError(
            #         "Cannot confirm: Service Order %s has no same Department as the SO's current department."
            #         % rec.service_order_id.order_no
            #     )
            if (rec.custom_operation_transfer==True and rec.item_consumption_transfer==False) or rec.qa_transfer == True:
                # for so in rec.service_order_id:
                #     if rec.int_dept_transfer_flag != True:
                #         if so.repair_status1.sequence <= rec.destination_type.sequence:
                #             so.repair_status1 = rec.destination_type
                for move in rec.move_ids_without_package:
                    if move.product_id.product_tmpl_id.tracking == 'serial':
                        move.clear_all_line()
                        move.transferred_serial_field = str(move.order_id.imei_no)
                        move.get_lot_serial()

                # if rec.product_id.product_tmpl_id.tracking == 'serial':
                #     for line in rec.move_ids_without_package:
                #         line.clear_all_line()
                #
                #         line.transferred_serial_field = str(rec.service_order_id.imei_no)
                #         line.get_lot_serial()

                # if not rec.stock_type_id:
                #     rec.stock_type_id = rec.location_dest_id.warehouse_id.stock_type.id
        return super(StockPickingOperation, self).action_confirm()

    def action_assign(self):
        for rec in self:
            if (
                    rec.custom_operation_transfer == True and rec.item_consumption_transfer == False) or rec.qa_transfer == True:
                # for so in rec.service_order_id:
                #     if rec.int_dept_transfer_flag != True:
                #         if so.repair_status1.sequence <= rec.destination_type.sequence:
                #             so.repair_status1 = rec.destination_type
                # if rec.product_id.product_tmpl_id.tracking == 'serial':
                #     for line in rec.move_ids_without_package:
                #         line.clear_all_line()
                #         line.transferred_serial_field = str(rec.service_order_id.imei_no)
                #         line.get_lot_serial()
                for move in rec.move_ids_without_package:
                    if move.product_id.product_tmpl_id.tracking == 'serial':
                        move.clear_all_line()
                        move.transferred_serial_field = str(move.order_id.imei_no)
                        move.get_lot_serial()

                # if not rec.stock_type_id:
                #     rec.stock_type_id = rec.location_dest_id.warehouse_id.stock_type.id
        return super(StockPickingOperation, self).action_assign()

    def write(self, vals):
        self._validate_transfer_rules(vals)
        for rec in self:
            if 'partner_id' in vals.keys() and (vals.get('partner_id')==rec.partner_id.id or vals.get('partner_id')==False):
                vals.pop('partner_id')
            if rec.state != 'draft' and 'picking_type_id' in vals:
                vals.pop('picking_type_id')
            if 'move_ids_without_package' in vals.keys():
                for line in vals['move_ids_without_package']:
                    if isinstance(line, list) and len(line) > 2 and isinstance(line[2], dict):
                        line[2].pop('product_qty', None)
        return super(StockPickingOperation, self).write(vals)

    def _validate_transfer_rules(self, vals):
        """Validate transfer rules before writing"""
        for rec in self:
            # Get the effective values (current or new)
            dest_type = vals.get('dest_type', rec.dest_type)
            transfer_to_branch = vals.get('transfer_to_branch', rec.transfer_to_branch.id)
            branch_id = vals.get('branch_id', rec.branch_id.id)
            operating_unit_id = vals.get('operating_unit_id', rec.operating_unit_id.id)
            operating_unit_dest_id = vals.get('operating_unit_dest_id', rec.operating_unit_dest_id.id)

            if dest_type == 'branch' and transfer_to_branch == branch_id:
                raise UserError(_("You cannot perform this action. Transfer within the same branch is not allowed!"))
            if dest_type == 'department' and transfer_to_branch != branch_id:
                raise UserError(_("You cannot perform this action. Please select the same branch for this transfer!"))
            if dest_type == 'department' and operating_unit_id == operating_unit_dest_id:
                 raise UserError(_( "You cannot perform this action. Transfer within the same Department is not allowed!"))

    def button_submit_approval(self):
        super(StockPickingOperation, self).button_submit_approval()
        # self._notify_users()

    def button_validate(self):
        self._remove_notification()
        for picking in self:
            # set partner_id = current user's partner (only if not set and approval granted)
            if not picking.partner_id and picking.receive_approve:
                picking.partner_id = self.env.user.partner_id.id
        if self.env.context.get('internal_validation'):
            return super(StockPickingOperation, self).button_validate()

        res = super(StockPickingOperation, self).button_validate()

        pickings_dict = {}
        for rec in self:
            repair_status = self.env['repair.status'].search([('repair_status', '=ilike', 'Transfer to Branch%'),
                                                              ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Transfer To Branch%')]).id)
                                                              ])
            if rec.service_order_id and rec.destination_type.id == repair_status.id:

                under_diagnosis = self.env['repair.status'].search([('repair_status', '=ilike', 'Under Diagnosis%'),
                                                                     ('transection_type', '=',
                                                                      self.env['transection.type'].search(
                                                                          [('name', '=ilike', 'Under Diagnosis%')]).id)
                                                                     ])
                part_in_transit = self.env['repair.status'].search([('repair_status', '=ilike', 'Part In Transit%'),
                                                                    ('transection_type', '=',
                                                                     self.env['transection.type'].search(
                                                                         [('name', '=ilike', 'Part In Transit%')]).id)
                                                                    ])
                under_repair = self.env['repair.status'].search([('repair_status', '=ilike', 'Under Repair%'),
                                                                    ('transection_type', '=',
                                                                     self.env['transection.type'].search(
                                                                         [('name', '=ilike', 'Under Repair%')]).id)
                                                                    ])
                for so in rec.service_order_id:  # ← iterate over each service order
                    diagnosis_repair = self.env['diagnosis.repair'].search([('order_id', '=', so.id)], limit=1)
                    if diagnosis_repair and diagnosis_repair.repair_status_id.id in (under_diagnosis.id, part_in_transit.id, under_repair.id):
                        diagnosis_repair.branch_location_id = rec.transfer_to_branch.id
                # For Item Consumption Transfer Operation
                print("Stop")
                for consume in rec.item_consumption_ids:

                    # Cancellation of Previous Consumption
                    consumed_picking = consume.consumption_id
                    consumed_picking.action_cancel()
                    print("Stop")
                    pickings_dict[consumed_picking.id] = {'cancelled_picking': consumed_picking, 'internal_picking': None, 'new_picking': None}

                    # Transfer the Item to the Intended Branch
                    picking_vals = {
                        # 'picking_type_id': consume.picking_id.picking_type_id.id,
                        'picking_type_id': self.env['stock.warehouse'].search([('lot_stock_id', '=', consume.location_id.id)]).int_type_id.id,
                        'stock_type_id': consumed_picking.stock_type_id.id,
                        'branch_id': self.env['stock.warehouse'].search([('lot_stock_id', '=', consume.location_id.id)]).branch_id.id,
                        'location_id': consume.location_id.id,
                        'location_dest_id': consume.dest_location_id.id,
                        'origin': consume.so_id.order_no + "/" + consume.consumption_id.display_name,
                        'partner_id': consume.picking_id.partner_id.id,
                        'item_consumption_transfer': True,
                    }
                    picking = rec.env['stock.picking'].create(picking_vals)
                    pickings_dict[consumed_picking.id]['internal_picking'] = picking

                    transferred_serial_lot = ""
                    if consume.part_id.tracking == 'serial':
                        for lot in consume.lot_ids:
                            if transferred_serial_lot != '':
                                transferred_serial_lot += '\n' + lot.name
                            else:
                                transferred_serial_lot = lot.name

                    move_vals = {
                        'name': consume.part_id.name,
                        'product_id': consume.part_id.id,
                        'product_uom_qty': consume.consume_quantity,
                        'product_uom': consume.part_id.uom_id.id,
                        'location_id': consume.location_id.id,
                        'location_dest_id': consume.dest_location_id.id,
                        'picking_id': picking.id,
                        'consumed_lot_ids': consume.lot_ids.ids,
                        'transferred_serial_field_for_delivery': transferred_serial_lot,
                        'transferred_serial_field': transferred_serial_lot,
                    }
                    move = rec.env['stock.move'].create(move_vals)

                    picking.action_assign()
                    picking.action_confirm()
                    picking.state = 'assigned'
                    # picking.action_set_quantities_to_reservation()

                    for stock_move in picking.move_ids_without_package:
                        if stock_move.product_id.tracking == 'serial':
                            stock_move.clear_all_line()
                            stock_move.get_lot_serial()
                    for line in picking.move_ids_without_package.move_line_ids:
                        line.picking_id = picking.id
                    picking.with_context(internal_validation=True).button_validate()
                    # if picking.state=='done':
                    #     get_lot_from_quant=
                # Now Reserve The Items Again By Creating Another Picking (Outgoing)
                for cancelled_id, data in pickings_dict.items():
                    internal_picking = data['internal_picking']
                    if internal_picking:
                        delivery_picking_vals = {
                            'picking_type_id': self.env['stock.picking.type'].search([('code', '=', 'outgoing'),('warehouse_id', '=', internal_picking.location_dest_id.warehouse_id.id)],limit=1).id,
                            'branch_id': self.env['stock.warehouse'].search([('lot_stock_id', '=', internal_picking.location_dest_id.id)]).branch_id.id,
                            'stock_type_id': internal_picking.stock_type_id.id,
                            'location_id': internal_picking.location_dest_id.id,
                            'location_dest_id': 5,
                            'origin': internal_picking.name,
                            'partner_id': self.env.user.partner_id.id,
                            'item_consumption_transfer': True,
                        }
                        delivery_picking = rec.env['stock.picking'].create(delivery_picking_vals)
                        pickings_dict[cancelled_id]['new_picking'] = delivery_picking

                        transferred_serial_lot = ""
                        if internal_picking.move_ids_without_package.product_id.tracking == 'serial':
                            for lot in internal_picking.move_ids_without_package.consumed_lot_ids:
                                if transferred_serial_lot != '':
                                    transferred_serial_lot += '\n' + lot.name
                                else:
                                    transferred_serial_lot = lot.name

                        delivery_move_vals = {
                            'name': internal_picking.move_ids_without_package.mapped('product_id.name'),
                            'product_id': internal_picking.move_ids_without_package.mapped('product_id.id')[0],
                            'product_uom_qty': sum(internal_picking.move_ids_without_package.mapped('product_uom_qty')),
                            'product_uom': internal_picking.move_ids_without_package.mapped('product_uom.id')[0],
                            'location_id': internal_picking.location_dest_id.id,
                            'location_dest_id': 5,
                            'picking_id': delivery_picking.id,
                            'transferred_serial_field_for_delivery': transferred_serial_lot,
                        }
                        rec.env['stock.move'].create(delivery_move_vals)

                        delivery_picking.action_assign()
                        delivery_picking.action_confirm()
                        delivery_picking.state = 'assigned'
                        # delivery_picking.action_set_quantities_to_reservation()
                        for stock_move in delivery_picking.move_ids_without_package:
                            if stock_move.product_id.tracking == 'serial':
                                stock_move.clear_all_line()
                                stock_move.onchange_transferred_serial_field_for_delivery()
                        for line in delivery_picking.move_ids_without_package.move_line_ids:
                            line.picking_id = delivery_picking.id

                        self.env['so.item.consumption'].search([('consumed_picking_id', '=', cancelled_id)]).write({
                            'consumed_picking_id': delivery_picking.id,
                            'location_id': delivery_picking.location_id.id,
                            'branch_id': self.env['stock.warehouse'].search([('lot_stock_id', '=', delivery_picking.location_id.id)]).branch_id.id,
                        })

            if rec.custom_operation_transfer:
                for so in rec.service_order_id:
                    if not so.so_transfer and so.repair_status1.repair_status == 'Initial': # Newly Added for Last Branch Transfer So That Repair Status do not Change
                        so.repair_status1 = self.env['repair.status'].sudo().search([('transection_type', '=', self.env[
                            'transection.type'].sudo().search([('name', '=ilike', 'pending%')], limit=1).id)], limit=1,
                                                                                    order="sequence asc").id
                        so.repair_status1 = self.env['repair.status'].sudo().search([('transection_type', '=', self.env[
                            'transection.type'].sudo().search([('name', '=ilike', 'Pending/In Progress%')], limit=1).id)],
                                                                                 limit=1, order="sequence asc").id
                        so.hide_reset_to_draft_button = True

                    # Current Department Allocation for Branch Transfer
                    # so.departments = rec.operating_unit_dest_id.id
                    so.current_department = rec.operating_unit_dest_id.id

            if rec.int_dept_transfer_flag:

                # if rec.receive_approve == True:
                if rec.destination_type.transection_type.name == "Transfer To QC":
                    lot_id = self.env['stock.lot'].search(
                        [('product_id', '=', rec.product_id.id), ('name', '=', rec.service_order_id.imei_no),('ref', '!=', 'defective serial no')],limit=1)
                    s = self.env['stock.quant'].search(
                        [('location_id', '=', rec.location_dest_id.id), ('lot_id', '=', lot_id.id)]
                    ).reserved_quantity = 0
                #     ready_for_qc_state = rec.service_order_id.get_repair_status_info('ready for qc')
                #     if rec.service_order_id.repair_status1.id==ready_for_qc_state[0]:
                #         diagnosis_repair_line_ids = self.env['diagnosis.repair.lines'].sudo().search([
                #             ('diagnosis_repair.repair_status_id', '=',rec.service_order_id.repair_status1.id),
                #             ('diagnosis_repair.current_repair_status', '=', rec.service_order_id.repair_status1.id),
                #             # ('qa_status', '=', ''),
                #             ('diagnosis_status', '=', 'complete'),
                #             ('diagnosis_repair.order_id','=',rec.service_order_id.id)
                #         ])
                #         item_consumption_line_ids = self.env['so.item.consumption'].sudo().search(
                #             [('so_id','=',rec.service_order_id.id)])
                #
                #         qa_lines=[]
                #         repair_lines=[]
                #         consumption_lines=[]
                #
                #         for consu in item_consumption_line_ids:
                #             values={
                #                 'consumption_line_id':consu.id
                #             }
                #             consumption_lines.append((0, 0, values))
                #
                #         for diagnosis in diagnosis_repair_line_ids:
                #             vals = {
                #                 'qa_status': 'pending',
                #                 'diagnosis_repair_lines_id': diagnosis.id,
                #                 'diagnosis_repair_id': diagnosis.diagnosis_repair.id,
                #             }
                #             vals1={
                #                 'diagnosis_repair_id':diagnosis.diagnosis_repair.id,
                #                 'diagnosis_repair_lines_id':diagnosis.id
                #             }
                #
                #             qa_lines.append((0, 0, vals))
                #             repair_lines.append((0,0,vals1))
                #         if qa_lines:
                #             rec.service_order_id.qa=False
                #             if not self.env['quality.assurance'].sudo().search([('order_id','=',rec.service_order_id.id),('qa_completion','=',False)]):
                #                 quality_assurance = self.env['quality.assurance'].create({
                #                     'order_id': rec.service_order_id.id,
                #                     'phone': rec.service_order_id.phone,
                #                     'priority': rec.service_order_id.priority,
                #                     'priority_lavel_duration': rec.service_order_id.priority_lavel_duration,
                #                     'warranty_status': rec.service_order_id.warranty_status.id,
                #                     'repair_status_id': rec.service_order_id.repair_status1.id,
                #                     'diagnosis_repair': diagnosis_repair_line_ids[0].diagnosis_repair.id,
                #                     # 'item_consumption_id':self.env['item.consumption'].sudo().search([('order_id','=',res.order_id.id)]),
                #                     'symptoms_lines_ids':rec.service_order_id.symptoms_lines_ids.ids,
                #                     'repair_details_ids':repair_lines,
                #                     'consumption_details_ids':consumption_lines,
                #                     'qa_details_ids': qa_lines,
                #
                #                 })

                if rec.destination_type.transection_type.name == "Transfer From QC (QA Return)":
                    # rec.service_order_id.int_dept_transfer = False
                    # rec.service_order_id.qa_return_transfer = True
                    self.env['quality.assurance'].sudo().search([('order_id', '=', rec.service_order_id.id),
                                                                 ('repair_status_id', '=',
                                                                  self.service_order_id.get_repair_status_info(
                                                                      'QA Return'))]).qa_completion = True

                if rec.destination_type.transection_type.name == "Transfer To Delivery":
                    # rec.service_order_id.int_dept_transfer = False
                    # rec.service_order_id.qa_delivery_transfer = True
                    # self.env['quality.assurance'].sudo().search([('order_id', '=', rec.service_order_id.id),
                    #                                              ('repair_status_id', '=',
                    #                                               self.service_order_id.get_repair_status_info(
                    #                                                   'Ready To deliver'))]).qa_completion = True
                    for so in rec.service_order_id:
                        quality_assurance_records = self.env['quality.assurance'].sudo().search([
                            ('order_id', '=', so.id),
                            ('repair_status_id', '=', so.get_repair_status_info('Ready To deliver'))
                        ])
                        for qa in quality_assurance_records:
                            qa.qa_completion = True
                # self.env['stock.quant'].search(
                #     [('location_id', '=', rec.location_dest_id.id),
                #      ('lot_id', '=', self.env['stock.lot'].search(
                #          [('product_id', '=', rec.product_id.id), ('name', '=', rec.service_order_id.imei_no)]).id)]
                # ).reserved_quantity = 0
                    # final reserved_quantity zeroing (also loop service orders)
                for so in rec.service_order_id:
                    lot = self.env['stock.lot'].search(
                            [('product_id', '=', rec.product_id.id), ('name', '=', so.imei_no)], limit=1)
                    if lot:
                        self.env['stock.quant'].search(
                            [('location_id', '=', rec.location_dest_id.id), ('lot_id', '=', lot.id)]
                        ).reserved_quantity = 0
            # Added below for hide record from Quality assurance
            if rec.destination_type.transection_type.name == "Transfer From QC (QA Return)":
                # rec.service_order_id.int_dept_transfer = False
                # rec.service_order_id.qa_return_transfer = True
                self.env['quality.assurance'].sudo().search([('order_id', '=', rec.service_order_id.id),
                                                                ('repair_status_id', '=',
                                                                self.service_order_id.get_repair_status_info(
                                                                    'QA Return'))]).qa_completion = True

        return res

    @api.onchange('custom_operation_transfer', 'operating_unit_dest_id')
    def _get_transfer_partner_ids(self):
        partner_ids = []
        if self.custom_operation_transfer and self.operating_unit_dest_id:
            partner_ids = self.env['res.users'].search([
                ('operating_unit_ids', '=', self.operating_unit_dest_id.id),
                ('branch_id', '=', self.branch_id.id)
            ]).partner_id.ids
            return {'domain': {'partner_id': [('id', 'in', partner_ids)]}}
        else:
            # Option 1: Show no partners if not filtered
            return {'domain': {'partner_id': [('id', '=', False)]}}

    def _get_challan_addon_lines(self):
        """Return addon rows for delivery challan report."""
        self.ensure_one()
        lines = []
        seen = set()

        def add_line(item, qty, key):
            if not item or key in seen:
                return
            seen.add(key)
            lines.append({'item': item.display_name, 'qty': qty})

        for addon in self.addons_ids:
            add_line(addon.item_id, addon.qty, ('transfer', addon.id))

        service_orders = self.service_order_id | self.service_ids
        service_orders |= self.move_ids_without_package.mapped('so_reference')
        if self.barcode:
            service_orders |= self.env['field.service'].search([('order_no', '=', self.barcode)])

        for order in service_orders:
            for addon in order.addons_line_ids:
                add_line(addon.item_id, addon.qty, ('item', addon.id))

        return lines

class AdditionalItemTransfer(models.Model):
    _name = 'additional.items.transfer'

    picking_id = fields.Many2one('stock.picking')
    item_id = fields.Many2one('product.product', string='Item')
    qty = fields.Float(string='Quantity', default=0)
    remarks = fields.Text(string='Remarks')
    order_id = fields.Many2one('field.service')

class SpecialItemTransfer(models.Model):
    _name = 'special.items.transfer'

    picking_id = fields.Many2one('stock.picking')
    wui = fields.Char(string="Windows User Id")
    wup = fields.Char(string="Windows Password")
    bui = fields.Char(string="BIOS User Id")
    bup = fields.Char(string="BIOS Password")
    order_id = fields.Many2one('field.service', string="Order")

class SoTransferConsumptionLine(models.Model):

    _name = "so.transfer.consumption.line"

    picking_id = fields.Many2one("stock.picking")
    diagnosis_consume_line_id = fields.Many2one('so.item.consumption')
    so_id = fields.Many2one("field.service", string="Service Order")
    branch_id = fields.Many2one('res.branch', related='picking_id.transfer_to_branch')
    consumption_id = fields.Many2one("stock.picking", string="Consumption")
    part_id = fields.Many2one('product.product', string="Part/Item")
    stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type")
    consume_quantity = fields.Float(string="Consume Quantity")
    lot_ids = fields.Many2many('stock.lot', string="Lot/Serial")
    consumed_status = fields.Selection([
        ('pending','Pending'),
        ('in_approval','In Approval'),
        ('consumed', 'Consumed'),
        ('unconsumed', 'UnConsumed'),
        ('reconsumed', 'Reconsumed')],string="Consumed Status")
    location_id = fields.Many2one('stock.location', string="Source Location")
    dest_location_id = fields.Many2one('stock.location', string="Destination Location")
    default_locations = fields.Many2many('stock.location', compute='get_dest_locations',string='Default Location')

    @api.depends('branch_id')
    def get_dest_locations(self):
        for rec in self:
            rec.default_locations = False
            if rec.picking_id.transfer_to_branch.is_head_office == True:
                if rec.picking_id and rec.picking_id.transfer_to_branch:
                    if rec.stock_type == 'warranty':
                        warehouse_ids = rec.env['stock.warehouse'].search([
                            ('is_warranty_warehouse', '=', True), ('is_engineering_warehouse', '=', True),
                            ('branch_id', '=', rec.picking_id.transfer_to_branch.id),
                            ('operating_unit_id', '=', rec.so_id.departments.id)
                        ])
                        # location_ids = warehouse_ids.mapped('lot_stock_id.id')
                        # rec.default_locations = location_ids
                        if warehouse_ids:
                           rec.dest_location_id =  warehouse_ids.lot_stock_id.id
                        else:
                            warehouse_ids = rec.env['stock.warehouse'].search([
                                ('is_warranty_warehouse', '=', True), ('is_engineering_warehouse', '=', True),
                                ('branch_id', '=', rec.picking_id.transfer_to_branch.id)
                            ])
                            location_ids = warehouse_ids.mapped('lot_stock_id.id')
                            rec.default_locations = location_ids


                    elif rec.stock_type == 'none':
                        warehouse_ids = rec.env['stock.warehouse'].search([
                            ('is_warranty_warehouse', '=', False),
                            ('is_returnable_warehouse', '=', False),
                            ('is_non_saleable_warehouse', '=', False),
                            ('is_engineering_warehouse', '=', True),
                            ('branch_id', '=', rec.picking_id.transfer_to_branch.id),
                            ('operating_unit_id', '=', rec.so_id.departments.id),
                        ])
                        location_ids = warehouse_ids.mapped('lot_stock_id.id')
                        # rec.default_locations = location_ids
                        # rec.dest_location_id =  warehouse_ids.lot_stock_id.id
                        if warehouse_ids:
                            rec.dest_location_id = warehouse_ids.lot_stock_id.id
                        else:
                            warehouse_ids = rec.env['stock.warehouse'].search([
                                ('is_warranty_warehouse', '=', False),
                                ('is_returnable_warehouse', '=', False),
                                ('is_non_saleable_warehouse', '=', False),
                                ('is_engineering_warehouse', '=', True),
                                ('branch_id', '=', rec.picking_id.transfer_to_branch.id),
                                ('operating_unit_id', '=', rec.so_id.departments.id),
                            ])
                            location_ids = warehouse_ids.mapped('lot_stock_id.id')
                            rec.default_locations = location_ids

            else:
                if rec.stock_type == 'warranty':
                    warehouse_ids = rec.env['stock.warehouse'].search([
                        ('is_warranty_warehouse', '=', True), ('is_engineering_warehouse', '=', True),
                        ('branch_id', '=', rec.picking_id.transfer_to_branch.id)
                    ])
                    location_ids = warehouse_ids.mapped('lot_stock_id.id')
                    rec.default_locations = location_ids
                    rec.dest_location_id =  warehouse_ids.lot_stock_id.id


                elif rec.stock_type == 'none':
                    warehouse_ids = rec.env['stock.warehouse'].search([
                        ('is_warranty_warehouse', '=', False),
                        ('is_returnable_warehouse', '=', False),
                        ('is_non_saleable_warehouse', '=', False),
                        ('is_engineering_warehouse', '=', True),
                        ('branch_id', '=', rec.picking_id.transfer_to_branch.id)
                    ])
                    location_ids = warehouse_ids.mapped('lot_stock_id.id')
                    rec.default_locations = location_ids
                    rec.dest_location_id = warehouse_ids.lot_stock_id.id


class stockmove(models.Model):
    _inherit = 'stock.move'
    order_ref = fields.Many2one('res.partner', string="Receive from")
    order_id = fields.Many2one('field.service', string="Order Id")
    repair_status_id = fields.Many2one('repair.status', string="Repair Status", related="order_id.repair_status1")
    department_id = fields.Many2one('operating.unit', string="Department", related="order_id.departments")
    serial_no = fields.Char(string="Serial No")
    contact_person = fields.Many2one('res.partner', string="Contact Person")
    product_flag = fields.Selection([('so_product', 'SO Product'), ('consumed_product', 'Consumed Product'), ],
                                    track_visibility='onchange', string='Product Type')
    default_location_dest_ids = fields.Many2many('stock.location', 'Destination Location',
                                                 compute='_compute_location_name')
    default_location_ids = fields.Many2many('stock.location', 'Source Location', compute='_compute_location_name')
    move_ref = fields.Char()

    def _prepare_merge_moves_distinct_fields(self):
        fields = super()._prepare_merge_moves_distinct_fields()
        for f in ['move_ref', 'order_id']:
            if f not in fields:
                fields.append(f)
        return fields

    def _merge_moves(self, merge_into=False):
        # If there are multiple moves with distinct move_ref, do not merge at all
        if len(self) > 1 and len(self.mapped('move_ref')) > 1:
            return self
        return super()._merge_moves(merge_into=merge_into)
    @api.depends('product_flag')
    def _compute_location_name(self):
        for rec in self:
            if rec.product_flag == 'consumed_product':

                allowed_locations = self.env['stock.location'].search(
                    [('usage', '=', 'internal'), ('active', '=', True),
                     ('branch_id', 'in', self.env.user.branch_ids.ids),
                     ('operating_unit_id', 'in', self.env.user.operating_unit_ids.ids)]).ids
                allowed_dest_locations = self.env['stock.location'].search(
                    [('usage', '=', 'internal'), ('active', '=', True),
                     ('branch_id', 'not in', self.env.user.branch_ids.ids),
                     ('operating_unit_id', 'in', self.env.user.operating_unit_ids.ids)]).ids

                allowed_locations = self.env['stock.location'].search(
                    [('usage', '=', 'internal'), ('active', '=', True),
                     ('branch_id', 'in', self.env.user.branch_ids.ids)]).ids
                allowed_dest_locations = self.env['stock.location'].search(
                    [('usage', '=', 'internal'), ('active', '=', True),
                     ('branch_id', 'not in', self.env.user.branch_ids.ids)]).ids

                rec.default_location_ids = allowed_locations
                rec.default_location_dest_ids = allowed_dest_locations
            else:
                rec.default_location_ids = [(5, 0, 0)]
                rec.default_location_dest_ids = [(5, 0, 0)]


    @api.onchange('product_id','quantity','product_uom_qty')
    def _onchange_product_id(self):
        for rec in self:
            if rec.picking_id.non_serial_delivery == True:
                if rec.product_id:
                    location_id = rec.picking_id.location_id.id
                    available_stock_qty = sum(self.env['stock.quant'].sudo().search(
                        [('product_id', '=', rec.product_id.id), ('location_id', '=', location_id)]).mapped('quantity')) \
                                          - sum(self.env['stock.quant'].sudo().search([('product_id', '=', rec.product_id.id), ('location_id', '=', location_id)]).mapped('reserved_quantity'))

                    if rec.quantity > available_stock_qty:
                        raise ValidationError(_("You don't have enough stock for product '%s'.\n" "Available Quantity: %s") % (rec.product_id.display_name, available_stock_qty))
