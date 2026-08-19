from odoo import http
from odoo.http import request
import json


class DiagnosisRepairAPI(http.Controller):

    @http.route('/api/diagnosis/requisition', type='json', auth='user', methods=['POST'])
    def create_requisition(self, **kwargs):
        """
        Create requisition for diagnosis repair
        POST /api/diagnosis/requisition
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        result = diagnosis.action_create_requisition()
        return {
            'success': result,
            'message': 'Requisition created successfully' if result else 'Failed to create requisition'
        }

    @http.route('/api/diagnosis/receive', type='json', auth='user', methods=['POST'])
    def receive_requisition(self, **kwargs):
        """
        Receive requisition for diagnosis repair
        POST /api/diagnosis/receive
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        result = diagnosis.action_receive_requsition()
        return {
            'success': result,
            'message': 'Requisition received successfully' if result else 'Failed to receive requisition'
        }

    @http.route('/api/part/consume', type='json', auth='user', methods=['POST'])
    def consume_part(self, **kwargs):
        """
        Direct consume a part
        POST /api/part/consume
        Body: {"part_line_id": 123}
        """
        part_line_id = kwargs.get('part_line_id')
        if not part_line_id:
            return {'error': 'part_line_id required'}

        part_line = request.env['add.part'].browse(part_line_id)
        if not part_line.exists():
            return {'error': 'Part line not found'}

        result = part_line.action_direct_consumption()
        return {
            'success': result,
            'message': 'Part consumed successfully' if result else 'Failed to consume part'
        }

    @http.route('/api/consumption/unconsume', type='json', auth='user', methods=['POST'])
    def unconsume_product(self, **kwargs):
        """
        Unconsume a product
        POST /api/consumption/unconsume
        Body: {"consumption_id": 123}
        """
        consumption_id = kwargs.get('consumption_id')
        if not consumption_id:
            return {'error': 'consumption_id required'}

        consumption = request.env['so.item.consumption'].browse(consumption_id)
        if not consumption.exists():
            return {'error': 'Consumption record not found'}

        result = consumption.uncosume_product()
        return {
            'success': result,
            'message': 'Product unconsumed successfully' if result else 'Failed to unconsume product'
        }

    @http.route('/api/consumption/reconsume', type='json', auth='user', methods=['POST'])
    def reconsume_product(self, **kwargs):
        """
        Re-consume an unconsumed product
        POST /api/consumption/reconsume
        Body: {"consumption_id": 123}
        """
        consumption_id = kwargs.get('consumption_id')
        if not consumption_id:
            return {'error': 'consumption_id required'}

        consumption = request.env['so.item.consumption'].browse(consumption_id)
        if not consumption.exists():
            return {'error': 'Consumption record not found'}

        result = consumption.cosume_unconsume_product()
        return {
            'success': result,
            'message': 'Product re-consumed successfully' if result else 'Failed to re-consume product'
        }

    @http.route('/api/part/reset-stock', type='json', auth='user', methods=['POST'])
    def reset_product_stock(self, **kwargs):
        """
        Reset product stock request
        POST /api/part/reset-stock
        Body: {"part_line_id": 123}
        """
        part_line_id = kwargs.get('part_line_id')
        if not part_line_id:
            return {'error': 'part_line_id required'}

        part_line = request.env['add.part'].browse(part_line_id)
        if not part_line.exists():
            return {'error': 'Part line not found'}

        part_line.action_reset_product_stock()
        return {
            'success': True,
            'message': 'Stock request reset successfully'
        }

    @http.route('/api/part/view-stock', type='json', auth='user', methods=['POST'])
    def view_product_stock(self, **kwargs):
        """
        View product stock information
        POST /api/part/view-stock
        Body: {"part_line_id": 123}
        """
        part_line_id = kwargs.get('part_line_id')
        if not part_line_id:
            return {'error': 'part_line_id required'}

        part_line = request.env['add.part'].browse(part_line_id)
        if not part_line.exists():
            return {'error': 'Part line not found'}

        action = part_line.action_view_product_stock()
        return {
            'success': True,
            'action': action
        }

    @http.route('/api/diagnosis/st-approval', type='json', auth='user', methods=['POST'])
    def st_approval(self, **kwargs):
        """
        Submit ST for approval
        POST /api/diagnosis/st-approval
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        diagnosis.st_action_approval()
        return {
            'success': True,
            'message': 'Submitted for approval successfully'
        }

    @http.route('/api/diagnosis/st-approved', type='json', auth='user', methods=['POST'])
    def st_approved(self, **kwargs):
        """
        Approve ST
        POST /api/diagnosis/st-approved
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        diagnosis.st_action_approved()
        return {
            'success': True,
            'message': 'Approved successfully'
        }

    @http.route('/api/diagnosis/st-cancel', type='json', auth='user', methods=['POST'])
    def st_cancel(self, **kwargs):
        """
        Cancel ST approval
        POST /api/diagnosis/st-cancel
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        diagnosis.st_action_cancel()
        return {
            'success': True,
            'message': 'Cancelled successfully'
        }

    @http.route('/api/diagnosis/agree', type='json', auth='user', methods=['POST'])
    def customer_agree(self, **kwargs):
        """
        Customer agrees to diagnosis
        POST /api/diagnosis/agree
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        diagnosis.action_agree()
        return {
            'success': True,
            'message': 'Customer agreed successfully'
        }

    @http.route('/api/diagnosis/disagree', type='json', auth='user', methods=['POST'])
    def customer_disagree(self, **kwargs):
        """
        Customer disagrees to diagnosis
        POST /api/diagnosis/disagree
        Body: {"diagnosis_id": 123}
        """
        diagnosis_id = kwargs.get('diagnosis_id')
        if not diagnosis_id:
            return {'error': 'diagnosis_id required'}

        diagnosis = request.env['diagnosis.repair'].browse(diagnosis_id)
        if not diagnosis.exists():
            return {'error': 'Diagnosis repair not found'}

        diagnosis.action_disagree()
        return {
            'success': True,
            'message': 'Customer disagreed successfully'
        }

