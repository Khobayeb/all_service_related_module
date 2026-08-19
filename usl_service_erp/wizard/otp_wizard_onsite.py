from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import random
import requests, re
from datetime import datetime


class OtpWizard(models.TransientModel):
    _name = 'otp.wizard.onsite'
    _description = 'OTP Wizard'

    pickup_delivery_board_id = fields.Many2one('onsite.engr.board')
    customer_id = fields.Many2one('res.partner', string="Customer Name")
    alt_partner = fields.Char(string="Name")
    mobile = fields.Char("Mobile No")
    alt_mobile = fields.Char("Mobile No")
    is_alt = fields.Boolean(string="Alternate Person?", default=False)
    otp = fields.Char(string="OTP")
    show_otp_field = fields.Boolean(default=False)
    otp_sent = fields.Boolean(default=False)
    otp_lifespan = fields.Integer()
    max_otp_attempt = fields.Integer()
    status_log_success = fields.Char(string="Warning", readonly=1)
    status_log_error = fields.Char(string="Warning", readonly=1)
    service_order_id = fields.Many2one('field.service')
    onsite_eng_remarks = fields.Char()

    def action_send_otp(self):
        self.status_log_error = False

        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        otp_logs_today = self.env['otp.log.onsite'].search_count([
            ('service_order_id', '=', self.service_order_id.id),
            ('time', '>=', today_start)
        ])

        if otp_logs_today >= self.max_otp_attempt and otp_logs_today != 0:
            self.service_order_id.block_reason = 'OTP Verification Failure'
            self.service_order_id.is_blocked = True
            self.status_log_success = False
            self.status_log_error = 'You have exceeded the maximum number of OTP requests!. Please contact the administration.'

            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Verification'),
                'res_model': 'otp.wizard.onsite',
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.view_otp_wizard_onsite_form').id,
                'res_id': self.id,
                'target': 'new',
                'context': {
                    'pickup_delivery_board_id': self.id,
                    'default_customer_id': self.customer_id.id,
                    'default_mobile': self.mobile,
                }
            }
        elif self.service_order_id.is_blocked:
            self.status_log_error = 'You have exceeded the maximum number of OTP requests!. Please contact the administration.'
            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Verification'),
                'res_model': 'otp.wizard.onsite',
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.view_otp_wizard_onsite_form').id,
                'res_id': self.id,
                'target': 'new',
                'context': {
                    'pickup_delivery_board_id': self.id,
                    'default_customer_id': self.customer_id.id,
                    'default_mobile': self.mobile,
                }
            }

        else:
            self.show_otp_field = True
            api_url = self.env['ir.config_parameter'].sudo().get_param('sms_api_key')
            if not api_url:
                raise UserError(_("API URL not configured. Please set it in system parameters named as 'sms_api_key'"))

            otp = random.randint(1000, 9999)

            customer = self.alt_partner if self.is_alt else self.customer_id.name

            if not customer:
                raise UserError(_("Please provide a name!"))

            mobile_number = self.alt_mobile if self.is_alt else self.mobile
            if not mobile_number:
                raise ValidationError(_("Please provide a mobile number."))
            if len(mobile_number) != 11:
                raise ValidationError(
                    _("Please enter a valid mobile number."))

            message = f"Dear {customer}, Your OTP for verification is {otp}"
            formatted_url = api_url.format(mobile_number, message)

            try:
                response = requests.get(formatted_url)
                if response.status_code == 200:
                    self.otp_sent = True
                    self.status_log_success = 'OTP has been Sent!'
                elif response.status_code != 200:
                    raise UserError(_("Failed to send OTP. Please try again."))
            except requests.RequestException as e:
                raise UserError(_("An error occurred while sending the OTP: %s") % e)

            if not self.is_alt:
                self.env['otp.log.onsite'].create({
                    'customer_id': self.customer_id.id,
                    'mobile': mobile_number,
                    'otp': otp,
                    'time': datetime.now(),
                    'service_order_id': self.service_order_id.id,
                })
            elif self.is_alt:
                self.env['otp.log.onsite'].create({
                    'alt_partner': self.alt_partner,
                    'mobile': self.alt_mobile,
                    'otp': otp,
                    'time': datetime.now(),
                    'service_order_id': self.service_order_id.id,
                })

            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Verification'),
                'res_model': 'otp.wizard.onsite',
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.view_otp_wizard_onsite_form').id,
                'res_id': self.id,
                'target': 'new',
                'context': {
                    'pickup_delivery_board_id': self.id,
                    'default_customer_id': self.customer_id.id,
                    'default_mobile': self.mobile,
                }
            }

    def action_verify_otp(self):
        self.ensure_one()
        self.status_log_success = False
        self.status_log_error = False

        if not self.otp_sent:
            raise ValidationError("Please send a request for OTP verification first!")

        mobile_number = self.alt_mobile if self.is_alt else self.mobile
        partner_field = 'alt_partner' if self.is_alt else 'customer_id'

        otp_log = self.env['otp.log.onsite'].search([
            (partner_field, '=', self.alt_partner if self.is_alt else self.customer_id.id),
            ('mobile', '=', mobile_number)
        ], order="id desc", limit=1)

        current_time = datetime.now()
        otp_time = otp_log.time
        time_difference_seconds = (current_time - otp_time).total_seconds()

        if self.otp != otp_log.otp:
            raise ValidationError(_("Invalid OTP. Please enter the correct OTP."))

        elif time_difference_seconds < self.otp_lifespan:
            # Update state and create repair record upon successful OTP verification
            self.pickup_delivery_board_id.state = 'job_start'

            # Find the repair status related to 'Under Diagnosis'
            repair_status = self.env['repair.status'].sudo().search([
                ('transection_type', '=', self.env['transection.type'].sudo().search([
                    ('name', 'ilike', 'Under Diagnosis%')
                ], limit=1).id)
            ], limit=1)

            # Update the repair status of the service order
            self.pickup_delivery_board_id.service_order.repair_status1 = repair_status.id

            existing_diagnosis = self.env['diagnosis.repair'].sudo().search([
                ('order_id', '=', self.service_order_id.id),('is_onsite_service', '=', True)], limit=1)
            if existing_diagnosis:
                existing_engineer_ids = existing_diagnosis.diagnosis_repair_lines_ids.mapped('engineer.id')
                existing_line_ids = existing_diagnosis.diagnosis_repair_lines_ids.ids
                max_id = max(existing_line_ids)
                max_id_object = self.env['diagnosis.repair.lines'].sudo().search([('id', '=', max_id)])
                if max_id_object.diagnosis_status_placeholder == 'progress':
                    new_line_state = 'pending'
                elif max_id_object.diagnosis_status_placeholder == 'repair_progress':
                    new_line_state = 'diagnosis_complete'
                elif max_id_object.diagnosis_status_placeholder == 'forwarded':
                    new_line_state = 'pending'
                else:
                    new_line_state = max_id_object.diagnosis_status_placeholder

                if self.env.user.id not in existing_engineer_ids:
                    line_vals = []
                    for line in self.pickup_delivery_board_id.service_order.symptoms_lines_ids:
                        vals = {
                            'symptoms': line.symptoms.id,
                            'engineer': self.env.user.id,
                            'diagnosis_status': new_line_state,
                            'onsite_job_id': self.pickup_delivery_board_id.id,
                            'customer_confirmation': 'confirmed' if self.service_order_id.warranty_status.is_warranty == True else None
                        }
                        line_vals.append((0, 0, vals))
                    existing_diagnosis.diagnosis_repair_lines_ids = line_vals
            else:
                vals = {
                    'order_id': self.pickup_delivery_board_id.service_order.id,
                    'customer': self.pickup_delivery_board_id.customer_id.id,
                    'branch_location_id': self.service_order_id.branch_name.id,
                    'is_onsite_service': True,
                    'repair_status_id': repair_status.id if repair_status else False,
                }
                repair = self.env['diagnosis.repair'].sudo().create(vals)

                line_vals = []
                for line in self.pickup_delivery_board_id.service_order.symptoms_lines_ids:
                    vals = {
                        'symptoms': line.symptoms.id,
                        'engineer': self.env.user.id,
                        'onsite_job_id': self.pickup_delivery_board_id.id,
                        'customer_confirmation': 'confirmed' if self.service_order_id.warranty_status.is_warranty == True else None
                    }
                    line_vals.append((0, 0, vals))
                repair.diagnosis_repair_lines_ids = line_vals

            # Mark as authorized after successful OTP verification
            self.pickup_delivery_board_id.is_authorized = True
            self.status_log_success = 'OTP Verified Successfully!'
            self._send_sms('onsite')

        elif time_difference_seconds > self.otp_lifespan:
            self.status_log_error = 'OTP Expired! Please send a new request!'
            self.otp = ""
            return {
                'type': 'ir.actions.act_window',
                'name': _('Customer Verification'),
                'res_model': 'otp.wizard.onsite',
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.view_otp_wizard_onsite_form').id,
                'res_id': self.id,
                'target': 'new',
                'context': {
                    'pickup_delivery_board_id': self.id,
                    'default_customer_id': self.customer_id.id,
                    'default_mobile': self.mobile,
                }
            }

    def _send_sms(self, source):
        sms_config = self.env['sms.conf'].search(
            [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
             ('company_id', '=', self.env.company.id)],limit=1)
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = self.customer_id.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "
            message = sms_config.message_box_sms.format(
                so_number = self.service_order_id.order_no,
                remarks = self.onsite_eng_remarks if self.onsite_eng_remarks else '',
            )
            formatted_url = api_url.format(mobile_number, message)
            try:
                response = requests.get(formatted_url)
                erp_send_status = 'ok'
                response_data = response.json()
                api_response = ''
                if response.status_code == 200:
                    api_response = response_data.get('success_message')
                elif response.status_code != 200:
                    api_response = response_data.get('error_message')
            except requests.RequestException as e:
                error_log = e

            self.env['so.sms.log'].create({
                'service_order_id': self.service_order_id.id,
                'source': source,
                'transaction': self.pickup_delivery_board_id.name,
                'customer_id': self.customer_id.id,
                'mobile': self.customer_id.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

        else:
            return


class OtpLog(models.Model):
    _name = "otp.log.onsite"
    _description = 'OTP LOG'

    customer_id = fields.Many2one('res.partner')
    alt_partner = fields.Char()
    mobile = fields.Char()
    otp = fields.Char()
    time = fields.Datetime()
    service_order_id = fields.Many2one('field.service')


class FieldServiceInherit(models.Model):
    _inherit = 'field.service'

    @api.onchange('is_blocked')
    def _onchange_is_blocked(self):
        if self.is_blocked != True:
            otp_logs = self.env['otp.log.onsite'].search([('service_order_id', '=', self.id.origin)],limit=1)
            for logs in otp_logs:
                logs.unlink()
            self.block_reason = ''
            self.is_blocked = False
