import json
import random
import requests
from datetime import datetime

from odoo import http
from odoo.http import request, Response
from odoo.exceptions import UserError, ValidationError


class OTPController(http.Controller):

    @http.route('/api/otp/send', type='json', auth='public', methods=['POST'], csrf=False)
    def send_otp(self, **kwargs):
        """
        API to send OTP for customer/alternate verification
        Required fields:
            service_order_id (int),
            customer_id (int),
            is_alt (bool),
            name (string, if alternate),
            mobile (string, customer or alternate)
        """
        try:
            data = request.get_json_data() or {} # <-- this has the JSON body
            print("|" * 50, "Hit", data)

            service_order_id = data.get("service_order_id")
            if not service_order_id:
                return {"status": 400, "message": "Missing service_order_id"}
            service_order_id = int(service_order_id)

            customer_id = data.get("customer_id")
            customer_id = int(customer_id) if customer_id not in (None, "", False) else 0

            is_alt = bool(data.get("is_alt", False))
            mobile = data.get("mobile")
            alt_name = data.get("alt_partner")

            if not service_order_id:
                return {"status": "error", "message": "Missing service_order_id"}
            if not mobile:
                return {"status": "error", "message": "Mobile number is required"}
            if len(mobile) != 11:
                return {"status": "error", "message": "Invalid mobile number"}

            service_order = request.env["field.service"].sudo().browse(service_order_id)
            if service_order.is_blocked:
                return {"status": "error", "message": "Service order is blocked due to OTP failure."}

            # Count today's OTP attempts
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            otp_logs_today = request.env['otp.log.onsite'].sudo().search_count([
                ('service_order_id', '=', service_order.id),
                ('time', '>=', today_start)
            ],limit=1)
            max_attempt = int(request.env['ir.config_parameter'].sudo().get_param('max_otp_attempt', 5))

            if otp_logs_today >= max_attempt:
                service_order.sudo().write({
                    'is_blocked': True,
                    'block_reason': 'OTP Verification Failure'
                })
                return {"status": "error", "message": "Maximum OTP attempts exceeded. Service order blocked."}

            if not service_order.exists():
                return {"status": "error", "message": "Service order not found"}

            customer = request.env["res.partner"].sudo().browse(customer_id) if not is_alt else None
            if not is_alt and not customer.exists():
                return {"status": "error", "message": "Customer not found"}
            if is_alt and not alt_name:
                return {"status": "error", "message": "Alternate person name required"}

            # Generate OTP
            otp = str(random.randint(1000, 9999))
            person_name = alt_name if is_alt else customer.name

            # Get API URL
            api_url = request.env['ir.config_parameter'].sudo().get_param('sms_api_key')
            if not api_url:
                return {"status": "error", "message": "SMS API not configured"}

            message = f"Dear {person_name}, Your OTP for verification is {otp}"
            formatted_url = api_url.format(mobile, message)

            response = requests.get(formatted_url)
            if response.status_code != 200:
                return {"status": "error", "message": "Failed to send OTP"}

            # Log OTP
            request.env["otp.log.onsite"].sudo().create({
                "customer_id": customer_id,
                "alt_partner": alt_name if is_alt else False,
                "mobile": mobile,
                "otp": otp,
                "time": datetime.now(),
                "service_order_id": service_order.id,
            })

            return {"status": "success", "message": "OTP sent successfully"}

        except Exception as e:
            return {"status": "error", "message": str(e)}


    @http.route('/api/otp/verify', type='json', auth='user', methods=['POST'])
    def verify_otp(self, **kwargs):

        print("Session ID:", request.httprequest.cookies.get("session_id"))
        print("Cookies:", dict(request.httprequest.cookies))
        print("Authorization:", request.httprequest.headers.get("Authorization"))
        print("Headers:", dict(request.httprequest.headers))

        """
        Full API to verify OTP and process onsite service like action_verify_otp
        Required fields:
            service_order_id (int),
            customer_id (int or null),
            is_alt (bool),
            mobile (string),
            otp (string),
            alt_partner (string, if is_alt)
        """

        a=request.httprequest.cookies.get("session_id")

        try:
            print("|"*50, "before")
            data = request.get_json_data() or {}
            print("|" * 50, "after")
            service_order_id = data.get("service_order_id")
            if not service_order_id:
                return {"status": "error", "message": "Missing service_order_id"}
            service_order_id = int(service_order_id)

            customer_id = data.get("customer_id")
            if customer_id in (None, "", False):
                customer_id = 0
            else:
                customer_id = int(customer_id)

            is_alt = bool(data.get("is_alt", False))
            mobile = data.get("mobile")
            otp_input = data.get("otp")
            alt_partner = data.get("alt_partner")

            if not mobile or not otp_input:
                return {"status": "error", "message": "Missing required fields"}

            service_order = request.env["field.service"].sudo().browse(service_order_id)
            if service_order.is_blocked:
                return {"status": "error", "message": "Service order is blocked. Cannot verify OTP."}

            if not service_order.exists():
                return {"status": "error", "message": "Service order not found"}

            partner_field = "alt_partner" if is_alt else "customer_id"
            partner_value = alt_partner if is_alt else customer_id

            otp_log = request.env["otp.log.onsite"].sudo().search([
                (partner_field, '=', partner_value),
                ('mobile', '=', mobile),
                ('service_order_id', '=', service_order_id)
            ], order="id desc", limit=1)

            if not otp_log:
                return {"status": "error", "message": "OTP record not found"}

            otp_lifespan = int(request.env['ir.config_parameter'].sudo().get_param('otp_lifespan', 300))
            time_difference_seconds = (datetime.now() - otp_log.time).total_seconds()

            if otp_input != otp_log.otp:
                return {"status": "error", "message": "Invalid OTP"}
            elif time_difference_seconds > otp_lifespan:
                return {"status": "error", "message": "OTP expired"}

            # OTP verified: process service order
            # Get the pickup/delivery board linked to this service order
            pickup_board = request.env['onsite.engr.board'].sudo().search([
                ('service_order', '=', service_order.id)
            ], limit=1)

            if not pickup_board:
                return {"status": "error", "message": "No pickup/delivery board found for this service order"}

            pickup_board.state = 'job_start'
            pickup_board.is_authorized = True

            # Then continue with diagnosis creation/update...

            pickup_board.is_authorized = True

            # Update repair status
            repair_status = request.env['repair.status'].sudo().search([
                ('transection_type', '=', request.env['transection.type'].sudo().search([
                    ('name', 'ilike', 'Under Diagnosis%')
                ], limit=1).id)
            ], limit=1)
            service_order.repair_status1 = repair_status.id if repair_status else False

            # Find or create diagnosis
            existing_diagnosis = request.env['diagnosis.repair'].sudo().search([
                ('order_id', '=', service_order.id),
                ('is_onsite_service', '=', True)
            ], limit=1)

            if existing_diagnosis:
                existing_engineer_ids = existing_diagnosis.diagnosis_repair_lines_ids.mapped('engineer.id')
                existing_line_ids = existing_diagnosis.diagnosis_repair_lines_ids.ids
                max_id = max(existing_line_ids)
                max_id_object = request.env['diagnosis.repair.lines'].sudo().browse(max_id)

                if max_id_object.diagnosis_status_placeholder == 'progress':
                    new_line_state = 'pending'
                elif max_id_object.diagnosis_status_placeholder == 'repair_progress':
                    new_line_state = 'diagnosis_complete'
                else:
                    new_line_state = max_id_object.diagnosis_status_placeholder

                if request.env.user.id not in existing_engineer_ids:
                    line_vals = []
                    for line in service_order.symptoms_lines_ids:
                        vals = {
                            'symptoms': line.symptoms.id,
                            'engineer': request.env.user.id,
                            'diagnosis_status': new_line_state,
                            'onsite_job_id': pickup_board.id,
                            'customer_confirmation': 'confirmed' if service_order.warranty_status.is_warranty == True else None
                        }
                        line_vals.append((0, 0, vals))
                    existing_diagnosis.diagnosis_repair_lines_ids = line_vals
            else:
                vals = {
                    'order_id': service_order.id,
                    # 'customer': service_order.customer_id.id,
                    'branch_location_id': service_order.branch_name.id,
                    'is_onsite_service': True,
                    'repair_status_id': repair_status.id if repair_status else False,
                }
                repair = request.env['diagnosis.repair'].sudo().create(vals)

                line_vals = []
                for line in service_order.symptoms_lines_ids:
                    vals = {
                        'symptoms': line.symptoms.id,
                        'engineer': request.env.user.id,
                        'onsite_job_id': pickup_board.id,
                        'customer_confirmation': 'confirmed' if service_order.warranty_status.is_warranty == True else None
                    }
                    line_vals.append((0, 0, vals))
                repair.diagnosis_repair_lines_ids = line_vals

            # Send SMS
            otp_wizard = request.env['otp.wizard.onsite'].sudo().create({
                'pickup_delivery_board_id': pickup_board.id,
                'customer_id': service_order.customer_id.id,
                'service_order_id': service_order.id,
            })
            otp_wizard._send_sms('onsite')

            return {"status": "success", "message": "OTP verified and service order updated successfully"}

        except Exception as e:
            return {"status": "error", "message": str(e)}

