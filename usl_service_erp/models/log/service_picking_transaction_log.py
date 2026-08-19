# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError
from odoo.fields import first


class InheritStockPickingLog(models.Model):
    _inherit = "stock.picking"
    _description = 'Stock Picking Log'

    @api.model
    def create(self, vals_list):
        values = super(InheritStockPickingLog, self).create(vals_list)

        for val in values:
            log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
            if (val.custom_operation_receive and val.is_receive_from_so_page and isinstance(val.name, str) and val.name.startswith('SOR')):
                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                for log in log_ids:
                    log.write({
                        'item_receive_id': val.id,
                        'transfer_status': val.state
                    })
            if val.custom_operation_transfer and isinstance(val.name, str) and val.name.startswith('SOT'):
                # dept_repair_status = self.env['repair.status'].search(
                #     [('repair_status', '=ilike', 'Transfer To Department%'),
                #      ('transection_type', '=',
                #       self.env['transection.type'].search([('name', '=ilike', 'Transfer To Department%')]).id)])
                branch_repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Transfer To Branch%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To Branch%')]).id)])

                dept_repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Transfer To Department%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To Department%')]).id)])

                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                log_lists={}

                if val.destination_type.id == branch_repair_status.id:
                    # HO to other branch
                    if val.branch_id.is_head_office and  not val.transfer_to_branch.is_head_office:
                        log_lists = {
                            'order_transfer_id': val.id,
                            'ho_transfer_by': self.env.user.id,
                            'ho_transfer_by_name': self.env.user.partner_id.name,
                            'ho_transfer_no': val.name,
                            'ho_transfer_date': datetime.now(),
                            'transfer_status': val.state
                        }
                    # other branch to HO
                    if not val.branch_id.is_head_office and val.transfer_to_branch.is_head_office:
                        log_lists={
                            'order_transfer_id': val.id,
                            'csc_transfer_by': self.env.user.id,
                            'csc_transfer_by_name': self.env.user.partner_id.name,
                            'csc_transfer_no': val.name,
                            'csc_transfer_date': datetime.now(),
                            'transfer_status': val.state
                        }
                    if val.transfer_to_branch == log_ids.service_order_id.so_created_branch:
                        log_ids.write({
                            'is_pending': True,
                        })

                if val.destination_type.id == dept_repair_status.id:
                    log_lists = {
                        'order_transfer_id': val.id,
                        'transfer_from_dept_id': val.operating_unit_id.id,
                        'transfer_from_dept_id_name': val.operating_unit_id.name,
                        'transfer_from_dept_by': self.env.user.id,
                        'transfer_from_dept_by_name': self.env.user.partner_id.name,
                        'transfer_from_dept_date_time': datetime.now(),
                        'transfer_to_dept_date_time': datetime.now(),
                        'transfer_to_dept_id': val.operating_unit_dest_id.id,
                        'transfer_to_dept_id_name': val.operating_unit_dest_id.name,
                        'transfer_status': val.state
                    }

                for log in log_ids:
                    log.write(log_lists)
            if val.qa_transfer:
                transfer_to_qc_dept = self.env['repair.status'].search([('repair_status', '=ilike', 'Transfer To QC Department%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To QC%')]).id)])
                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                if val.destination_type.id == transfer_to_qc_dept.id:
                    if log_ids:
                        log_ids.write({
                            'transfer_to_qa':val.id,
                            'sent_to_qc_date_time': datetime.now(),
                            'transfer_status': val.state
                        })

            transfer_to_delivery_dept = self.env['repair.status'].search(
                [('repair_status', '=ilike', 'Transfer To Delivery Department%'),
                 ('transection_type', '=',
                  self.env['transection.type'].search([('name', '=ilike', 'Transfer To Delivery%')]).id)])

            if val.destination_type.id == transfer_to_delivery_dept.id and val.qa_transfer:
                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                if log_ids:
                    log_ids.write({
                        'qc_sent_to_csc_date_time': datetime.now(),
                        'transfer_status': val.state,

                    })

            if val.delivery_btn_flg:
                # log_ids = self.env['service.transaction.log'].search(
                #     [('service_order_id', 'in', val.service_ids.ids)])
                if log_ids:
                    log_ids.write({
                        'so_delivery_id': val.id,
                        'so_delivery_no': val.name,
                        'so_delivery_by': self.env.user.id,
                        'so_delivery_by_name': self.env.user.partner_id.name,
                        'so_delivery_date': datetime.now(),
                        'transfer_status': val.state
                    })
                pass


            if val.is_cancel_diagnosis_transfer:
                # log_ids = self.env['service.transaction.log'].search(
                #     [('service_order_id', 'in', val.service_order_id.ids)])
                if log_ids:
                    log_ids.write({
                        'return_transfer_id': val.id,
                        'return_approval_sending_date_time': datetime.now(),
                        'transfer_status': val.state
                    })

            if val.qa_return_transfer_flag:
                if log_ids:
                    log_ids.write({
                        'send_back_to_dept_date_time': datetime.now(),
                        'transfer_status': val.state
                    })
        return values


    def button_validate(self):
        res = super(InheritStockPickingLog, self).button_validate()

        for val in self:
            log_ids = self.env['service.transaction.log'].search(
                [('service_order_id', 'in', val.service_order_id.ids)])
            # Order Transfer
            if val.custom_operation_transfer and isinstance(val.name, str) and val.name.startswith('SOT'):
                # dept_repair_status = self.env['repair.status'].search(
                #     [('repair_status', '=ilike', 'Transfer To Department%'),
                #      ('transection_type', '=',
                #       self.env['transection.type'].search([('name', '=ilike', 'Transfer To Department%')]).id)])
                branch_repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Transfer To Branch%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To Branch%')]).id)])
                dept_repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Transfer To Department%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To Department%')]).id)])


                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                # order_id = self.env['field.service'].search([('id', 'in', val.service_order_id.ids)])
                log_lists = {}

                if val.destination_type.id == branch_repair_status.id:
                    # HO to other branch
                    if val.branch_id.is_head_office and not val.transfer_to_branch.is_head_office:
                        log_lists = {
                            'csc_transfer_received_by': self.env.user.id,
                            'csc_transfer_received_by_name': self.env.user.partner_id.name,
                            'csc_transfer_received_no': val.name,
                            'csc_transfer_received_date': datetime.now(),
                            'transfer_status': val.state
                        }
                    # other branch to HO
                    if not val.branch_id.is_head_office and val.transfer_to_branch.is_head_office:
                        log_lists = {
                            'ho_transfer_received_by': self.env.user.id,
                            'ho_transfer_received_by_name': self.env.user.partner_id.name,
                            'ho_transfer_received_no': val.name,
                            'ho_transfer_received_date': datetime.now(),
                            'transfer_status': val.state
                        }
                    if val.transfer_to_branch == log_ids.service_order_id.so_created_branch:
                        log_ids.write({
                            'is_pending': False,
                        })

                if val.destination_type.id == dept_repair_status.id:
                    log_lists = {
                        'transfer_received_from_dept_by_user_id': self.env.user.id,
                        'transfer_received_from_dept_by_user_name': self.env.user.partner_id.name,
                        'transfer_received_by_dept_date_time': datetime.now(),
                        'transfer_status': val.state
                    }
                for log in log_ids:
                    log.write(log_lists)

            if val.qa_transfer:
                transfer_to_qc_dept = self.env['repair.status'].search([('repair_status', '=ilike', 'Transfer To QC Department%'),
                     ('transection_type', '=',
                      self.env['transection.type'].search([('name', '=ilike', 'Transfer To QC%')]).id)])
                # log_ids = self.env['service.transaction.log'].search([('service_order_id', 'in', val.service_order_id.ids)])
                if val.destination_type.id == transfer_to_qc_dept.id:
                    if log_ids:
                        log_ids.write({
                            'qc_received_by': self.env.user.id,
                            'qc_received_by_name': self.env.user.partner_id.name,
                            'qc_received_date_time': datetime.now(),
                            'transfer_status': val.state
                        })

            transfer_to_delivery_dept = self.env['repair.status'].search(
                [('repair_status', '=ilike', 'Transfer To Delivery Department%'),
                 ('transection_type', '=',
                  self.env['transection.type'].search([('name', '=ilike', 'Transfer To Delivery%')]).id)])

            if val.destination_type.id == transfer_to_delivery_dept.id and val.qa_transfer:
                # log_ids = self.env['service.transaction.log'].search(
                #     [('service_order_id', 'in', val.service_order_id.ids)])
                if log_ids:
                    log_ids.write({
                        'csc_received_from_qc_date_time': datetime.now(),
                        'transfer_status': val.state
                    })
            if val.qa_return_transfer_flag:
                if log_ids:
                    log_ids.write({
                        'qa_return_received_date_time': datetime.now(),
                        'transfer_status': val.state
                    })
        return res