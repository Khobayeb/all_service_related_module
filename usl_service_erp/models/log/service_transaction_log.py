# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError
from odoo.fields import first


class ServiceTransactionLog(models.Model):
    _name = "service.transaction.log"
    _description = 'Service Transaction Log'

    service_order_id = fields.Many2one('field.service')
    service_type = fields.Many2one('service.type')
    repeated_time_in_last_30_days = fields.Float()
    # item receive
    item_receive_id = fields.Many2one('stock.picking')
    receive_by = fields.Many2one('res.users')
    receive_by_name = fields.Char()
    receive_date = fields.Datetime()
    # order transfer
    transfer_to_dept_date_time = fields.Datetime()
    transfer_to_dept_id = fields.Many2one('operating.unit')
    transfer_to_dept_id_name = fields.Char()
    transfer_received_from_dept_by_user_id = fields.Many2one('res.users')
    transfer_received_from_dept_by_user_name = fields.Char()
    transfer_received_by_dept_date_time = fields.Datetime()
    transfer_from_dept_id = fields.Many2one('operating.unit')
    transfer_from_dept_id_name = fields.Char()
    transfer_from_dept_by = fields.Many2one('res.users')
    transfer_from_dept_by_name = fields.Char()
    transfer_from_dept_date_time = fields.Datetime()

    dept_received_date_time = fields.Datetime()
    order_transfer_id = fields.Many2one('stock.picking')
    # CSC to HO
    csc_transfer_by = fields.Many2one('res.users')
    csc_transfer_by_name = fields.Char()
    csc_transfer_no = fields.Char()
    csc_transfer_date = fields.Datetime()
    ho_transfer_received_by = fields.Many2one('res.users')
    ho_transfer_received_by_name = fields.Char()
    ho_transfer_received_no = fields.Char()
    ho_transfer_received_date = fields.Datetime()
    # csc_transfer_delay = fields.Integer()
    # HO to CSC
    ho_transfer_by = fields.Many2one('res.users')
    ho_transfer_by_name = fields.Char()
    ho_transfer_no = fields.Char()
    ho_transfer_date = fields.Datetime()
    csc_transfer_received_by = fields.Many2one('res.users')
    csc_transfer_received_by_name = fields.Char()
    csc_transfer_received_no = fields.Char()
    csc_transfer_received_date = fields.Datetime()
    # ho_transfer_delay = fields.Integer()
    is_pending = fields.Boolean(default=False) # SO Transfer To "SO Created Branch" After Repair, Is Pending?

    # assign engineer
    assign_engineer_id = fields.Many2one('assign.engineer.details')
    assign_to_engineer_by = fields.Many2one('res.users')
    assign_to_engineer_by_name = fields.Char()
    assign_to_engineer_date = fields.Datetime()
    assign_engineer_name = fields.Many2many('res.users', 'assign_engineer_name_rels')
    assign_engineer_user_name = fields.Text()

    # Diagnosis and Repair
    diagnosis_engineer_location = fields.Many2one('res.branch')
    diagnosis_engineer_location_name = fields.Char()
    diagnosis_id = fields.Many2one('diagnosis.repair')
    diagnosis_line_ids = fields.Many2many('diagnosis.repair.lines', 'diagnosis_line_log_rels')
    engineers_id = fields.Many2many('res.users', 'diagnosis_engineers_ids')
    engineers_name = fields.Text()
    symptoms_id = fields.Many2many('symptoms.type', 'diagnosis_symptoms_rels')
    symptoms_name = fields.Text()
    transfer_status = fields.Char()  # HO transfer picking state

    #****** after completing diagnosis repair log need to remove those fields****************
    diagnosis_by = fields.Many2one('res.users')
    diagnosis_by_name = fields.Char()
    diagnosis_date_time = fields.Char()
    pending_parts = fields.Many2many('product.product', 'pending_parts_rels')
    pending_parts_name = fields.Text()
    repair_by = fields.Many2one('res.users')
    repair_by_name = fields.Char()
    repair_date_time = fields.Char()
    repair_status_id = fields.Many2one('repair.status')
    repair_status_name = fields.Char()
    engineer_observation = fields.Char()
    # ****** after completing diagnosis repair log need to remove those fields****************

    send_to_ready_for_qc_by = fields.Many2one('res.users')
    send_to_ready_for_qc_by_name = fields.Char()
    send_to_ready_for_qc_by_dept_name = fields.Char()
    send_to_ready_for_qc_date_time = fields.Datetime()
    add_parts_id = fields.Many2many('add.part', 'add_parts_log_rels')
    parts_query_no = fields.Char()
    parts_query_date_time = fields.Char()
    price_quotation_no = fields.Char()
    price_quotation_sent_date = fields.Char()  # (?)
    price_quotation_sent_by_dept_date = fields.Datetime()  # (?)
    price_quotation_sent_to_cx_date_time = fields.Datetime()
    diagnosis_cancel_by = fields.Many2one('res.users')
    diagnosis_cancel_by_name = fields.Char()
    diagnosis_cancel_reason = fields.Text()
    diagnosis_cancel_date_time = fields.Datetime()
    product_return_to_customer_date = fields.Datetime()
    product_return_to_customer_by = fields.Many2one('res.users')
    product_return_to_customer_by_name = fields.Char()
    product_return_reason = fields.Text()  # product return to customer (repair status)
    return_transfer_id = fields.Many2one('stock.picking')
    return_approval_sending_date_time = fields.Datetime()
    return_approve_by = fields.Many2one('res.users')
    return_approve_by_name = fields.Char()
    return_approve_date_time = fields.Datetime()
    person_Id_who_communicate_with_customer = fields.Many2one('res.users')
    person_name_who_communicate_with_customer = fields.Char()

    # repair_at_location
    # Qa transfer
    transfer_to_qa = fields.Many2one('stock.picking')
    qc_received_by = fields.Many2one('res.users')
    qc_received_by_name = fields.Char()
    qc_received_date_time = fields.Datetime()

    #QA Return transfer
    send_back_to_dept_date_time = fields.Datetime()
    qa_return_received_date_time = fields.Datetime()


    # Quality Assurance
    sent_to_qc_date_time = fields.Datetime()
    qc_engineer_name = fields.Many2one('res.users')
    qc_passed_date_time = fields.Datetime()
    qc_failed_date_time = fields.Datetime()
    qa_return_date = fields.Datetime()
    qa_return_reason = fields.Text()
    qa_cancel_date = fields.Datetime()
    qa_cancel_reason = fields.Text()
    qa_return_received_by_dept_date = fields.Datetime()
    qc_fail_reason = fields.Text()
    qc_sent_to_csc_date_time = fields.Datetime()
    csc_received_from_qc_date_time = fields.Datetime()
    qa_remarks = fields.Text()

    # qa engineer assign
    qa_assign_engineer_id = fields.Many2one('assign.qa.engineer')
    qa_engineer_assign_by = fields.Many2one('res.users')
    qa_engineer_assign_by_name = fields.Char()
    qa_engineer_assign_date_time = fields.Datetime()
    qa_engineer_ids = fields.Many2many('res.users')
    qa_engineers_name = fields.Text()


    customer_consent_date_time = fields.Char()
    customer_consent_approval_date = fields.Datetime()
    purchase_approval_raise_by = fields.Many2one('res.users')
    purchase_approval_raise_by_name = fields.Char()
    purchase_approval_date = fields.Char()
    purchase_approval_approve_by = fields.Many2one('res.users')
    purchase_approval_approve_by_name = fields.Char()
    purchase_approval_approve_date = fields.Char()
    part_claim_order_number = fields.Char()
    parts_order_requester = fields.Many2one('res.users')
    parts_order_requester_name = fields.Char()
    parts_order_claim_date = fields.Char()
    parts_received_date = fields.Char()
    consumed_parts = fields.Many2many('product.product', 'consume_parts_rels')
    consumed_parts_name = fields.Text()
    eta = fields.Date()
    repair_tat_ready_for_qc = fields.Date()
    repair_tat_ready_for_delivery = fields.Date()
    qc_tat = fields.Integer()
    qc_to_csc_tat = fields.Integer()
    tat_failure_reasons = fields.Text()

    # so delivery to customer
    so_ready_to_delivery_date_time = fields.Datetime()
    so_delivery_id = fields.Many2one('stock.picking')
    so_delivery_no = fields.Char()
    so_delivery_by = fields.Many2one('res.users')
    so_delivery_by_name = fields.Char()
    so_delivery_date = fields.Datetime()
    so_delivery_location = fields.Char()
    so_delivery_note = fields.Text()
    # delivery_tat_from_repair_date = fields.Datetime()
    # delivery_tat_from_so_date = fields.Datetime()
    # age_from_ready_to_delivery = fields.Integer()

    # invoice and collection
    customer_advance_pay_amount = fields.Float()
    service_order_invoice_no = fields.Char()
    service_order_invoice_date = fields.Date()
    service_order_invoice_generated_by = fields.Many2one('res.users')
    service_order_invoice_generated_by_name = fields.Char()
    service_order_invoice_approve_by = fields.Many2one('res.users')
    service_order_invoice_approve_by_name = fields.Char()
    service_order_invoice_approve_date = fields.Datetime()
    service_charge = fields.Float()
    total_parts_bill = fields.Float()
    total_received_amount = fields.Float()
    discount_amount = fields.Float()

    #Pickup and Delivery
    pickup_and_delivery_id = fields.Many2one('pickup.delivery.board')
    logistic_collect_by = fields.Many2one('res.users')
    logistic_collect_by_name = fields.Char()
    logistic_collect_date_time = fields.Datetime()
    pickup_handover_to_csc_date_time = fields.Datetime()

    #*************** Need to work on those field*********************
    # QMS token
    qms_token = fields.Char()

    # CSAT score
    # csat_score
    # reason_behind_dsat
    # survey_call_by
    # survey_date

    product_sales_date_as_per_STBL_erp = fields.Datetime()
    collection_id_logistic_support = fields.Char()
    assign_for_collection_date = fields.Datetime()
    collection_date = fields.Datetime()
    collection_by = fields.Many2one('res.users')
    collection_by_name = fields.Char()
    handover_to_csc_date = fields.Datetime()
    collection_note = fields.Text()
    remarks = fields.Text()

    #*************** Need to work on those field*********************


