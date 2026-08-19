from numpy.distutils.fcompiler import none

from odoo import http, fields
from odoo.http import request, Response
from .main import validate_token
import json


class KanbanAPIController(http.Controller):
    @http.route('/api/kanban_data/<int:record_id>', type='http', auth='none', methods=['GET'])
    def get_kanban_data(self, record_id, **kwargs):
        try:
            # Extract access token from headers (Authorization: Bearer <token>)
            auth_header = request.httprequest.headers.get('Authorization')
            if not auth_header or not auth_header.startswith("Bearer "):
                return Response(
                    json.dumps({"status": "failure", "message": "Authorization header with Bearer token is required"}),
                    content_type='application/json;charset=utf-8',
                    status=401
                )
            access_token = auth_header.split(" ")[1]
            if not access_token:
                return Response(
                    json.dumps({"status": "failure", "message": "Access token is required"}),
                    content_type='application/json;charset=utf-8',
                    status=401
                )
            token_record = request.env['api.access_token'].sudo().search([('token', '=', access_token),('user_id', '=', record_id)], limit=1)

            # Check if token belongs to a user
            if not token_record.user_id:
                return Response(
                    json.dumps({"status": "failure", "message": "Token not linked to any user"}),
                    content_type='application/json;charset=utf-8',
                    status=401
                )

            # Check expiration
            # if token_record.expires and fields.Datetime.now() > token_record.expires:
            #     return Response(
            #         json.dumps({"status": "failure", "message": "Expired access token"}),
            #         content_type='application/json;charset=utf-8',
            #         status=401
            #     )

            # Check if token is provided
            if not access_token:
                return Response(
                    json.dumps({"status": "failure", "message": "Access token is required"}),
                    content_type='application/json;charset=utf-8',
                    status=401
                )

            # Validate token (using your custom token model)
            token_record = request.env['api.access_token'].sudo().search([('token', '=', access_token)], limit=1)

            if not token_record:
                return Response(
                    json.dumps({"status": "failure", "message": "Invalid or expired access token"}),
                    content_type='application/json;charset=utf-8',
                    status=401
                )
            # Fetching the specific record by ID
            records = request.env['onsite.engr.board'].sudo().search([('onsite_engineer', '=', record_id)])
            print(records)
            if not records:
                return Response(json.dumps({"status": "failure", "message": "Record not found"}),
                                content_type='application/json;charset=utf-8', status=404)

            # Building the data response
            data = []
            for rec in records:
                data.append({
                    "record_id": rec.id,
                    "name": rec.name,
                    "state": rec.state,
                    "service_order": rec.service_order.order_no if rec.service_order else None,
                    "assign_date": str(rec.assign_date),
                    "priority": rec.priority,
                    "formatted_max_reach_time": str(rec.formatted_max_reach_time),
                    "pickup_area": rec.pickup_area.area_name if rec.pickup_area else None,
                    "assigner_user_id": rec.assigner_user_id.id if rec.assigner_user_id else None,
                    "eta": str(rec.eta),
                    "customer_name": rec.customer_id.name if rec.customer_id else None,
                    "warranty_status": rec.service_order.warranty_status.name if rec.service_order.warranty_status else None,
                    "csc_id": rec.service_order.so_created_branch.id if rec.service_order.so_created_branch else None,
                    "csc": rec.service_order.so_created_branch.name if rec.service_order.so_created_branch else None,
                    "distance": rec.distance,
                    "mobile": rec.mobile,
                    "product_id": rec.product_id.name if rec.product_id else None,
                    "repair_status1": rec.repair_status1.repair_status if rec.repair_status1 else None,
                    "assign_by":rec.assigner_user_id.name if rec.assigner_user_id else none,
                    "reschedule_reason": rec.reschedule_reason if rec.reschedule_reason else None
                })

            # Returning a JSON response with status 200
            return Response(json.dumps({"status": "success", "data": data}),
                            content_type='application/json;charset=utf-8', status=200)
        except Exception as e:
            # Logging and returning a failure message in case of an error
            error_message = f"An error occurred: {str(e)}"
            return Response(json.dumps({"status": "failure", "message": error_message}),
                            content_type='application/json;charset=utf-8', status=500)



