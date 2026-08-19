from odoo import http
from odoo.http import Controller, route, request
import json
import os
import base64


class PickupDeliveryAPI(http.Controller):

    # Get Pickman Assign Data
    @http.route('/api/pickup/delivery/kanban_data', type='http', auth='none', methods=['GET'], csrf=False)
    def get_kanban_data(self):
        try:
            # Fetch records from `pickup.delivery.board` model
            records = request.env['pickup.delivery.board'].sudo().search([])

            # Serialize data for response
            kanban_data = []
            for rec in records:
                kanban_data.append({
                    'id': rec.id,
                    "name": rec.name,
                    "state": rec.state,
                    "priority": rec.priority,
                    "service_order": rec.service_order.order_no if rec.service_order else None,  # Serialize related field
                    "customer": rec.customer_id.id if rec.customer_id else None,  # Serialize related field
                    "mobile": rec.mobile,
                    "pickup_area": rec.pickup_area.id if rec.pickup_area else None,  # Serialize related field
                    "assign_date": rec.assign_date.isoformat() if rec.assign_date else None,  # Serialize datetime
                    "assigner_user": rec.assigner_user_id.id if rec.assigner_user_id else None,
                    # Serialize related field
                    "formatted_max_pickup_time": str(rec.formatted_max_pickup_time),
                    "eta": str(rec.eta),
                    "product": rec.product_id.name if rec.product_id else None,  # Serialize related field
                })

            # Return response as JSON
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "success", "data": kanban_data})
            )
        except Exception as e:
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"})
            )

    # For Cancel button action and Verify Cancel Reason
    @http.route('/api/button_action/cancel', type='http', auth='none', methods=['POST'], csrf=False)
    def cancel_button_action(self, **kwargs):
        try:
            # Parse POST data
            record_id = kwargs.get('record_id')
            button_name = kwargs.get('button_name')
            cancel_reason = kwargs.get('cancel_reason')

            if not record_id or not button_name or cancel_reason:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Missing 'record_id' or 'button_name' or 'cancel_reason'"})
                )

            # Fetch record
            record = request.env['pickup.delivery.board'].sudo().browse(int(record_id))
            if not record.exists():
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Record not found"})
                )

            # Call the corresponding button method
            update_data = {}
            if button_name == 'btn_cancel_kanban':
                record.sudo().btn_cancel_kanban()
                update_data['cancel_reason'] = cancel_reason
                record.write(update_data)
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps(
                        {"status": "success", "message": f"Action '{button_name}' executed successfully"})
                )
            else: # Ensure the method is defined in the model
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": f"Button '{button_name}' not recognized"})
                )

        except Exception as e:
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"})
            )

    # Pickup Delivery btn as like start, eta
    @http.route('/api/button_action/btn', type='http', auth='none', methods=['POST'], csrf=False)
    def button_action(self, **kwargs):
        try:
            # Parse POST data
            record_id = kwargs.get('record_id')
            button_name = kwargs.get('button_name')

            if not record_id or not button_name:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Missing 'record_id' or 'button_name'"})
                )

            # Fetch record
            record = request.env['pickup.delivery.board'].sudo().browse(int(record_id))
            if not record.exists():
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Record not found"})
                )

            # Call the corresponding button method
            if button_name == 'btn_start_kanban':
                record.sudo().btn_start_kanban()  # Ensure the method is defined in the model
            elif button_name == 'btn_cancel_kanban':
                record.sudo().btn_cancel_kanban()  # Ensure the method is defined in the model
            elif button_name == 'btn_eta_kanban':
                record.sudo().btn_eta_kanban()  # Ensure the method is defined in the model
            else:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": f"Button '{button_name}' not recognized"})
                )

            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "success", "message": f"Action '{button_name}' executed successfully"})
            )
        except Exception as e:
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"})
            )

    # Collect Pickup Delivery data from Engineer
    @http.route('/api/pickup_delivery/input/data', type='http', auth='none', methods=['POST'], csrf=False)
    def pickup_delivery_data_input(self, **kwargs):
        try:
            # Parse POST data
            record_id = kwargs.get('record_id')
            paman_remark = kwargs.get('paman_remark')
            distance = kwargs.get('distance')
            
            # Handle file uploads
            files = request.httprequest.files.getlist('logistic_attachment_ids')
            
            if not record_id:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Missing 'record_id'"})
                )

            # Fetch record
            record = request.env['pickup.delivery.board'].sudo().browse(int(record_id))
            if not record.exists():
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Record not found"})
                )

            # Process uploaded files
            attachment_ids = []
            allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png', '.gif']

            for uploaded_file in files:
                if uploaded_file and uploaded_file.filename:
                    # Check file extension
                    file_extension = os.path.splitext(uploaded_file.filename)[1].lower()
                    if file_extension not in allowed_extensions:
                        return request.make_response(
                            headers=[('Content-Type', 'application/json')],
                            data=http.json.dumps({
                                "status": "failure",
                                "message": f"File type {file_extension} not allowed. Allowed types: {', '.join(allowed_extensions)}"
                            })
                        )

                    # Create attachment record
                    attachment_data = {
                        'name': uploaded_file.filename,
                        'datas': base64.b64encode(uploaded_file.read()),
                        'res_model': 'pickup.delivery.board',
                        'res_id': record.id,
                    }

                    attachment = request.env['ir.attachment'].sudo().create(attachment_data)
                    attachment_ids.append(attachment.id)

            # Prepare update data
            update_data = {}
            if paman_remark:
                update_data['pman_remarks'] = paman_remark  # Fixed field name
            if distance:
                update_data['distance'] = distance
            if attachment_ids:
                update_data['logistic_attachment_ids'] = [(6, 0, attachment_ids)]

            # Update record
            if update_data:
                record.write(update_data)
                
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({
                        "status": "success",
                        "message": f"Record updated successfully."
                    })
                )
        except Exception as e:
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"})
            )

    # For Reset To Draft button action
    @http.route('/api/btn_reset/reset_to_draft', type='http', auth='none', methods=['POST'])
    def btn_reset_action(self, **kwargs):
        record_id = kwargs.get('record_id')  # Get record_id from query parameters
        button_name = kwargs.get('btn_reset')
        try :
            if not record_id or not button_name:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Missing 'record_id' or 'button_name'"})
                )

            # Fetch record
            record = request.env['pickup.delivery.board'].sudo().browse(int(record_id))
            if not record.exists():
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": "Record not found"})
                )

            # Call the corresponding button method
            if button_name == 'btn_reset':
                record.sudo().btn_reset()  # Ensure the method is defined in the model
            else:
                return request.make_response(
                    headers=[('Content-Type', 'application/json')],
                    data=http.json.dumps({"status": "failure", "message": f"Button '{button_name}' not recognized"})
                )

            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "success", "message": f"Action '{button_name}' executed successfully"})
            )

        except Exception as e:
            return request.make_response(
                headers=[('Content-Type', 'application/json')],
                data=http.json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"})
            )

    # Endpoint for "Verify Customer" button action
    @http.route('/api/pickup_delivery/verify_customer', type='json', auth='user', methods=['POST'])
    def verify_customer_action(self, record_id):
        record = request.env['pickup.delivery.board'].sudo().browse(record_id)
        if record.exists() and record.state == 'in_progress' and not record.is_authorized:
            record.write({'is_authorized': True})
            return {'status': 'success', 'message': 'Customer verified successfully'}
        return {'status': 'error', 'message': 'Customer already verified or invalid state'}