class InheritServiceOrderLog(models.Model):
    _inherit = 'field.service'

    @api.model
    def create(self, vals_list):
        res = super(InheritServiceOrderLog, self).create(vals_list)
        self.env['service.transaction.log'].create({
            'service_order_id': res.id,
            'service_type': res.service_type.id
        })
        return res

    def write(self, vals):
        res = super(InheritServiceOrderLog, self).write(vals)
        for rec in self:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.id)])
            if log_id:
                log_id.write({
                    'repair_status_id': rec.repair_status1.id,
                    'repair_status_name': rec.repair_status1.repair_status
                })
            if rec.is_re_claimed:
                if log_id:
                    log_id.write({
                        'repeated_time_in_last_30_days': rec.reclaim_count,
                    })

        return res

    # def action_confirm(self):
    #     res = super(InheritServiceOrderLog, self).action_confirm()
    #     log_id = self.env['service.transaction.log'].search([('service_order_id', '=', self.id)])
    #     if log_id:
    #         log_id.write({
    #             'receive_by': self.env.user.id,
    #             'receive_by_name': self.env.user.partner_id.name,
    #             'receive_date': datetime.now(),
    #             'repair_status_id': self.repair_status1.id,
    #             'repair_status_name': self.repair_status1.repair_status
    #         })
    #     handed_over_pickup = self.env['pickup.delivery.board'].search(
    #         [('service_order', '=', self.id), ('state', '=', 'handover_requested')], limit=1)
    #     if handed_over_pickup:
    #         log_id.write({
    #             'pickup_handover_to_csc_date_time': datetime.now(),
    #         })
    #     return res



