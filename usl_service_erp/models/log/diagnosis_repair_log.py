# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError
from odoo.fields import first


class DiagnosisRepairLog(models.Model):
    _name = "diagnosis.repair.log"
    _description = 'Diagnosis Repair Log'


    service_order_id = fields.Many2one('field.service')
    diagnosis_id = fields.Many2one('diagnosis.repair')
    repair_status_id = fields.Many2one('repair.status')
    repair_status_name = fields.Char()

    diagnosis_by = fields.Many2one('res.users')
    diagnosis_by_name = fields.Char()
    diagnosis_date_time = fields.Datetime()

    repair_by = fields.Many2one('res.users')
    repair_by_name = fields.Char()
    repair_date_time = fields.Datetime()

    add_parts_id = fields.Many2one('add.part')
    pending_parts = fields.Many2one('product.product')
    pending_parts_name = fields.Text()

    parts_query_no = fields.Char()
    parts_query_date_time = fields.Datetime()
    price_quotation_sent_date = fields.Datetime()  # (?)
    price_quotation_sent_by_dept_date = fields.Datetime()  # (?)
    price_quotation_sent_to_cx_date_time = fields.Datetime()

    diagnosis_cancel_by = fields.Many2one('res.users')
    diagnosis_cancel_by_name = fields.Char()
    diagnosis_cancel_reason = fields.Text()
    diagnosis_cancel_date_time = fields.Datetime()

    diagnosis_complete_by = fields.Many2one('res.users')
    diagnosis_complete_by_name = fields.Char()
    diagnosis_complete_date_time = fields.Datetime()


#
# class DiagnosisLog(models.Model):
#     _inherit = 'diagnosis.repair'
#
#     def create(self, vals_list):
#         results = super(DiagnosisLog, self).create(vals_list)
#         for rec in results:
#             exist_diagnosis_log_id = self.env['diagnosis.repair.log'].search([('service_order_id', '=', rec.order_id.id)])
#             if not exist_diagnosis_log_id:
#                 self.env['diagnosis.repair.log'].create({
#                     'service_order_id': rec.order_id.id,
#                     'diagnosis_id': rec.id,
#                     'repair_status_id': rec.repair_status_id.id,
#                     'repair_status_name': rec.repair_status_id.repair_status,
#
#                 })
#             pass