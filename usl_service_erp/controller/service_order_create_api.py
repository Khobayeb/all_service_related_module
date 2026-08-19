from odoo.tools import config
from odoo import http
from .common import valid_response, invalid_response
from odoo.exceptions import AccessError, AccessDenied
import werkzeug
from odoo.http import request,Response
import json
import logging


_logger = logging.getLogger(__name__)


class FieldServiceAPI(http.Controller):

    @http.route('/api/field_service', type='http', methods=['GET', 'POST'], auth="none", csrf=False)
    def create_field_service_record(self, **kwargs):
        """API to create a new field service record."""
        if request.httprequest.method == 'POST':
            try:
                # Log incoming data for debugging
                _logger.info("Received data: %s", kwargs)

                # Required fields for the Field Service record
                required_fields = ['imei_no', 'warranty_status', 'service_type', 'departments', 'customer_id', 'product_id','p_date','communication_media','severity','p_delivery_date','retail']

                # Validate that all required fields are present
                missing_fields = [field for field in required_fields if not kwargs.get(field)]
                if missing_fields:
                    return werkzeug.wrappers.Response(
                        status=400,
                        content_type="application/json; charset=utf-8",
                        headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                        response=json.dumps({'error': f'Missing fields: {", ".join(missing_fields)}'})
                    )

                # Handling symptoms_lines_ids in form-data
                symptoms_lines_ids = []
                idx = 0
                while kwargs.get(f'symptoms_lines_ids_{idx}_symptoms'):
                    symptom_id = kwargs.get(f'symptoms_lines_ids_{idx}_symptoms')
                    reason = kwargs.get(f'symptoms_lines_ids_{idx}_reason')
                    symptoms_lines_ids.append((0, 0, {
                        'symptoms': symptom_id,
                        'reason': reason
                    }))
                    idx += 1

                # Create the new field service record
                fs_vals = {
                    'order_no': kwargs.get('order_no'),
                    'imei_no': kwargs.get('imei_no'),
                    'product_category': kwargs.get('product_category'),
                    'product_id': kwargs.get('product_id'),
                    'service_type': kwargs.get('service_type'),
                    'warranty_status': kwargs.get('warranty_status'),
                    'warranty_void_reason_1': kwargs.get('warranty_void_reason_1'),
                    'departments': kwargs.get('departments'),
                    'p_date': kwargs.get('p_date'),
                    'communication_media': kwargs.get('communication_media'),
                    'physical_condition': kwargs.get('physical_condition'),
                    'severity': kwargs.get('severity'),
                    'box_no': kwargs.get('box_no'),
                    'p_delivery_date': kwargs.get('p_delivery_date'),

                    'customer_group': kwargs.get('customer_group'),
                    'retail': kwargs.get('retail'),
                    'customer_id': kwargs.get('customer_id'),

                    'symptoms_lines_ids': symptoms_lines_ids,
                }
                record = request.env['field.service'].sudo().create(fs_vals)
                # Success response with the created record's ID
                result = {
                    'success': True,
                    'id': record.id,
                    'message': 'Field Service record created successfully.'
                }

                return werkzeug.wrappers.Response(
                    status=200,
                    content_type="application/json; charset=utf-8",
                    headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                    response=json.dumps(result),
                )
            except Exception as e:
                # Log the exception and return an error response
                _logger.exception("Error creating Field Service record: %s", str(e))
                result = {
                    'error': 'An error occurred while creating the record.',
                    'details': str(e)
                }
                return werkzeug.wrappers.Response(
                    status=500,
                    content_type="application/json; charset=utf-8",
                    headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                    response=json.dumps(result),
                )

        if request.httprequest.method == 'GET':
            try:
                # Fetching records with a limit of 5
                records = request.env['field.service'].sudo().search([], limit=5)

                # Building the data response
                data = []
                for record in records:
                    data.append({
                        "order_no": record.order_no,
                        "imei_no": record.imei_no,
                        # "assign_date": str(record.assign_date),  # Ensuring date format consistency
                        # "pickup_area": record.pickup_area.area_name if record.pickup_area else None,
                        # "repair_status1": record.repair_status1.repair_status if record.repair_status1 else None,
                        "warranty_status": record.warranty_status.id if record.warranty_status else None,
                        "service_type": record.service_type.id if record.service_type else None,
                        "departments": record.departments.id if record.departments else None,
                        "severity": record.severity,
                        "physical_condition": record.physical_condition,
                        "possible_delivery_date": str(record.p_delivery_date) if record.p_delivery_date else None,
                        "box_no": record.box_no,
                        "communication_media": record.communication_media.id if record.communication_media else None,
                        "retail": record.retail.id if record.retail else None,
                        "customer_id": record.customer_id.id if record.customer_id else None,
                        "product_id": record.product_id.id if record.product_id else None,
                        "pop_date": str(record.p_date) if record.p_date else None
                    })

                # Returning a JSON response with status 200
                return Response(json.dumps({"status": "success", "data": data}),
                                content_type='application/json;charset=utf-8', status=200)
            except Exception as e:
                # Logging and returning a failure message in case of an error
                error_message = f"An error occurred: {str(e)}"
                return Response(json.dumps({"status": "failure", "message": error_message}),
                                content_type='application/json;charset=utf-8', status=500)


# class FieldServiceAPI(http.Controller):
#
#     @http.route('/api/field_service', type='http', auth='none', methods=['GET'])
#     def get_kanban_data(self, **kwargs):
#         if request.httprequest.method == 'GET':
#             try:
#                 # Fetching records with a limit of 5
#                 records = request.env['field.service'].sudo().search([], limit=5)
#
#                 # Building the data response
#                 data = []
#                 for record in records:
#                     data.append({
#                         "order_no": record.order_no,
#                         "imei_no": record.imei_no,
#                         # "assign_date": str(record.assign_date),  # Ensuring date format consistency
#                         # "pickup_area": record.pickup_area.area_name if record.pickup_area else None,
#                         # "repair_status1": record.repair_status1.repair_status if record.repair_status1 else None,
#                         "warranty_status": record.warranty_status.id if record.warranty_status else None,
#                         "service_type": record.service_type.id if record.service_type else None,
#                         "departments": record.departments.id if record.departments else None,
#                         "severity": record.severity,
#                         "physical_condition": record.physical_condition,
#                         "possible_delivery_date": str(record.p_delivery_date) if record.p_delivery_date else None,
#                         "box_no": record.box_no,
#                         "communication_media": record.communication_media.id if record.communication_media else None,
#                         "retail": record.retail.id if record.retail else None,
#                         "customer_id": record.customer_id.id if record.customer_id else None,
#                         "product_id": record.product_id.id if record.product_id else None,
#                         "pop_date": str(record.p_date) if record.p_date else None
#                     })
#
#                 # Returning a JSON response with status 200
#                 return Response(json.dumps({"status": "success", "data": data}),
#                                 content_type='application/json;charset=utf-8', status=200)
#             except Exception as e:
#                 # Logging and returning a failure message in case of an error
#                 error_message = f"An error occurred: {str(e)}"
#                 return Response(json.dumps({"status": "failure", "message": error_message}),
#                                 content_type='application/json;charset=utf-8', status=500)