# from odoo import http, fields
# from odoo.http import request
# import json
# from datetime import datetime
# from collections import defaultdict
#
#
# class ConsumptionAPI(http.Controller):
#
#     # =========================================================
#     # 1. GET CONSUMPTION DETAILS
#     # =========================================================
#     @http.route('/api/consumption/<int:diagnosis_id>', type='http', auth='user', methods=['GET'], csrf=False)
#     def get_consumption_details(self, diagnosis_id):
#         """
#         Get all consumption details for a diagnosis repair
#         ---
#         Method: GET
#         URL: /api/consumption/<diagnosis_id>
#         Response:
#         {
#             "status": "success",
#             "data": {
#                 "diagnosis_id": 123,
#                 "diagnosis_name": "DR-2024-001",
#                 "order_no": "SO-2024-001",
#                 "total_consumed_qty": 5.0,
#                 "consumptions": [
#                     {
#                         "id": 1,
#                         "part_line_id": 10,
#                         "product_id": 100,
#                         "product_name": "Motherboard",
#                         "consume_quantity": 2.0,
#                         "consumed_status": "consumed",
#                         "stock_type": "warranty",
#                         "unit_price": 150.00,
#                         "total_price": 300.00,
#                         "serial_numbers": ["SN-001", "SN-002"],
#                         "consumed_picking_id": 50,
#                         "created_date": "2024-01-15 10:30:00"
#                     }
#                 ]
#             }
#         }
#         """
#         try:
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             # Get all consumption lines
#             consumptions = diagnosis.consume_item_ids + diagnosis.unconsume_item_ids + diagnosis.unconsume_item_history_ids
#
#             # Also get manual consumption
#             manual_consumptions = diagnosis.manual_consume_item_ids
#
#             consumption_data = []
#
#             # Process regular consumptions
#             for line in consumptions:
#                 serial_numbers = []
#                 if line.allocated_lot:
#                     serial_numbers = line.allocated_lot.mapped('name')
#
#                 consumption_data.append({
#                     'id': line.id,
#                     'part_line_id': line.part_line_id.id if line.part_line_id else False,
#                     'product_id': line.product_id.id if line.product_id else False,
#                     'product_name': line.product_id.display_name if line.product_id else '',
#                     'product_code': line.product_id.default_code if line.product_id else '',
#                     'consume_quantity': line.consume_quantity,
#                     'consumed_status': line.consumed_status,
#                     'stock_type': line.stock_type,
#                     'unit_price': line.unit_price,
#                     'total_price': line.consume_quantity * line.unit_price,
#                     'serial_numbers': serial_numbers,
#                     'consumed_picking_id': line.consumed_picking_id.id if line.consumed_picking_id else False,
#                     'picking_name': line.consumed_picking_id.name if line.consumed_picking_id else '',
#                     'picking_state': line.consumed_picking_id.state if line.consumed_picking_id else '',
#                     'new_serial': line.new_serial or '',
#                     'previous_serial': line.previous_serial or '',
#                     'extra_consumption': line.extra_consumption,
#                     'created_date': line.create_date.strftime('%Y-%m-%d %H:%M:%S') if line.create_date else '',
#                 })
#
#             # Process manual consumptions
#             for line in manual_consumptions:
#                 consumption_data.append({
#                     'id': line.id,
#                     'part_line_id': False,
#                     'product_id': line.product_id.id if line.product_id else False,
#                     'product_name': line.product_id.display_name if line.product_id else '',
#                     'product_code': line.product_id.default_code if line.product_id else '',
#                     'consume_quantity': line.consume_quantity,
#                     'consumed_status': line.consumed_status,
#                     'stock_type': line.stock_type,
#                     'unit_price': line.unit_price,
#                     'total_price': line.consume_quantity * line.unit_price,
#                     'serial_numbers': [],
#                     'consumed_picking_id': False,
#                     'picking_name': '',
#                     'picking_state': '',
#                     'new_serial': '',
#                     'previous_serial': '',
#                     'extra_consumption': False,
#                     'created_date': line.create_date.strftime('%Y-%m-%d %H:%M:%S') if line.create_date else '',
#                 })
#
#             # Calculate total consumed quantity
#             total_consumed = sum(
#                 c['consume_quantity'] for c in consumption_data if c['consumed_status'] in ['consumed', 'reconsumed'])
#
#             return self._success_response({
#                 'diagnosis_id': diagnosis.id,
#                 'diagnosis_name': diagnosis.name,
#                 'order_no': diagnosis.order_id.order_no if diagnosis.order_id else '',
#                 'total_consumed_qty': total_consumed,
#                 'consumptions': consumption_data
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 2. CREATE CONSUMPTION
#     # =========================================================
#     @http.route('/api/consumption/create', type='json', auth='user', methods=['POST'], csrf=False)
#     def create_consumption(self, **kwargs):
#         """
#         Create a new consumption record
#         ---
#         Method: POST
#         URL: /api/consumption/create
#         Request Body:
#         {
#             "diagnosis_id": 123,
#             "part_line_id": 10,
#             "consume_quantity": 2.0,
#             "stock_type": "warranty",  # "warranty" or "none"
#             "serial_numbers": ["SN-001", "SN-002"],  # Optional, for serial products
#             "new_serial": "NEW-SN-001",  # Optional, for replacement
#             "unit_price": 150.00  # Optional
#         }
#         Response:
#         {
#             "status": "success",
#             "message": "Consumption created successfully",
#             "data": {
#                 "consumption_id": 1,
#                 "consumed_status": "consumed"
#             }
#         }
#         """
#         try:
#             data = kwargs.get('params', {})
#
#             # Validate required fields
#             required_fields = ['diagnosis_id', 'part_line_id', 'consume_quantity']
#             for field in required_fields:
#                 if field not in data:
#                     return self._error_response(f"Missing required field: {field}", 400)
#
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(data['diagnosis_id'])
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             part_line = request.env['add.part'].sudo().browse(data['part_line_id'])
#             if not part_line.exists():
#                 return self._error_response("Part line not found", 404)
#
#             # Validate quantity
#             consume_qty = float(data['consume_quantity'])
#             if consume_qty <= 0:
#                 return self._error_response("Consume quantity must be greater than 0", 400)
#
#             # Check stock availability
#             available_qty = part_line.recent_stock_availability
#             if available_qty < consume_qty:
#                 return self._error_response(
#                     f"Insufficient stock. Available: {available_qty}, Requested: {consume_qty}",
#                     400
#                 )
#
#             # Determine stock type
#             stock_type = data.get('stock_type', part_line.stock_type or 'none')
#
#             # Get unit price
#             unit_price = data.get('unit_price', part_line.unit_price or 0.0)
#
#             # Create consumption
#             consumption_vals = {
#                 'so_id': diagnosis.order_id.id if diagnosis.order_id else False,
#                 'diagnosis_id': diagnosis.id,
#                 'part_line_id': part_line.id,
#                 'product_id': part_line.part_id.id,
#                 'consume_quantity': consume_qty,
#                 'consumed_status': 'consumed',
#                 'stock_type': stock_type,
#                 'unit_price': unit_price,
#                 'location_id': part_line.warehouse_location.id if part_line.warehouse_location else False,
#                 'branch_id': request.env.user.branch_id.id,
#                 'new_serial': data.get('new_serial', ''),
#                 'previous_serial': diagnosis.imei_no or '',
#             }
#
#             # Handle serial products
#             if part_line.part_id.tracking == 'serial':
#                 serial_numbers = data.get('serial_numbers', [])
#                 if len(serial_numbers) != consume_qty:
#                     return self._error_response(
#                         f"Number of serial numbers ({len(serial_numbers)}) must match consume quantity ({consume_qty})",
#                         400
#                     )
#
#                 # Find or create lots
#                 lots = request.env['stock.lot']
#                 for sn in serial_numbers:
#                     lot = request.env['stock.lot'].sudo().search([
#                         ('name', '=', sn),
#                         ('product_id', '=', part_line.part_id.id)
#                     ], limit=1)
#                     if not lot:
#                         lot = request.env['stock.lot'].sudo().create({
#                             'name': sn,
#                             'product_id': part_line.part_id.id,
#                             'company_id': request.env.company.id,
#                         })
#                     lots |= lot
#
#                 consumption_vals['allocated_lot'] = [(6, 0, lots.ids)]
#
#             # Create consumption
#             consumption = request.env['so.item.consumption'].sudo().create(consumption_vals)
#
#             # Update stock availability
#             part_line.write({
#                 'consume_qty': part_line.consume_qty + consume_qty,
#                 'stock_availability': available_qty - consume_qty
#             })
#
#             # Create stock picking for consumption
#             self._create_consumption_picking(consumption, part_line, diagnosis)
#
#             return self._success_response({
#                 'consumption_id': consumption.id,
#                 'consumed_status': consumption.consumed_status,
#                 'message': 'Consumption created successfully'
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 3. CREATE BULK CONSUMPTIONS
#     # =========================================================
#     @http.route('/api/consumption/create_bulk', type='json', auth='user', methods=['POST'], csrf=False)
#     def create_bulk_consumption(self, **kwargs):
#         """
#         Create multiple consumption records at once
#         ---
#         Method: POST
#         URL: /api/consumption/create_bulk
#         Request Body:
#         {
#             "diagnosis_id": 123,
#             "items": [
#                 {
#                     "part_line_id": 10,
#                     "consume_quantity": 2.0,
#                     "stock_type": "warranty",
#                     "serial_numbers": ["SN-001", "SN-002"]
#                 },
#                 {
#                     "part_line_id": 11,
#                     "consume_quantity": 1.0,
#                     "stock_type": "none"
#                 }
#             ]
#         }
#         """
#         try:
#             data = kwargs.get('params', {})
#
#             if 'diagnosis_id' not in data:
#                 return self._error_response("Missing diagnosis_id", 400)
#
#             if 'items' not in data or not data['items']:
#                 return self._error_response("No items to consume", 400)
#
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(data['diagnosis_id'])
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             results = []
#             errors = []
#
#             for item in data['items']:
#                 try:
#                     # Create consumption for each item
#                     part_line = request.env['add.part'].sudo().browse(item.get('part_line_id'))
#                     if not part_line.exists():
#                         errors.append(f"Part line {item.get('part_line_id')} not found")
#                         continue
#
#                     consume_qty = float(item.get('consume_quantity', 0))
#                     if consume_qty <= 0:
#                         errors.append(f"Invalid quantity for part line {part_line.id}")
#                         continue
#
#                     # Check stock
#                     if part_line.recent_stock_availability < consume_qty:
#                         errors.append(
#                             f"Insufficient stock for {part_line.part_id.display_name}. "
#                             f"Available: {part_line.recent_stock_availability}, Requested: {consume_qty}"
#                         )
#                         continue
#
#                     # Create consumption
#                     consumption_vals = {
#                         'so_id': diagnosis.order_id.id if diagnosis.order_id else False,
#                         'diagnosis_id': diagnosis.id,
#                         'part_line_id': part_line.id,
#                         'product_id': part_line.part_id.id,
#                         'consume_quantity': consume_qty,
#                         'consumed_status': 'consumed',
#                         'stock_type': item.get('stock_type', part_line.stock_type or 'none'),
#                         'unit_price': item.get('unit_price', part_line.unit_price or 0.0),
#                         'location_id': part_line.warehouse_location.id if part_line.warehouse_location else False,
#                         'branch_id': request.env.user.branch_id.id,
#                     }
#
#                     # Handle serial numbers
#                     if part_line.part_id.tracking == 'serial':
#                         serial_numbers = item.get('serial_numbers', [])
#                         if len(serial_numbers) != consume_qty:
#                             errors.append(
#                                 f"Serial count mismatch for {part_line.part_id.display_name}. "
#                                 f"Expected: {consume_qty}, Got: {len(serial_numbers)}"
#                             )
#                             continue
#
#                         lots = request.env['stock.lot']
#                         for sn in serial_numbers:
#                             lot = request.env['stock.lot'].sudo().search([
#                                 ('name', '=', sn),
#                                 ('product_id', '=', part_line.part_id.id)
#                             ], limit=1)
#                             if not lot:
#                                 lot = request.env['stock.lot'].sudo().create({
#                                     'name': sn,
#                                     'product_id': part_line.part_id.id,
#                                     'company_id': request.env.company.id,
#                                 })
#                             lots |= lot
#                         consumption_vals['allocated_lot'] = [(6, 0, lots.ids)]
#
#                     consumption = request.env['so.item.consumption'].sudo().create(consumption_vals)
#
#                     # Update part line
#                     part_line.write({
#                         'consume_qty': part_line.consume_qty + consume_qty,
#                         'stock_availability': part_line.recent_stock_availability - consume_qty
#                     })
#
#                     results.append({
#                         'consumption_id': consumption.id,
#                         'part_line_id': part_line.id,
#                         'product_name': part_line.part_id.display_name,
#                         'consumed_quantity': consume_qty,
#                         'status': 'success'
#                     })
#
#                 except Exception as e:
#                     errors.append(f"Error for item {item.get('part_line_id')}: {str(e)}")
#
#             # Create consolidated stock picking if there are successful consumptions
#             if results:
#                 # Group all successful consumptions by location
#                 consumption_ids = [r['consumption_id'] for r in results]
#                 consumptions = request.env['so.item.consumption'].sudo().browse(consumption_ids)
#                 self._create_consumption_picking_bulk(consumptions, diagnosis)
#
#             return self._success_response({
#                 'total_processed': len(data['items']),
#                 'success_count': len(results),
#                 'error_count': len(errors),
#                 'results': results,
#                 'errors': errors
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 4. GET PENDING CONSUMPTIONS
#     # =========================================================
#     @http.route('/api/consumption/pending/<int:diagnosis_id>', type='http', auth='user', methods=['GET'], csrf=False)
#     def get_pending_consumptions(self, diagnosis_id):
#         """
#         Get all pending consumption items for a diagnosis
#         ---
#         Method: GET
#         URL: /api/consumption/pending/<diagnosis_id>
#         """
#         try:
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             pending_consumptions = diagnosis.consume_item_ids.filtered(
#                 lambda x: x.consumed_status in ['pending', 'in_approval']
#             )
#
#             data = []
#             for line in pending_consumptions:
#                 data.append({
#                     'id': line.id,
#                     'part_line_id': line.part_line_id.id if line.part_line_id else False,
#                     'product_id': line.product_id.id if line.product_id else False,
#                     'product_name': line.product_id.display_name if line.product_id else '',
#                     'consume_quantity': line.consume_quantity,
#                     'consumed_status': line.consumed_status,
#                     'stock_type': line.stock_type,
#                     'unit_price': line.unit_price,
#                     'total_price': line.consume_quantity * line.unit_price,
#                     'created_date': line.create_date.strftime('%Y-%m-%d %H:%M:%S') if line.create_date else '',
#                 })
#
#             return self._success_response({
#                 'diagnosis_id': diagnosis.id,
#                 'diagnosis_name': diagnosis.name,
#                 'pending_count': len(data),
#                 'pending_consumptions': data
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 5. REVERSE CONSUMPTION (UNCONSUME)
#     # =========================================================
#     @http.route('/api/consumption/reverse/<int:consumption_id>', type='json', auth='user', methods=['POST'], csrf=False)
#     def reverse_consumption(self, consumption_id, **kwargs):
#         """
#         Reverse a consumption (unconsume)
#         ---
#         Method: POST
#         URL: /api/consumption/reverse/<consumption_id>
#         Request Body:
#         {
#             "reason": "Wrong part consumed"  # Optional
#         }
#         Response:
#         {
#             "status": "success",
#             "message": "Consumption reversed successfully"
#         }
#         """
#         try:
#             consumption = request.env['so.item.consumption'].sudo().browse(consumption_id)
#             if not consumption.exists():
#                 return self._error_response("Consumption not found", 404)
#
#             if consumption.consumed_status not in ['consumed', 'in_approval']:
#                 return self._error_response(
#                     f"Cannot reverse consumption with status: {consumption.consumed_status}",
#                     400
#                 )
#
#             # Update part line stock
#             if consumption.part_line_id:
#                 consumption.part_line_id.write({
#                     'consume_qty': consumption.part_line_id.consume_qty - consumption.consume_quantity,
#                     'stock_availability': consumption.part_line_id.recent_stock_availability + consumption.consume_quantity
#                 })
#
#             # Update consumption status
#             consumption.write({
#                 'consumed_status': 'unconsumed'
#             })
#
#             # If there's a picking, handle reversal
#             if consumption.consumed_picking_id:
#                 # Create return picking
#                 self._create_return_picking(consumption)
#
#             data = kwargs.get('params', {})
#             reason = data.get('reason', '')
#
#             # Log the reversal
#             request.env['service.transaction.log'].sudo().create({
#                 'service_order_id': consumption.so_id.id if consumption.so_id else False,
#                 'note': f"Consumption reversed: {consumption.product_id.display_name} x {consumption.consume_quantity}. Reason: {reason}",
#                 'user_id': request.env.user.id,
#             })
#
#             return self._success_response({
#                 'consumption_id': consumption.id,
#                 'new_status': consumption.consumed_status,
#                 'message': 'Consumption reversed successfully'
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 6. APPROVE CONSUMPTION (for warranty parts)
#     # =========================================================
#     @http.route('/api/consumption/approve/<int:consumption_id>', type='json', auth='user', methods=['POST'], csrf=False)
#     def approve_consumption(self, consumption_id, **kwargs):
#         """
#         Approve a consumption (for warranty parts in non-warranty repairs)
#         ---
#         Method: POST
#         URL: /api/consumption/approve/<consumption_id>
#         """
#         try:
#             consumption = request.env['so.item.consumption'].sudo().browse(consumption_id)
#             if not consumption.exists():
#                 return self._error_response("Consumption not found", 404)
#
#             if consumption.consumed_status != 'in_approval':
#                 return self._error_response(
#                     f"Cannot approve consumption with status: {consumption.consumed_status}",
#                     400
#                 )
#
#             # Update status
#             consumption.write({
#                 'consumed_status': 'consumed'
#             })
#
#             # Update picking if exists
#             if consumption.consumed_picking_id:
#                 consumption.consumed_picking_id.write({
#                     'state': 'done'
#                 })
#
#             return self._success_response({
#                 'consumption_id': consumption.id,
#                 'new_status': consumption.consumed_status,
#                 'message': 'Consumption approved successfully'
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 7. GET CONSUMPTION SUMMARY
#     # =========================================================
#     @http.route('/api/consumption/summary/<int:diagnosis_id>', type='http', auth='user', methods=['GET'], csrf=False)
#     def get_consumption_summary(self, diagnosis_id):
#         """
#         Get consumption summary for a diagnosis
#         ---
#         Method: GET
#         URL: /api/consumption/summary/<diagnosis_id>
#         """
#         try:
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             # Get all consumptions
#             consumptions = diagnosis.consume_item_ids
#             manual_consumptions = diagnosis.manual_consume_item_ids
#
#             summary = {
#                 'diagnosis_id': diagnosis.id,
#                 'diagnosis_name': diagnosis.name,
#                 'order_no': diagnosis.order_id.order_no if diagnosis.order_id else '',
#                 'customer': diagnosis.customer.name if diagnosis.customer else '',
#                 'summary': {
#                     'total_consumed': 0,
#                     'total_in_approval': 0,
#                     'total_pending': 0,
#                     'total_unconsumed': 0,
#                     'total_reconsumed': 0,
#                     'total_quantity': 0,
#                     'total_value': 0,
#                 },
#                 'by_stock_type': {
#                     'warranty': {'quantity': 0, 'value': 0},
#                     'none': {'quantity': 0, 'value': 0},
#                 },
#                 'by_product': []
#             }
#
#             # Combine all consumptions
#             all_consumptions = consumptions + manual_consumptions
#
#             product_summary = {}
#
#             for line in all_consumptions:
#                 qty = line.consume_quantity
#                 value = qty * line.unit_price
#                 status = line.consumed_status
#                 stock_type = line.stock_type or 'none'
#
#                 # Update summary totals
#                 summary['summary']['total_quantity'] += qty
#                 summary['summary']['total_value'] += value
#
#                 if status == 'consumed':
#                     summary['summary']['total_consumed'] += qty
#                 elif status == 'in_approval':
#                     summary['summary']['total_in_approval'] += qty
#                 elif status == 'pending':
#                     summary['summary']['total_pending'] += qty
#                 elif status == 'unconsumed':
#                     summary['summary']['total_unconsumed'] += qty
#                 elif status == 'reconsumed':
#                     summary['summary']['total_reconsumed'] += qty
#
#                 # Update stock type summary
#                 if stock_type in summary['by_stock_type']:
#                     summary['by_stock_type'][stock_type]['quantity'] += qty
#                     summary['by_stock_type'][stock_type]['value'] += value
#
#                 # Product summary
#                 product_name = line.product_id.display_name if line.product_id else 'Unknown'
#                 if product_name not in product_summary:
#                     product_summary[product_name] = {
#                         'product_id': line.product_id.id if line.product_id else False,
#                         'product_name': product_name,
#                         'quantity': 0,
#                         'value': 0,
#                         'stock_type': stock_type,
#                         'consumptions': []
#                     }
#                 product_summary[product_name]['quantity'] += qty
#                 product_summary[product_name]['value'] += value
#                 product_summary[product_name]['consumptions'].append({
#                     'id': line.id,
#                     'quantity': qty,
#                     'unit_price': line.unit_price,
#                     'status': status,
#                     'serial_numbers': line.allocated_lot.mapped('name') if line.allocated_lot else [],
#                 })
#
#             summary['by_product'] = list(product_summary.values())
#
#             return self._success_response(summary)
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 8. VALIDATE CONSUMPTION
#     # =========================================================
#     @http.route('/api/consumption/validate', type='json', auth='user', methods=['POST'], csrf=False)
#     def validate_consumption(self, **kwargs):
#         """
#         Validate if consumption is possible
#         ---
#         Method: POST
#         URL: /api/consumption/validate
#         Request Body:
#         {
#             "diagnosis_id": 123,
#             "part_line_id": 10,
#             "consume_quantity": 2.0
#         }
#         """
#         try:
#             data = kwargs.get('params', {})
#
#             required_fields = ['diagnosis_id', 'part_line_id', 'consume_quantity']
#             for field in required_fields:
#                 if field not in data:
#                     return self._error_response(f"Missing required field: {field}", 400)
#
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(data['diagnosis_id'])
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             part_line = request.env['add.part'].sudo().browse(data['part_line_id'])
#             if not part_line.exists():
#                 return self._error_response("Part line not found", 404)
#
#             consume_qty = float(data['consume_quantity'])
#
#             # Validation checks
#             validation = {
#                 'valid': True,
#                 'errors': [],
#                 'warnings': [],
#                 'data': {
#                     'part_name': part_line.part_id.display_name if part_line.part_id else '',
#                     'available_stock': part_line.recent_stock_availability,
#                     'requested_quantity': consume_qty,
#                     'total_planned_quantity': part_line.total_consume_qty,
#                     'already_consumed': part_line.consume_qty,
#                     'stock_type': part_line.stock_type,
#                     'is_serial_tracking': part_line.part_id.tracking == 'serial' if part_line.part_id else False,
#                     'warehouse_location': part_line.warehouse_location.name if part_line.warehouse_location else '',
#                 }
#             }
#
#             # Check stock availability
#             if part_line.recent_stock_availability < consume_qty:
#                 validation['valid'] = False
#                 validation['errors'].append(
#                     f"Insufficient stock. Available: {part_line.recent_stock_availability}, Required: {consume_qty}"
#                 )
#
#             # Check if already fully consumed
#             remaining_qty = part_line.total_consume_qty - part_line.consume_qty
#             if remaining_qty < consume_qty:
#                 validation['valid'] = False
#                 validation['errors'].append(
#                     f"Exceeds remaining quantity. Remaining: {remaining_qty}, Requested: {consume_qty}"
#                 )
#
#             # Check diagnosis status
#             if diagnosis.is_diagnosis_complete:
#                 validation['warnings'].append("Diagnosis is already complete. Consumption may be restricted.")
#
#             # Check for serial products
#             if part_line.part_id and part_line.part_id.tracking == 'serial':
#                 available_lots = part_line.default_lot
#                 validation['data']['available_lots'] = available_lots.mapped('name')
#                 validation['data']['available_lot_count'] = len(available_lots)
#                 if len(available_lots) < consume_qty:
#                     validation['valid'] = False
#                     validation['errors'].append(
#                         f"Insufficient serial numbers. Available: {len(available_lots)}, Required: {consume_qty}"
#                     )
#
#             return self._success_response(validation)
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 9. GET PART AVAILABILITY
#     # =========================================================
#     @http.route('/api/consumption/availability/<int:diagnosis_id>', type='http', auth='user', methods=['GET'],
#                 csrf=False)
#     def get_availability(self, diagnosis_id):
#         """
#         Get availability of all parts for consumption
#         ---
#         Method: GET
#         URL: /api/consumption/availability/<diagnosis_id>
#         """
#         try:
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             parts_availability = []
#
#             for part_line in diagnosis.add_part_line:
#                 # Calculate availability
#                 available = part_line.recent_stock_availability
#                 required = part_line.total_consume_qty
#                 consumed = part_line.consume_qty
#                 remaining = required - consumed
#
#                 # Get serial numbers if applicable
#                 serials = []
#                 if part_line.part_id and part_line.part_id.tracking == 'serial':
#                     serials = part_line.default_lot.mapped('name')
#
#                 parts_availability.append({
#                     'part_line_id': part_line.id,
#                     'product_id': part_line.part_id.id if part_line.part_id else False,
#                     'product_name': part_line.part_id.display_name if part_line.part_id else '',
#                     'part_number': part_line.part_num.name if part_line.part_num else '',
#                     'stock_type': part_line.stock_type,
#                     'available_stock': available,
#                     'required_quantity': required,
#                     'consumed_quantity': consumed,
#                     'remaining_quantity': remaining,
#                     'can_consume': available >= remaining and remaining > 0,
#                     'shortage': max(0, remaining - available),
#                     'serial_numbers': serials,
#                     'serial_count': len(serials),
#                     'warehouse_location': part_line.warehouse_location.name if part_line.warehouse_location else '',
#                     'st_state': part_line.st_state,
#                 })
#
#             return self._success_response({
#                 'diagnosis_id': diagnosis.id,
#                 'diagnosis_name': diagnosis.name,
#                 'parts': parts_availability,
#                 'summary': {
#                     'total_parts': len(parts_availability),
#                     'available_to_consume': sum(1 for p in parts_availability if p['can_consume']),
#                     'total_shortage': sum(p['shortage'] for p in parts_availability),
#                 }
#             })
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # 10. GET CONSUMPTION HISTORY
#     # =========================================================
#     @http.route('/api/consumption/history/<int:diagnosis_id>', type='http', auth='user', methods=['GET'], csrf=False)
#     def get_consumption_history(self, diagnosis_id):
#         """
#         Get full consumption history including unconsumed and reconsumed
#         ---
#         Method: GET
#         URL: /api/consumption/history/<diagnosis_id>
#         """
#         try:
#             diagnosis = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
#             if not diagnosis.exists():
#                 return self._error_response("Diagnosis not found", 404)
#
#             history = {
#                 'diagnosis_id': diagnosis.id,
#                 'diagnosis_name': diagnosis.name,
#                 'status_changes': [],
#                 'consumptions': [],
#                 'unconsumptions': [],
#                 'reconsumptions': []
#             }
#
#             # Get all consumption records
#             all_consumptions = diagnosis.consume_item_ids + diagnosis.unconsume_item_ids + diagnosis.unconsume_item_history_ids
#
#             for line in all_consumptions:
#                 record = {
#                     'id': line.id,
#                     'product_name': line.product_id.display_name if line.product_id else '',
#                     'quantity': line.consume_quantity,
#                     'status': line.consumed_status,
#                     'unit_price': line.unit_price,
#                     'total': line.consume_quantity * line.unit_price,
#                     'stock_type': line.stock_type,
#                     'serial_numbers': line.allocated_lot.mapped('name') if line.allocated_lot else [],
#                     'picking_name': line.consumed_picking_id.name if line.consumed_picking_id else '',
#                     'created_date': line.create_date.strftime('%Y-%m-%d %H:%M:%S') if line.create_date else '',
#                     'created_by': line.create_uid.name if line.create_uid else '',
#                 }
#
#                 if line.consumed_status == 'unconsumed':
#                     history['unconsumptions'].append(record)
#                 elif line.consumed_status == 'reconsumed':
#                     history['reconsumptions'].append(record)
#                 else:
#                     history['consumptions'].append(record)
#
#             return self._success_response(history)
#
#         except Exception as e:
#             return self._error_response(str(e), 500)
#
#     # =========================================================
#     # HELPER METHODS
#     # =========================================================
#
#     def _create_consumption_picking(self, consumption, part_line, diagnosis):
#         """Create stock picking for consumption"""
#         try:
#             location_id = part_line.warehouse_location.id if part_line.warehouse_location else False
#             if not location_id:
#                 return False
#
#             move_vals = {
#                 'product_id': part_line.part_id.id,
#                 'name': part_line.part_id.display_name,
#                 'product_uom': part_line.part_id.uom_id.id,
#                 'product_uom_qty': consumption.consume_quantity,
#                 'location_id': location_id,
#                 'location_dest_id': 5,  # Customer location
#             }
#
#             picking_type = request.env['stock.picking.type'].sudo().search([
#                 ('warehouse_id', '=', request.env['stock.warehouse'].sudo().search([
#                     ('lot_stock_id', '=', location_id)
#                 ], limit=1).id),
#                 ('code', '=', 'outgoing')
#             ], limit=1)
#
#             if picking_type:
#                 picking = request.env['stock.picking'].sudo().create({
#                     'partner_id': diagnosis.customer.id or request.env.user.partner_id.id,
#                     'location_id': location_id,
#                     'location_dest_id': 5,
#                     'picking_type_id': picking_type.id,
#                     'move_ids_without_package': [(0, 0, move_vals)],
#                     'is_so_consumption_delivery': True,
#                     'origin': diagnosis.name,
#                 })
#
#                 if picking:
#                     picking.action_confirm()
#                     consumption.write({
#                         'consumed_picking_id': picking.id
#                     })
#
#         except Exception as e:
#             # Log error but don't fail the consumption
#             pass
#
#     def _create_consumption_picking_bulk(self, consumptions, diagnosis):
#         """Create bulk stock picking for multiple consumptions"""
#         if not consumptions:
#             return
#
#         # Group by location
#         location_groups = defaultdict(list)
#         for consumption in consumptions:
#             if consumption.part_line_id and consumption.part_line_id.warehouse_location:
#                 location_groups[consumption.part_line_id.warehouse_location.id].append(consumption)
#
#         for location_id, cons_list in location_groups.items():
#             moves = []
#             for cons in cons_list:
#                 if cons.part_line_id and cons.part_line_id.part_id:
#                     moves.append((0, 0, {
#                         'product_id': cons.part_line_id.part_id.id,
#                         'name': cons.part_line_id.part_id.display_name,
#                         'product_uom': cons.part_line_id.part_id.uom_id.id,
#                         'product_uom_qty': cons.consume_quantity,
#                         'location_id': location_id,
#                         'location_dest_id': 5,
#                     }))
#
#             if moves:
#                 picking_type = request.env['stock.picking.type'].sudo().search([
#                     ('warehouse_id', '=', request.env['stock.warehouse'].sudo().search([
#                         ('lot_stock_id', '=', location_id)
#                     ], limit=1).id),
#                     ('code', '=', 'outgoing')
#                 ], limit=1)
#
#                 if picking_type:
#                     picking = request.env['stock.picking'].sudo().create({
#                         'partner_id': diagnosis.customer.id or request.env.user.partner_id.id,
#                         'location_id': location_id,
#                         'location_dest_id': 5,
#                         'picking_type_id': picking_type.id,
#                         'move_ids_without_package': moves,
#                         'is_so_consumption_delivery': True,
#                         'origin': diagnosis.name,
#                     })
#
#                     if picking:
#                         picking.action_confirm()
#                         for cons in cons_list:
#                             cons.write({
#                                 'consumed_picking_id': picking.id
#                             })
#
#     def _create_return_picking(self, consumption):
#         """Create return picking for reversed consumption"""
#         try:
#             if not consumption.consumed_picking_id:
#                 return
#
#             source_picking = consumption.consumed_picking_id
#
#             move_vals = {
#                 'product_id': consumption.product_id.id,
#                 'name': consumption.product_id.display_name,
#                 'product_uom': consumption.product_id.uom_id.id,
#                 'product_uom_qty': consumption.consume_quantity,
#                 'location_id': source_picking.location_dest_id.id,
#                 'location_dest_id': source_picking.location_id.id,
#             }
#
#             picking_type = request.env['stock.picking.type'].sudo().search([
#                 ('code', '=', 'incoming')
#             ], limit=1)
#
#             if picking_type:
#                 request.env['stock.picking'].sudo().create({
#                     'partner_id': request.env.user.partner_id.id,
#                     'location_id': source_picking.location_dest_id.id,
#                     'location_dest_id': source_picking.location_id.id,
#                     'picking_type_id': picking_type.id,
#                     'move_ids_without_package': [(0, 0, move_vals)],
#                     'origin': f"Return from {source_picking.name}",
#                 })
#
#         except Exception as e:
#             pass
#
#     def _success_response(self, data):
#         """Format success response"""
#         return request.make_response(
#             json.dumps({
#                 'status': 'success',
#                 'data': data
#             }),
#             headers={'Content-Type': 'application/json'}
#         )
#
#     def _error_response(self, message, status_code=400):
#         """Format error response"""
#         return request.make_response(
#             json.dumps({
#                 'status': 'error',
#                 'message': message
#             }),
#             status=status_code,
#             headers={'Content-Type': 'application/json'}
#         )