class InheritAssignEngineerDetailsLog(models.Model):
    _inherit = 'assign.engineer.details'


    @api.model
    def create(self, vals_list):
        results = super(InheritAssignEngineerDetailsLog, self).create(vals_list)
        for rec in results:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            engineer_ids = []
            if rec.assign_engineer_lines_ids.mapped('engineer_name'):
                engineer_ids = [line.engineer_name.id for line in rec.assign_engineer_lines_ids]
            # engineer_name = f"{', '.join(line.engineer_name.partner_id.name for line in rec.assign_engineer_lines_ids)}"
            engineer_name = rec.assign_engineer_lines_ids.engineer_name.partner_id.mapped('name')

            if log_id:
                log_id.write({
                    'assign_engineer_id': rec.id,
                    'assign_to_engineer_by': self.env.user.id,
                    'assign_to_engineer_by_name': self.env.user.partner_id.name,
                    'assign_to_engineer_date':datetime.now(),
                    'assign_engineer_name': engineer_ids,
                    'assign_engineer_user_name': engineer_name,
                })
        return results


    def write(self, vals):
        res = super(InheritAssignEngineerDetailsLog, self).write(vals)
        log_id = self.env['service.transaction.log'].search([('service_order_id', '=', self.order_id.id)])
        engineer_ids = []
        # if self.assign_engineer_lines_ids.mapped('engineer_name'):
        #     # engineer_ids = [line.engineer_name.id if line.engineer_name else '' for line in self.assign_engineer_lines_ids]
        #     engineer_ids.append(self.assign_engineer_lines_ids.mapped('engineer_name').ids)
        # # engineer_name = f"{', '.join(line.engineer_name.partner_id.name for line in self.assign_engineer_lines_ids)}"
        # engineer_name = self.assign_engineer_lines_ids.engineer_name.partner_id.mapped('name')

        # Filter out records where engineer_name is blank
        valid_engineer_lines = self.assign_engineer_lines_ids.filtered(lambda l: l.engineer_name)

        # Extract engineer IDs and names from valid records
        engineer_ids = valid_engineer_lines.mapped('engineer_name').ids
        engineer_name = valid_engineer_lines.mapped('engineer_name.partner_id.name')

        # Handle empty cases
        if log_id:
            log_id.write({
                'assign_to_engineer_by': self.env.user.id,
                'assign_to_engineer_by_name': self.env.user.partner_id.name,
                'assign_to_engineer_date': datetime.now(),
                'assign_engineer_name': engineer_ids if engineer_ids else False,  # Store False if empty
                'assign_engineer_user_name': ", ".join(engineer_name) if engineer_name else '',
                # Store empty string if no names
            })


