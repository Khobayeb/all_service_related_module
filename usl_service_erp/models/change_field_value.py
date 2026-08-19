import re
import xmlrpc.client
import logging
from odoo import api, fields, models, _, tools
from datetime import date, datetime
from .diagnosis_repair import DiagnosisRepair, DiagnosisRepairLines
from odoo.exceptions import ValidationError, UserError
from dateutil.relativedelta import relativedelta


class ChangeFieldServiceField(models.Model):
    _name = 'change.field'
    _description = 'Change Field Service Field'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'action_target'
    _order = 'create_date desc'

    is_so_lock=fields.Boolean(string='Lock Status', default=False)

    active=fields.Boolean(string='Active', default=True)


    @api.constrains('so', 'active')
    def _check_unique_so(self):
        for rec in self:
            if not rec.so:
                continue

            existing = self.search([
                ('so', '=', rec.so.id),
                ('id', '!=', rec.id),
                ('active', '=', True),
            ])

            if existing:
                raise ValidationError(
                    "This Service Order already has an active Change Field record!"
                )

    action_target = fields.Selection([('so', 'Service Order'), ('nspr', 'Replacement Product')],string='Action Target', default='so', required=True)
    so = fields.Many2one('field.service',string='Service Order', domain=lambda self: [('repair_status1', 'not in', (32,45)), ('branch_name', 'in', self.env.user.branch_ids.ids if self.env.user.branch_id.ids else False)])
    nspr = fields.Many2one('stock.picking',string='NSPR', domain="[('non_serial_custom','=',True)]")

    serial_no = fields.Char( related='so.imei_no', string='Serial Number',  tracking=True)
    department_id = fields.Many2one('operating.unit', related='so.departments', string='Department', tracking=True)
    warranty_id = fields.Many2one('warranty.status', related='so.warranty_status', string='Warranty Status', tracking=True)
    old_pop_date = fields.Date(related='so.p_date', string='POP Date', tracking=True)

    product_id = fields.Many2one('product.product', related='so.product_id', string='Product')
    customer_id = fields.Many2one('res.partner', related='so.customer_id', string='Customer', tracking=True)
    customer_type = fields.Many2one('res.partner.category', related='so.customer_group', string='Customer Type', tracking=True)

    dealer_id = fields.Many2one('res.partner', related='so.retail', string='Corporate/Dealer', tracking=True)
    origin_department_id = fields.Many2one('operating.unit', related='so.origin_department', string='Origin Department', tracking=True)
    current_department_id = fields.Many2one('operating.unit', related='so.current_department', string='Current Department', tracking=True)
    mobile = fields.Char( related='so.phone', string='Mobile', tracking=True)
    remark = fields.Html( related='so.remark', string='Remarks')

    @api.depends('warranty_status')
    def _compute_required(self):
        for record in self:
            record.new_pop_date_required = record.warranty_status.is_warranty if record.warranty_status else False

    new_pop_date_required = fields.Boolean(compute='_compute_required', store=False)


    serial = fields.Many2one('stock.lot', string='New Serial Number')

    new_serial = fields.Char(string='New Serial Number')
    department = fields.Many2one('operating.unit', string='New Department')
    warranty_status = fields.Many2one('warranty.status', string='New Warranty Status')
    new_pop_date = fields.Date(string='New POP Date')

    product = fields.Many2one('product.product', string='New Product')
    customer = fields.Many2one('res.partner', string='New Customer')
    new_customer_type = fields.Many2one('res.partner.category', string=' New Customer Type',)

    new_dealer_id = fields.Many2one('res.partner', string='Corporate/Dealer',)
    new_mobile = fields.Char(string='New Mobile', related="new_dealer_id.mobile")


    new_remark = fields.Html(string='Remarks')

    new_origin_department_id = fields.Many2one('operating.unit',string='New Origin Department',
                                           tracking=True)
    new_current_department_id = fields.Many2one('operating.unit',
                                            string='New Current Department')

    # Add this field to track changes
    change_line_ids = fields.One2many('change.field.line', 'change_field_id', string='Change History')

    # Add reason field for user input
    reason = fields.Text(string='Reason for Change')

    @api.onchange('new_dealer_id')
    def _onchange_retail(self):
        for rec in self:
            if rec.new_dealer_id and rec.new_dealer_id.category_id:
                rec.new_customer_type = rec.new_dealer_id.category_id.ids[0]
            else:
                rec.new_customer_type = False

    @api.onchange('so')
    def _onchange_so_clear_new_values(self):
        """Clear all new value fields when a different Service Order is selected"""
        for rec in self:
            if rec.so:
                # Clear all new value fields when SO changes
                rec.department = False
                rec.customer = False
                rec.new_customer_type = False
                rec.new_mobile = False
                rec.new_dealer_id = False
                rec.new_origin_department_id = False
                rec.new_current_department_id = False
                rec.new_remark = False

    def action_change_so(self):

        for rec in self:
            if not rec.so:
                raise UserError("Please select a Service Order to modify.")

            # Check if at least one value is provided
            if not rec.warranty_status and not rec.new_serial and not rec.department and not rec.customer and not rec.new_customer_type and not rec.new_mobile and not rec.new_dealer_id and not rec.new_remark and not rec.new_origin_department_id  and not  rec.new_current_department_id:
                raise UserError("Please select at least one value to change (Department or Customer).")

            # Prepare update values
            update_so_vals = {}
            change_lines = []
            change_details = []

            if rec.department:
                update_so_vals['departments'] = rec.department.id
                old_val = rec.so.departments.name or "None"
                new_val = rec.department.name
                change_lines.append((0, 0, {
                    'field_name': 'departments',
                    'field_label': 'Department',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append(f"Department: {old_val} ? {new_val}")

            if rec.customer:
                update_so_vals['customer_id'] = rec.customer.id
                old_val = rec.so.customer_id.name or "None"
                new_val = rec.customer.name
                change_lines.append((0, 0, {
                    'field_name': 'customer_id',
                    'field_label': 'Customer',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append(f"Customer: {old_val} ? {new_val}")

            if rec.new_customer_type:
                update_so_vals['customer_group'] = rec.new_customer_type.id
                old_val = rec.so.customer_group.name or "None"
                new_val = rec.new_customer_type.name
                change_lines.append((0, 0, {
                    'field_name': 'customer_group',
                    'field_label': 'Customer Type',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append("Customer Type updated")

            if rec.new_mobile:
                update_so_vals['phone'] = rec.new_mobile
                change_lines.append((0, 0, {
                    'field_name': 'phone',
                    'field_label': 'Mobile',
                    'old_value': rec.so.phone or '',
                    'new_value': rec.new_mobile,
                    'reason': rec.reason or '',
                }))
                change_details.append("Mobile updated")

            if rec.new_dealer_id:
                update_so_vals['retail'] = rec.new_dealer_id.id
                old_val = rec.so.retail.name or "None"
                new_val = rec.new_dealer_id.name
                change_lines.append((0, 0, {
                    'field_name': 'retail',
                    'field_label': 'Corporate/Dealer',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append("Corporate/Dealer updated")

            if rec.new_origin_department_id:
                update_so_vals['origin_department'] = rec.new_origin_department_id.id
                old_val = rec.so.origin_department.name or "None"
                new_val = rec.new_origin_department_id.name
                change_lines.append((0, 0, {
                    'field_name': 'origin_department',
                    'field_label': 'Origin Department',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append("Origin Department updated")

            if rec.new_current_department_id:
                update_so_vals['current_department'] = rec.new_current_department_id
                old_val = rec.so.current_department.name or "None"
                new_val = rec.new_current_department_id.name
                change_lines.append((0, 0, {
                    'field_name': 'current_department',
                    'field_label': 'Current Department',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))
                change_details.append("Current Department updated")

            if rec.warranty_status:
                update_so_vals['warranty_status'] = rec.warranty_status
                old_val = rec.so.warranty_status.name or "None"
                new_val = rec.warranty_status.name
                change_lines.append((0, 0, {
                    'field_name': 'warranty_status',
                    'field_label': 'Warranty Status',
                    'old_value': old_val,
                    'new_value': new_val,
                    'reason': rec.reason or '',
                }))

                if rec.warranty_status.is_warranty and rec.new_pop_date:
                    update_so_vals['p_date'] = rec.new_pop_date
                    old_date_val = rec.so.p_date or False
                    new_date_val = rec.new_pop_date
                    change_lines.append((0, 0, {
                        'field_name': 'p_date',
                        'field_label': 'Pop Date',
                        'old_value': old_date_val,
                        'new_value': new_date_val,
                        'reason': rec.reason or '',
                    }))

                change_details.append("Warranty status updated")

            if rec.new_remark:
                update_so_vals['remark'] = rec.new_remark
                change_lines.append((0, 0, {
                    'field_name': 'remark',
                    'field_label': 'Remarks',
                    'old_value': 'Previous remarks',
                    'new_value': 'Updated remarks',
                    'reason': rec.reason or '',
                }))
                change_details.append("Remarks updated")

            if rec.new_serial:
                old_serial = rec.so.imei_no
                new_serial = rec.new_serial

                # 1. update Service Order
                update_so_vals['imei_no'] = new_serial

                if rec.so.product_id.tracking=='serial':

                    # 2. find stock lot using OLD serial (IMPORTANT)
                    lot = self.env['stock.lot'].search([
                        ('name', '=', old_serial),
                        ('product_id', '=', rec.so.product_id.id)
                    ], limit=1)

                    if lot:
                        if  lot.name != new_serial:
                            lot.write({
                                'name': new_serial
                            })

                    else:
                        raise ValidationError("No lot exists with this serial number")

                    # 3. history log
                    change_lines.append((0, 0, {
                        'field_name': 'imei_no',
                        'field_label': 'Serial Number',
                        'old_value': f'{lot.id} - {old_serial or "None"}',
                        'new_value': f'{lot.id} - {new_serial or "None"}',
                        'reason': rec.reason or '',
                    }))

                else:
                    # 3. history log
                    change_lines.append((0, 0, {
                        'field_name': 'imei_no',
                        'field_label': 'Serial Number',
                        'old_value': old_serial or "None",
                        'new_value': new_serial or "None",
                        'reason': rec.reason or '',
                    }))

            if update_so_vals:
                rec.so.write(update_so_vals)
            # Write change history lines
            if change_lines:
                rec.write({'change_line_ids': change_lines})

                service_order = rec.so

                # picking_ids = self.env['stock.picking'].search([
                #     ('service_order_ref', '=', service_order.order_no)
                # ])
                # for picking in picking_ids:
                #     picking_vals = {}
                #     if rec.department:
                #         picking_vals['operating_unit_id'] = rec.department.id
                #     if rec.customer:
                #         picking_vals['partner_id'] = rec.customer.id
                #     if picking_vals:
                #         picking.write(picking_vals)
                #
                #     for move in picking.move_ids_without_package:
                #         move_vals = {}
                #         if rec.customer:
                #             move_vals['partner_id'] = rec.customer.id
                #         if rec.department and move.operating_unit_id:
                #             move_vals['operating_unit_id'] = rec.department.id
                #         if move_vals:
                #             move.write(move_vals)
                #
                #         for move_line in move.move_line_ids:
                #             move_line_vals = {}
                #             if move_line_vals:
                #                 move_line.write(move_line_vals)

            rec.is_so_lock=True

            # Clear all new value fields when SO changes
            rec.department = False
            rec.customer = False
            rec.new_customer_type = False
            rec.new_mobile = False
            rec.new_dealer_id = False
            rec.new_origin_department_id = False
            rec.new_current_department_id = False
            rec.new_remark = False
            rec.reason=False
            rec.new_serial=False

            # rec._onchange_so_clear_new_values()
            # Return notification AND reload form
            return {
                'type': 'ir.actions.client',
                'tag': 'reload',  # Reload the current view
            }

            # return {
            #     'type': 'ir.actions.client',
            #     'tag': 'display_notification',
            #     'params': {
            #         'title': 'Success',
            #         'message': f"Service Order {rec.so.order_no} updated!\n\nChanges:\n" + "\n".join(
            #             change_details),
            #         'sticky': True,
            #         'type': 'success',
            #     }
            # }



    def action_change_nspr(self):
        pass


class ChangeFieldLine(models.Model):
    _name = 'change.field.line'
    _description = 'Change Field Line'
    _order = 'id desc'

    change_field_id = fields.Many2one('change.field', string='Change Field')

    field_name = fields.Char(string='Field Name')
    field_label = fields.Char(string='Field Label')
    old_value = fields.Char(string='Old Value')
    new_value = fields.Char(string='New Value')

    changed_by = fields.Many2one('res.users', string='Changed By', default=lambda self: self.env.user)
    changed_date = fields.Datetime(string='Changed Date', default=fields.Datetime.now)
    reason = fields.Text(string='Reason for Change')


