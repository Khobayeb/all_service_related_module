from pyarrow import string

from odoo import api, fields, models, _
from datetime import date
from datetime import datetime

from odoo.addons.test_convert.tests.test_env import field
from odoo.exceptions import ValidationError, UserError


class InheritDiagnosisRepair(models.Model):
    _inherit = 'diagnosis.repair'

    is_so_reopen = fields.Boolean(string='So Reopen')

class FieldServiceInherit(models.Model):
    _inherit = "field.service"


    so_reopen = fields.Boolean(string='So Reopen')
    so_reopen_reason = fields.Text(string='Reason', tracking=True)
    reopen_state = fields.Selection([
        ('draft', 'Draft'),
        ('waiting_for_reopen', 'Waiting For Reopen'),
        ('reopen', 'Reopen'),
        ('cancel', 'Cancelled'),
    ], default='draft')
    cancel_invoice = fields.Boolean('Is Invoice Cancel')
    reopen_times = fields.Integer(string='Reopen', help='How many times you open this service order', default=0)
    roleback_repair_status = fields.Char('Rollback Repair Status')

    def so_reopen_view(self):
        tree_id = self.env.ref("usl_service_erp.view_so_reopen_tree")
        form_id = self.env.ref("usl_service_erp.view_so_reopen_form")
        repair_status_ids = self.env['repair.status'].search([('is_closed','=', True)])

        return {
            'type': 'ir.actions.act_window',
            'name': 'Reopen Service Order',
            # 'view_type': 'list,form',
            'view_mode': 'list,form',
            'res_model': 'field.service',
            'domain': [('repair_status1', 'in', repair_status_ids.ids)],
            'views': [(tree_id.id, 'list'), (form_id.id, 'form')],
            'context': {'create': False},
            'target': 'current'
        }

    def action_request_reopen_so(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Reopen Service Order',
            # 'view_type': 'list,form',
            'view_mode': 'form',
            'res_model': 'reopen.so.wizard',
            'domain': [],
            'context': {'default_service_order_id': self.id,},
            'target': 'new'
        }

    def action_reopen_so(self):
        if self.reopen_state != 'reopen':
            if self.roleback_repair_status == 'under_diagnosis':
                transection_type_id = self.env['transection.type'].search([('name', '=like', 'Under Diagnosis%')])
            else:
                transection_type_id = self.env['transection.type'].search([('name', '=like', 'Ready To Deliver%')])
            repair_status_id = self.env['repair.status'].search([('transection_type', '=', transection_type_id.id)])
            dest_transection_type_id = self.env['transection.type'].search([('name', '=like', 'Transfer To QC%')])
            destination_type = self.env['repair.status'].search([('repair_status', '=like', 'Transfer To QC Department%'),
                                                                 ('transection_type', '=', dest_transection_type_id.id)
                                                                 ])
            delivery_id = False
            qa_transfer = False
            if self.repair_status1.repair_status == 'Closed/Delivered':
                if self.cancel_invoice:
                    move_id = self.env['account.move'].search([('so_number', '=', self.id)])
                    if move_id:
                        move_id.button_draft()
                        move_id.state='draft'
                        move_id.button_cancel()

                delivery_id = self.env['stock.picking'].search([
                    ('service_ids', 'in', self.ids),
                    ('picking_delivery', '=', True),
                    ('name', '=ilike', 'SOD%'),
                    ('state', '=', 'done')
                ],limit=1, order="id desc")
                qa_transfer = self.env['stock.picking'].search([
                    ('service_order_id', 'in', self.ids),
                    ('destination_type', '=', destination_type.id),
                    ('qa_transfer', '=', True),
                    ('state', '=', 'done')
                ],limit=1, order="id desc")
                if delivery_id:
                    move_line = delivery_id.move_ids.filtered(lambda m: m.so_reference.id == self.id)
                    # ^ condition here (example: product code = "ABC123"). You can change condition.

                    if move_line:
                        delivery_return_id = self.env['stock.return.picking'].create({
                            'picking_id': delivery_id.id,
                            'product_return_moves': [(0, 0, {
                                'product_id': move_line.product_id.id,
                                'quantity': 1.0,  # set your desired return qty
                                'move_id': move_line.id,
                                'to_refund': True,
                            })],
                        })
                    # delivery_return_id = self.env['stock.return.picking'].create({'picking_id': delivery_id.id})

                    if delivery_return_id:
                        name = f"Return of {delivery_id.name}"
                        # delivery_return_id._onchange_picking_id()
                        # delivery_return_id._compute_moves_locations()
                        delivery_return_id._create_return()
                        delivery_picking_return_id = self.env['stock.picking'].search([('origin', '=like', name + '%')])
                        if delivery_picking_return_id.state != 'done':
                            delivery_picking_return_id.button_validate()
                            delivery_picking_return_id.reopen_so_delivery = True  # To track reopen so

                if qa_transfer:
                    move_line = qa_transfer.move_ids.filtered(lambda m: m.order_id.id == self.id)
                    qa_return_id = self.env['stock.return.picking'].create({
                        'picking_id': qa_transfer.id,
                        'product_return_moves': [(0, 0, {
                            'product_id': move_line.product_id.id,
                            'quantity': 1,
                            'move_id': move_line.id,
                            'to_refund': True,
                        })],
                    })
                    # qa_return_id = self.env['stock.return.picking'].create({'picking_id': qa_transfer.id})
                    if qa_return_id:
                        name = f"Return of {qa_transfer.name}"
                        # qa_return_id._onchange_picking_id()
                        # qa_return_id._compute_moves_locations()
                        qa_return_id._create_return()
                        qa_picking_return_id = self.env['stock.picking'].search([('origin', '=like', name + '%')])
                        if qa_picking_return_id.state != 'done':
                            qa_picking_return_id.button_validate()
                # Below loop for return consumed item
                so_items_consumption = self.env['so.item.consumption'].search([('so_id', '=', self.id),('consumed_status','=', 'consumed')])
                for item in so_items_consumption:
                    if item.consumed_picking_id:
                        consume_move = item.consumed_picking_id.move_ids.filtered(
                            lambda m: m.product_id == item.product_id
                        )

                        consume_return_id = self.env['stock.return.picking'].create({
                            'picking_id': item.consumed_picking_id.id,
                            'product_return_moves': [(0, 0, {
                                'product_id': consume_move.product_id.id,
                                'quantity': item.consume_quantity,
                                'move_id': consume_move.id,
                                'to_refund': True,
                            })],
                        })

                        # qa_return_id = self.env['stock.return.picking'].create({'picking_id': qa_transfer.id})
                        if consume_return_id:
                            name = f"Return of {item.consumed_picking_id.name}"
                            # qa_return_id._onchange_picking_id()
                            # qa_return_id._compute_moves_locations()
                            consume_return_id._create_return()
                            consumed_picking_return_id = self.env['stock.picking'].search(
                                [('origin', '=like', name + '%'),])
                            for picking in consumed_picking_return_id:
                                if picking.state != 'done':
                                    picking.button_validate()
                        item.consumed_status = 'unconsumed'
                        # item.consume_qty = 0
                diagnosis_id = self.env['diagnosis.repair'].search([('order_id', '=', self.id)])
                if diagnosis_id:
                    # Update Consume Qty
                    add_parts = self.env['add.part'].search([('diagnosis_id', '=', diagnosis_id.id)])
                    for part in add_parts:
                        part.consume_qty = 0
                    diagnosis_id.write({
                        'is_so_reopen': True,
                        'repair_status_id': repair_status_id.id
                    })
                    customer_confirmation = ''
                    if diagnosis_id.warranty.is_warranty == True:
                        customer_confirmation = 'confirmed'
                    diagnosis_id.diagnosis_repair_lines_ids.write({
                        'customer_confirmation': customer_confirmation,
                        'diagnosis_status': 'progress',
                        'qa_status': False
                    })

                self.write({
                    'repair_status1': repair_status_id.id or False,
                    'reopen_state': 'reopen',
                    'reopen_times': self.reopen_times + 1
                })
            elif self.repair_status1.repair_status == 'Canceled/Delivered':
                # repair_status_id = self.env['repair.status'].search([('repair_status', '=like', 'Initial%')])
                self.write({
                    'repair_status1': repair_status_id.id or False,
                    'reopen_state': 'reopen',
                    'reopen_times': self.reopen_times + 1,
                    'state': 'draft'
                })
            elif self.repair_status1.repair_status == 'Sales Return(STBL)':
                # repair_status_id = self.env['repair.status'].search([('repair_status', '=like', 'Initial%')])
                self.write({
                    'repair_status1': repair_status_id.id or False,
                    'reopen_state': 'reopen',
                    'reopen_times': self.reopen_times + 1,
                    'state': 'draft'
                })
            self.env['so.reopen.history'].create({
                'order_id': self.id,
                'repair_status': repair_status_id.id,
                'reason': self.so_reopen_reason,
                'responsible_person': self.env.user.id,
                'reopen_date': fields.datetime.now(),
                'reopen_delivery_id': delivery_id.id if delivery_id else False,
                'reopen_qa_transfer': qa_transfer.id if qa_transfer else False,
            })
    def action_decline(self):
        if self.reopen_state == 'waiting_for_reopen':
            self.reopen_state = 'draft'

    def action_cancel(self):
        if self.reopen_state != 'cancel':
            self.reopen_state = 'cancel'


class SoReopenHistory(models.Model):
    _name = 'so.reopen.history'

    order_id = fields.Many2one('field.service')
    repair_status = fields.Many2one('repair.status')
    reason = fields.Text('Reason')
    responsible_person = fields.Many2one('res.users')
    reopen_date = fields.Datetime(string='Date')
    reopen_delivery_id = fields.Many2one('stock.picking',string='Delivery ID')
    reopen_qa_transfer = fields.Many2one('stock.picking',string='Qa Transfer')

