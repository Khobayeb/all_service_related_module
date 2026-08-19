from odoo.tools import config
from odoo import http
from .common import valid_response, invalid_response
from odoo.exceptions import AccessError, AccessDenied
import werkzeug
from odoo.http import request
import json
import logging



_logger = logging.getLogger(__name__)


class QMSAPI(http.Controller):
    @http.route('/api/qms/data', type='http', methods=['GET', 'POST'], auth="none", csrf=False)
    def create_qms_record(self, **kwargs):
        """API to create a new record in the Queue Management System."""
        if request.httprequest.method == 'GET':
           try :
                product_ctg = request.env['product.category'].sudo().search([])
                customer_type = request.env['res.partner.category'].sudo().search([])

                response_data = {
                    "status": "success",
                    "product_ctg": product_ctg.ids,
                    "customer_type": customer_type.ids,
                }
                return werkzeug.wrappers.Response(json.dumps(response_data), content_type='application/json;charset=utf-8', status=200)
           except Exception as e:
                error_response = {"status": "error", "message": str(e)}
                return  werkzeug.wrappers.Response(json.dumps(error_response), content_type='application/json', status=500)

        if request.httprequest.method == 'POST':
            try :
                # Log incoming data for debugging
                _logger.info("Received data: %s", kwargs)
                name = kwargs.get("name")
                visitor_name = kwargs.get("visitor_name")
                visitor_num = kwargs.get("visitor_num")
                visitor_email = kwargs.get("visitor_email")
                product = kwargs.get("product_ctg")
                customer = kwargs.get("customer_type")
                product_ctg = request.env['product.category'].sudo().search([('name','=ilike', product)])
                customer_type = request.env['res.partner.category'].sudo().search([('name','=ilike', customer)])

                record = request.env['queue.management.system'].sudo().create({
                    'name': name,
                    'visitor_name': visitor_name,
                    'visitor_num': visitor_num,
                    'visitor_email': visitor_email,
                    'product_ctg': product_ctg.id if product_ctg else None,
                    'customer_type': customer_type.id if customer_type else None,
                })

                # Success response with the created record's ID
                result = {
                    'success': True,
                    'id': record.id,
                    'message': 'Record created successfully.'
                }
                return  werkzeug.wrappers.Response(response=json.dumps(result), content_type="application/json; charset=utf-8",status=200)
            except Exception as e:
                _logger.exception("Error creating QMS record: %s", str(e))
                result = {
                    'error': 'An error occurred while creating the record.',
                    'details': str(e)
                }
                return werkzeug.wrappers.Response(json.dumps(result), content_type='application/json', status=500)


# class QMSDataAPI(http.Controller):
#
#     @http.route('/api/get_qms/data', type='http', methods=["GET"], auth='public', csrf=False)
#     def get_invoice_by_serial(self, **info):
#         try:
#             product_ctg = request.env['product.category'].sudo().search([])
#             customer_type = request.env['res.partner.category'].sudo().search([])
#
#             response_data = {
#                 "status": "success",
#                 "product_ctg": product_ctg.ids,
#                 "customer_type": customer_type.ids,
#             }
#
#             return Response(json.dumps(response_data), content_type='application/json;charset=utf-8',status=200)
#
#         except Exception as e:
#             error_response = {"status": "error", "message": str(e)}
#             return Response(json.dumps(error_response), content_type='application/json', status=500)