class InheritDiagnosisRepairLog(models.Model):
    _inherit = 'diagnosis.repair'


    def create(self, vals_list):
        results = super(InheritDiagnosisRepairLog, self).create(vals_list)
        for rec in results:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            if log_id and results:
                line_ids = [line.id for line in rec.diagnosis_repair_lines_ids]
                engineers_id = [line.engineer.id for line in rec.diagnosis_repair_lines_ids if line.engineer]
                engineers_name = ", ".join(
                    line.engineer.partner_id.name
                    for line in rec.diagnosis_repair_lines_ids
                    if line.engineer and line.engineer.partner_id and line.engineer.partner_id.name
                )
                symptoms_ids = [(6, 0, [line.symptoms.id for line in rec.diagnosis_repair_lines_ids if line.symptoms])]
                symptoms_name = ", ".join(
                    line.symptoms.symptom
                    for line in rec.diagnosis_repair_lines_ids
                    if line.symptoms and line.symptoms.symptom
                )

                log_id.write({
                    'diagnosis_id': rec.id,
                    'diagnosis_line_ids': [(6, 0, line_ids)],  # Many2many format
                    'diagnosis_engineer_location': rec.branch_location_id.id if rec.branch_location_id else None,
                    'diagnosis_engineer_location_name': rec.branch_location_id.name if rec.branch_location_id else '',
                    'engineers_id': [(6, 0, engineers_id)],  # Many2many format
                    'engineers_name': engineers_name,
                    'symptoms_id': symptoms_ids,  # Many2many format
                    'symptoms_name': symptoms_name,
                })

        return results

    def write(self, vals):
        res = super(InheritDiagnosisRepairLog,  self).write(vals)
        for rec in self:
            repair_status_id = self.env['repair.status'].search([('id', '=', rec.repair_status_id.id)])
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            # if repair_status_id.repair_status == 'Under Diagnosis':
            #     if log_id:
            #         log_id.write({
            #             'diagnosis_by': self.env.user.id,
            #             'diagnosis_by_name': self.env.user.partner_id.name,
            #             'diagnosis_date_time': datetime.now(),
            #             'repair_status_id': rec.repair_status_id.id,
            #             'repair_status_name': rec.repair_status_id.repair_status
            #         })
            # if repair_status_id.repair_status == 'Under Repair':
            #     if log_id:
            #         log_id.write({
            #             'repair_by': self.env.user.id,
            #             'repair_by_name': self.env.user.partner_id.name,
            #             'repair_date_time': datetime.now(),
            #             'repair_status_id': rec.repair_status_id.id,
            #             'repair_status_name': rec.repair_status_id.repair_status
            #         })
            if repair_status_id.repair_status == 'Ready For QC':
                if log_id:
                    log_id.write({
                        'send_to_ready_for_qc_by': self.env.user.id,
                        'send_to_ready_for_qc_by_name': self.env.user.partner_id.name,
                        'send_to_ready_for_qc_date_time': datetime.now(),
                        'repair_status_id': rec.repair_status_id.id,
                        'repair_status_name': rec.repair_status_id.repair_status
                    })
            # if rec.add_part_line and repair_status_id.repair_status in ('Under Diagnosis', 'Under Repair'):
            #     product_ids = [line_id.part_id.id  for line_id in rec.add_part_line if line_id.consume_qty == 0]
            #     product_name = f"{', '.join(line_id.part_id.product_tmpl_id.name  for line_id in rec.add_part_line if line_id.consume_qty == 0)}"
            #     part_ids = [line_id.id  for line_id in rec.add_part_line]
            #     if log_id:
            #         log_id.write({
            #             'pending_parts': product_ids,
            #             'pending_parts_name': product_name,
            #             'add_parts_id': part_ids
            #         })

            # for line in rec.diagnosis_repair_lines_ids:
            #     if line.diagnosis_status == 'cancel' and repair_status_id.repair_status in ('Canceled/Delivered'):
            #         if log_id:
            #             log_id.write({
            #                 'diagnosis_cancel_by': self.env.user.id,
            #                 'diagnosis_cancel_by_name': self.env.user.partner_id.name,
            #                 'diagnosis_cancel_date_time': datetime.now(),
            #                 'diagnosis_cancel_reason': line.diagnosis_reason,
            #             })

            if rec.consume_item_ids:
                item_ids = [line.product_id.id for line in rec.consume_item_ids if line.return_qty == 0]
                item_name = f"{','.join(line.product_id.product_tmpl_id.name for line in rec.consume_item_ids if line.return_qty == 0)}"
                if log_id:
                    log_id.write({
                        'consumed_parts': item_ids,
                        'consumed_parts_name': item_name
                    })
        return res

    def action_agree(self):
        res = super(InheritDiagnosisRepairLog, self).action_agree()
        log_id = self.env['service.transaction.log'].search([('service_order_id', '=', self.order_id.id)])
        if log_id:
            log_id.write({
                'customer_consent_date_time': datetime.now(),
                'price_quotation_sent_to_cx_date_time': datetime.now(),
                'person_Id_who_communicate_with_customer': self.env.user.id,
                'person_name_who_communicate_with_customer': self.env.user.partner_id.name,
            })
        return res



