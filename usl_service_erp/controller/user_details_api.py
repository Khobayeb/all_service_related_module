from odoo import http , fields
from odoo.http import request
import json
from datetime import datetime
import random
import requests





class UserAPI(http.Controller):

    @http.route('/api/user/details', type='http', auth='none', methods=['GET'], csrf=False)
    def get_user_details(self, **kwargs):

        try:
            user_id = kwargs.get('user_id')

            if not user_id:
                return request.make_response(
                    json.dumps({"status": "error", "message": "user_id is required"}),
                    headers=[('Content-Type', 'application/json')]
                )

            user = request.env['res.users'].sudo().browse(int(user_id))

            if not user.exists():
                return request.make_response(
                    json.dumps({"status": "error", "message": "User not found"}),
                    headers=[('Content-Type', 'application/json')]
                )

            data = {
                "status": "success",
                "data": {
                    "id": user.id,
                    "name": user.name,
                    "login": user.login,
                    "email": user.email,
                    "phone": user.phone,
                    "active": user.active,
                    "company": user.company_id.name if user.company_id else None,
                    "profile_image": user.image_1920.decode('utf-8') if user.image_1920 else None,

                }
            }

            return request.make_response(
                json.dumps(data),
                headers=[('Content-Type', 'application/json')]
            )

        except Exception as e:
            return request.make_response(
                json.dumps({"status": "error", "message": str(e)}),
                headers=[('Content-Type', 'application/json')]
            )



    @http.route(
        '/api/onsite_engineer/reschedule',
        type='http',
        auth='none',
        methods=['POST'],
        csrf=False
    )
    def reschedule_engineer_board(self, **kwargs):

        try:
            board_id = kwargs.get('onsite_engineer_board_id')
            eta = kwargs.get('eta')
            reason = kwargs.get('reason')

            if not board_id:
                return request.make_response(json.dumps({
                    "status": "error",
                    "message": "onsite_engineer_board_id is required"
                }))

            board = request.env['onsite.engr.board'].sudo().browse(int(board_id))

            if not board.exists():
                return request.make_response(json.dumps({
                    "status": "error",
                    "message": "Record not found"
                }))

            vals = {}
            #
            # if eta:
            #     vals['eta'] = eta  # format: "YYYY-MM-DD HH:MM:SS" or ISO string

            if eta:
                vals['eta'] = fields.Datetime.to_datetime(eta)

            if reason:
                vals['reschedule_reason'] = reason

            board.write(vals)

            return request.make_response(json.dumps({
                "status": "success",
                "message": "Rescheduled successfully",
                "data": {
                    "id": board.id,
                    "eta": board.eta.strftime('%Y-%m-%d %H:%M:%S') if board.eta else False,
                    "reason": board.reschedule_reason
                }
            }))

        except Exception as e:
            return request.make_response(json.dumps({
                "status": "error",
                "message": str(e)
            }))





    #
    # @http.route('/api/password_otp/send', type='json', auth='public', methods=['POST'], csrf=False)
    # def send_reset_password_otp(self, **kwargs):
    #     """
    #     API to send OTP for customer/alternate verification
    #     Required fields:
    #         service_order_id (int),
    #         customer_id (int),
    #         is_alt (bool),
    #         name (string, if alternate),
    #         mobile (string, customer or alternate)
    #     """
    #     try:
    #         data = request.get_json_data() or {} # <-- this has the JSON body
    #
    #         customer_id = data.get("customer_id")
    #         customer_id = int(customer_id) if customer_id not in (None, "", False) else 0
    #
    #         mobile = data.get("mobile")
    #         email = data.get("email")
    #
    #
    #         if not mobile and not email:
    #             return {"status": "error", "message": "Mobile number or Email is required"}
    #         if len(mobile) != 11:
    #             return {"status": "error", "message": "Invalid mobile number"}
    #
    #
    #
    #         # Count today's OTP attempts
    #         today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    #
    #
    #         customer = request.env["res.partner"].sudo().browse(customer_id)
    #         if not customer.exists():
    #             return {"status": "error", "message": "Customer not found"}
    #
    #         # Generate OTP
    #         otp = str(random.randint(1000, 9999))
    #         person_name = customer.name
    #
    #         # Get API URL
    #         api_url = request.env['ir.config_parameter'].sudo().get_param('sms_api_key')
    #         if not api_url:
    #             return {"status": "error", "message": "SMS API not configured"}
    #
    #         message = f"Dear {person_name}, Your OTP for verification is {otp}"
    #         formatted_url = api_url.format(mobile, message)
    #
    #         response = requests.get(formatted_url)
    #         if response.status_code != 200:
    #             return {"status": "error", "message": "Failed to send OTP"}
    #
    #         # Log OTP
    #         request.env["otp.log.onsite"].sudo().create({
    #             "customer_id": customer_id,
    #             "mobile": mobile,
    #             "otp": otp,
    #             "time": datetime.now(),
    #         })
    #
    #         return {"status": "success", "message": "OTP sent successfully"}
    #
    #     except Exception as e:
    #         return {"status": "error", "message": str(e)}