class PickupDeliveryBoardAPI(Controller):

    @route('/api/pickup/delivery/action/btn', type='json', auth='none', methods=['POST'], csrf=False)
    def button_action(self, **kwargs):
        try:
            # Fetch the ID and action from the request
            record_id = kwargs.get('id')
            action = kwargs.get('btn_name')  # e.g., 'btn_start', 'btn_verify'

            if not record_id or not action:
                return {"status": "failure", "message": "Missing 'id' or 'action' in request."}

            # Find the record
            record = request.env['pickup.delivery.board'].sudo().browse(record_id)
            if not record.exists():
                return {"status": "failure", "message": "Record not found."}

            # Trigger the specified method
            if hasattr(record, action):
                getattr(record, action)()
                return {"status": "success", "message": f"Action '{action}' executed successfully."}
            else:
                return {"status": "failure", "message": f"Invalid action: '{action}'."}

        except Exception as e:
            return {"status": "failure", "message": f"An error occurred: {str(e)}"}


class PickupDeliveryBoardAPI(Controller):

    @route('/api/pickup/delivery/sheet/info/<int:record_id>', type='http', auth='none', methods=['GET'], csrf=False)
    def sheet_info(self, **kwargs):
        try:
            # Fetch the 'record_id' from query parameters
            record_id = kwargs.get('record_id')
            if not record_id:
                return request.make_response(
                    json.dumps({"status": "failure", "message": "Missing 'record_id' in request."}),
                    headers=[('Content-Type', 'application/json')]
                )

            # Browse the record
            record = request.env['pickup.delivery.board'].sudo().browse(int(record_id))
            if not record.exists():
                return request.make_response(
                    json.dumps({"status": "failure", "message": "Record not found."}),
                    headers=[('Content-Type', 'application/json')]
                )

            # Serialize the data
            sheet_data = {
                "customer_info": {
                    "customer_id": record.customer_id.id if record.customer_id else None,
                    "phone": record.phone,
                    "mobile": record.mobile,
                    "email": record.email,
                },
                "address": {
                    "street": record.pickup_street,
                    "area": record.pickup_area.id if record.pickup_area else None,
                    "district": record.pickup_district.id if record.pickup_district else None,
                    "country": record.pickup_country.id if record.pickup_country else None,
                },
                "order_info": {
                    "service_order_id": record.service_order.id if record.service_order else None,
                    "service_order_no": record.service_order.order_no if record.service_order else None,
                    "job_type": record.job_type,
                    "product": record.product_id.name if record.product_id else None,
                    "remarks": record.service_remarks,
                    "max_pickup_time": record.max_pickup_time,
                    "eta": record.eta.isoformat() if record.eta else None,
                    "distance": record.distance,
                    "assign_date": record.assign_date.isoformat() if record.assign_date else None,
                    "assigner": record.assigner_user_id.name if record.assigner_user_id else None,
                    "reschedule_reason": record.reschedule_reason,
                    "cancel_reason": record.cancel_reason,
                }
            }

            # Return the response
            return request.make_response(
                json.dumps({"status": "success", "data": sheet_data}),
                headers=[('Content-Type', 'application/json')]
            )

        except Exception as e:
            return request.make_response(
                json.dumps({"status": "failure", "message": f"An error occurred: {str(e)}"}),
                headers=[('Content-Type', 'application/json')]
            )