class InheritAssignQAEngineerLog(models.Model):
    _inherit = 'assign.qa.engineer'

    @api.model
    def create(self, vals_list):
        results = super(InheritAssignQAEngineerLog, self).create(vals_list)
        for rec in results:
            log_id = self.env['service.transaction.log'].search([
                ('service_order_id', '=', rec.order_id.id)
            ], limit=1)

            # collect only valid engineer ids
            engineer_ids = [
                line.engineer_name.id
                for line in rec.assign_qa_engineer_lines_ids
                if line.engineer_name
            ]

            # join only valid engineer partner names
            engineers_name = ", ".join(
                line.engineer_name.partner_id.name
                for line in rec.assign_qa_engineer_lines_ids
                if line.engineer_name and line.engineer_name.partner_id and line.engineer_name.partner_id.name
            )

            if log_id:
                log_id.write({
                    'qa_assign_engineer_id': rec.id,
                    'qa_engineer_assign_by': self.env.user.id,
                    'qa_engineer_assign_by_name': self.env.user.partner_id.name,
                    'qa_engineer_assign_date_time': datetime.now(),
                    'qa_engineer_ids': [(6, 0, engineer_ids)],  # Many2many safe update
                    'qa_engineers_name': engineers_name
                })
        return results


class InheritQualityAssuranceLog(models.Model):
    _inherit = 'quality.assurance'


    def write(self, vals):
        res = super(InheritQualityAssuranceLog, self).write(vals)
        for rec in self:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.order_id.id)])
            for qa_line in rec.qa_details_ids:
                if qa_line.qa_status == 'complete':
                    if log_id:
                        log_id.write({
                            'qc_passed_date_time': datetime.now(),
                            'qa_remarks': qa_line.qa_remarks
                        })
                elif qa_line.qa_status == 'cancel':
                    if log_id:
                        log_id.write({
                            'qc_failed_date_time': datetime.now(),
                            'qa_cancel_reason':qa_line.qc_failed_reason.name,
                            'qa_remarks': qa_line.qa_remarks
                        })
                elif qa_line.qa_status == 'qa_return':
                    if log_id:
                        log_id.write({
                            'qa_return_date': datetime.now(),
                            'qa_return_reason': qa_line.qc_failed_reason.name,
                            'qa_remarks': qa_line.qa_remarks
                        })

            # if rec.repair_status_id.repair_status in ('Ready To Deliver'):
            if rec.repair_status_id.repair_status == 'Ready To Deliver':
                if log_id:
                    log_id.write({
                        'so_ready_to_delivery_date_time': datetime.now()
                    })
        return res


