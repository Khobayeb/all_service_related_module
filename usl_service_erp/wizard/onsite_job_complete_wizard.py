from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class OnsiteJobCompleteWizard(models.TransientModel):
    _name = 'onsite.job.complete.wizard'
    _description = 'Onsite Job Complete Wizard'

    reason = fields.Selection([
        ('part_req', 'Part In-Transit'),
        ('need_time', 'Continuous Repair'),
        ('pickup_delivery', 'Pickup Delivery Request')], string="Reason")
    service_order_id = fields.Many2one('field.service', string="Service Order")
    assign_line_id = fields.Many2one('onsite.engr.assign.line')
    onsite_job_id = fields.Many2one('onsite.engr.board')
    remarks = fields.Text(string="Remarks")

    def action_submit(self):
        diagnosis_repair_line = self.env['diagnosis.repair.lines'].sudo().search(
            [('onsite_job_id', '=', self.onsite_job_id.id)], limit=1)
        if self.reason == 'pickup_delivery':
            initial_state = self.env['repair.status'].search(
                [('repair_status', '=like', 'Initial%'),
                 ('transection_type', '=', self.env['transection.type'].search(
                     [('name', '=like', 'Create%')]).id)])
            service_type = self.env['service.type'].sudo().search([('is_logistic', '=', True)],limit=1)
            self.service_order_id.write({
                                'service_type': service_type.id,
                                'state': 'draft',
                                'repair_status1': initial_state.id,
                                'converted_from_onsite_service': True,
                            })
            # Creating Log for the converted Service Order
            self.env['service.transaction.log'].create({
                'service_order_id': self.service_order_id.id
            })
            placeholder = diagnosis_repair_line.diagnosis_status
            diagnosis_repair_line.write({'diagnosis_status_placeholder': placeholder})
            diagnosis_repair_line.write({'diagnosis_status': 'forwarded'})

        if self.reason == 'part_req' or self.reason == 'need_time':
            placeholder = diagnosis_repair_line.diagnosis_status
            diagnosis_repair_line.write({'diagnosis_status_placeholder': placeholder})
            diagnosis_repair_line.write({'diagnosis_status': 'day_halted'})

        self.assign_line_id.unfinished_service_reason = self.reason
        self.onsite_job_id.state = 'delivered'