class KanbanAPIControllerOnSite(http.Controller):

    @http.route('/api/kanban/start', type='http', auth='none', methods=['POST'])
    def start_action(self, **kwargs):
        record_id = int(kwargs.get('record_id', 0))  # Get record_id from query parameters
        record = request.env['onsite.engr.board'].sudo().browse(record_id)

        if record.exists() and record.state == 'draft':
            record.write({'state': 'in_progress'})
            return Response(
                json.dumps({"status": "success", "data": {"record_id": record_id, "new_state": "in_progress"}}),
                content_type='application/json;charset=utf-8',
                status=200
            )
        else:
            return Response(
                json.dumps({"status": "error", "message": "Record not found or not in 'draft' state."}),
                content_type='application/json;charset=utf-8',
                status=404
            )

    # Endpoint for "Reschedule/ETA" button action
    @http.route('/api/kanban/reschedule', type='http', auth='none', methods=['POST'])
    def reschedule_action(self, record_id, eta):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists():
            record.write({'eta': eta})
            return {'status': 'success', 'message': 'ETA updated successfully'}
        return {'status': 'error', 'message': 'Record not found'}

    # Endpoint for "Cancel" button action
    @http.route('/api/kanban/cancel', type='http', auth='none', methods=['POST'])
    def cancel_action(self, **kwargs):
        record_id = kwargs.get('record_id')  # Get record_id from query parameters

        # Ensure record_id is provided
        if not record_id:
            return Response(
                json.dumps({"status": "error", "message": "Missing record_id in the request."}),
                content_type='application/json;charset=utf-8',
                status=400
            )

        # Fetch and check the record
        record = request.env['onsite.engr.board'].sudo().browse(int(record_id))
        if record.exists():
            record.write({'state': 'cancelled'})
            return Response(
                json.dumps({"status": "success", "message": "Record cancelled successfully"}),
                content_type='application/json;charset=utf-8',
                status=200
            )
        else:
            return Response(
                json.dumps({"status": "error", "message": "Record not found"}),
                content_type='application/json;charset=utf-8',
                status=404
            )


class OnsiteEngrBoardAPI(http.Controller):

    # Endpoint for "Start" button action
    @http.route('/api/onsite_engr/start', type='json', auth='public', methods=['POST'])
    def start_action(self, **kwargs):

        data = request.get_json_data()
        record_id = data.get('record_id')
        if not record_id:
            return {
                'status': 'error',
                'message': 'record_id is required'
            }
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        a=record.exists()
        b=record.state
        if record.exists() and record.state == 'draft':
            if record.eta:
                record.write({'state': 'in_progress'})
            else:
                record.write({
                    'state': 'in_progress',
                    'eta': fields.Datetime.now()
                })
            return {'status': 'success', 'message': 'Record started successfully'}
        return {'status': 'error', 'message': 'Invalid record or state'}

    # Endpoint for "Verify Customer" button action
    @http.route('/api/onsite_engr/verify_customer/<int:record_id>', type='json', auth='user', methods=['POST'])
    def verify_customer_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists() and record.state == 'in_progress' and not record.is_authorized:
            record.write({'is_authorized': True})
            otp_wizard_onsite = request.env['otp.wizard.onsite'].search([('pickup_delivery_board_id', '=', record.id)],limit=1)
            otp_wizard_onsite.action_verify_otp()
            return {'status': 'success', 'message': 'Customer verified successfully'}
        return {'status': 'error', 'message': 'Customer already verified or invalid state'}

    # Endpoint for "Create Invoice" button action
    @http.route('/api/onsite_engr/create_invoice', type='json', auth='user', methods=['POST'])
    def create_invoice_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists() and not record.hide_invoice and record.show_invoice_button:
            record.action_invoice()
            return {'status': 'success', 'message': 'Invoice created successfully'}
        return {'status': 'error', 'message': 'Invoice creation is not allowed'}

    # Endpoint for "Collection Payment" button action
    @http.route('/api/onsite_engr/collection_payment', type='json', auth='user', methods=['POST'])
    def collection_payment_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists():
            record.action_register_payment()
            return {'status': 'success', 'message': 'Collection payment registered successfully'}
        return {'status': 'error', 'message': 'Record not found'}

    # Endpoint for "Diagnosis & Repair" button action
    @http.route('/api/onsite_engr/diagnosis_repair', type='json', auth='user', methods=['POST'])
    def diagnosis_repair_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists():
            record.action_diagnosis_repair()
            return {'status': 'success', 'message': 'Diagnosis & Repair action executed'}
        return {'status': 'error', 'message': 'Record not found'}

    # Endpoint for "Invoices" button action
    @http.route('/api/onsite_engr/view_invoice', type='json', auth='user', methods=['POST'])
    def view_invoice_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists():
            record.action_view_invoice()
            return {'status': 'success', 'message': 'Invoices viewed'}
        return {'status': 'error', 'message': 'Record not found'}

    # Endpoint for "Collection" button action
    @http.route('/api/onsite_engr/view_collection', type='json', auth='user', methods=['POST'])
    def view_collection_action(self, record_id):
        record = request.env['onsite.engr.board'].sudo().browse(record_id)
        if record.exists():
            record.action_view_collection()
            return {'status': 'success', 'message': 'Collection viewed'}
        return {'status': 'error', 'message': 'Record not found'}