class AccountMoveLog(models.Model):
    _inherit = 'account.move'


    def _safe_message_subscribe(self, partner_ids):
        """Safely subscribe partners without creating duplicate followers"""
        if not partner_ids:
            return True
        
        # Convert to list if it's not already
        if not isinstance(partner_ids, list):
            partner_ids = [partner_ids]
        
        # Filter out any None or False values
        partner_ids = [pid for pid in partner_ids if pid]
        
        if not partner_ids:
            return True
        
        # Check existing followers to avoid duplicates
        existing_followers = self.env['mail.followers'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('partner_id', 'in', partner_ids)
        ])
        
        # Get partners that are not already following
        existing_partner_ids = existing_followers.mapped('partner_id.id')
        new_partner_ids = [pid for pid in partner_ids if pid not in existing_partner_ids]
        
        # Only subscribe new partners
        if new_partner_ids:
            return self.message_subscribe(partner_ids=new_partner_ids)
        
        return True

    def create(self, vals_list):
        results = super(AccountMoveLog, self).create(vals_list)
        for res in results:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', res.so_number.id)])
            if log_id:
                log_id.write({
                    'service_order_invoice_generated_by': self.env.user.id,
                    'service_order_invoice_generated_by_name': self.env.user.partner_id.name
                })

        return results

    # def write(self, vals):
    #     res = super(AccountMoveLog, self).write(vals)
    #     received_amount=0
    #     for rec in self:
    #         log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.so_number.id)])
    #         if log_id:
    #             received_amount += (rec.amount_total - rec.amount_residual)
    #             log_id.write({
    #                 'total_received_amount': received_amount,
    #             })
    #             pass
    #     return res

    def write(self, vals):
        res = super().write(vals)
        received_amount =  0.0
        for rec in self:
            if not rec.so_number:
                continue

            log = self.env['service.transaction.log'].search([('service_order_id', '=', rec.so_number.id)],limit=1)
            if not log:
                continue
            invoices = self.env['account.move'].search([('so_number', '=', rec.so_number.id),('state', 'in', ['draft', 'posted']), ('move_type', '=', 'out_invoice'),])

            if invoices:
                received_amount = sum(inv.amount_total - inv.amount_residual for inv in invoices)
            else:
                received_amount = 0.0

            log.write({
                'total_received_amount': received_amount,
            })

        return res

    def action_post(self):
        res = super(AccountMoveLog, self).action_post()
        for rec in self:
            log_id = self.env['service.transaction.log'].search([('service_order_id', '=', rec.so_number.id)])
            if log_id:

                service_charge = 0
                discount_amount = 0
                total_parts_bill = 0
                received_amount = 0
                for line in rec.invoice_line_ids:
                    if line.product_id.type == 'service':
                        service_charge += line.price_subtotal
                        discount_amount += (line.price_unit - line.price_subtotal)
                    else:
                        total_parts_bill += line.price_subtotal
                        discount_amount += (line.price_unit - line.price_subtotal)
                received_amount += (rec.amount_total - rec.amount_residual)

                log_id.write({
                    'service_order_invoice_no': rec.name,
                    'service_order_invoice_date': rec.invoice_date,
                    'service_order_invoice_approve_by': self.env.user.id,
                    'service_order_invoice_approve_by_name': self.env.user.partner_id.name,
                    'service_order_invoice_approve_date': datetime.now(),
                    'service_charge': service_charge,
                    'total_parts_bill': total_parts_bill,
                    'total_received_amount': received_amount,
                    'discount_amount': discount_amount
                })
        return res