class OnsiteEngrBoardController(http.Controller):

    @http.route('/api/onsite_engr_board', type='json', auth='user', methods=['GET'], csrf=False)
    def get_onsite_engr_board(self):
        # Retrieve records from the onsite.engr.board model with specific fields
        records = request.env['onsite.engr.board'].sudo().search([])

        # Format data to include only the required fields for the API response
        data = []
        for record in records:
            data.append({
                'record_id': record.id,
                'name': record.name,
                'service_order': record.service_order.order_no,
                'state': record.state,
                'departments': record.departments.name if record.departments else None  # Adjust for relational fields
            })

        # Return data as a JSON response
        return {"status": "success", "data": data}


class OnsiteEngrBoardController(http.Controller):
    @http.route('/api/onsite_engr_board/<int:record_id>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_onsite_engr_board_data(self, record_id):
        try:

            print("^" * 50, "Test")
            # Fetch the Onsite Engr Board record by ID
            onsite_board = request.env['onsite.engr.board'].sudo().browse(record_id)
            if not onsite_board.exists():
                return Response(
                    json.dumps({"status": "failure", "message": "Record not found"}),
                    content_type='application/json;charset=utf-8', status=404
                )

            # Helper function to safely access related records
            def get_related_field_value(record, field, display_field='name'):
                return getattr(record[field], display_field, None) if record[field] else None

            # Prepare the data for the response by extracting the field values
            data = {
                'record_id': onsite_board.id,
                'service_order': onsite_board.service_order.order_no,
                'name': onsite_board.name,
                'priority': onsite_board.priority,
                'state':onsite_board.state,
                'customer_info': {
                    'customer_id': onsite_board.customer_id.id,
                    'customer_name': get_related_field_value(onsite_board, 'customer_id'),
                    'retail': onsite_board.retail.name,
                    'phone': onsite_board.phone,
                    'mobile': onsite_board.mobile,
                    'email': onsite_board.email,
                },
                'address': {
                    'pickup_street': onsite_board.pickup_street,
                    'pickup_area': onsite_board.pickup_area.area_name,
                    'pickup_district': onsite_board.pickup_district.area_name,
                    'pickup_country': onsite_board.pickup_country.name,
                },
                'order_info': {
                    'order_id': onsite_board.service_order.id,
                    'service_order': onsite_board.service_order.order_no,
                    # 'job_type': onsite_board.job_type,
                    'product_id': get_related_field_value(onsite_board, 'product_id'),
                    'max_reach_time': float(onsite_board.max_reach_time) if onsite_board.max_reach_time else None,
                    'eta': str(onsite_board.eta) if onsite_board.eta else None,
                    'distance': onsite_board.distance,
                    'repair_status': onsite_board.repair_status1.repair_status,
                    'warranty_status': onsite_board.service_order.warranty_status.name if onsite_board.service_order.warranty_status else None,
                    'csc_id': onsite_board.service_order.so_created_branch.id if onsite_board.service_order.so_created_branch else None,
                    'csc': onsite_board.service_order.so_created_branch.name if onsite_board.service_order.so_created_branch else None,
                    'assign_date': str(onsite_board.assign_date) if onsite_board.assign_date else None,
                    'assigner_user_id': get_related_field_value(onsite_board, 'assigner_user_id'),
                    'remarks': onsite_board.remarks,
                    'reschedule_reason': onsite_board.reschedule_reason,
                    'cancel_reason': onsite_board.cancel_reason,
                    'departments': [dept.name for dept in onsite_board.departments] if onsite_board.departments else [],
                },
                'buttons': {
                    'diagnosis_repair_count': onsite_board.diagnosis_repair_count,
                    'invoice_count': onsite_board.invoice_count,
                    'collection_count': onsite_board.collection_count,
                },
            }
            print(")"*50, "Ok")
            # Return successful response with the data
            return Response(
                json.dumps({"status": "success", "data": data},default=str),
                content_type='application/json;charset=utf-8', status=200
            )
        except Exception as e:
            return Response(
                json.dumps({"status": "failure", "message": str(e)}),
                content_type='application/json;charset=utf-8', status=500
            )