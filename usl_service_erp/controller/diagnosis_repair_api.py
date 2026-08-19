import json
from odoo import http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request, Response


class DiagnosisRepairController(http.Controller):

    @http.route('/api/diagnosis_repair/<int:diagnosis_id>', type='http', auth='none', methods=['GET'], csrf=False)
    def get_diagnosis_repair_data(self, diagnosis_id):
        try:
            print('<' * 50, "Test")
            # Fetch the DiagnosisRepair record by ID
            diagnosis_repair = request.env['diagnosis.repair'].sudo().browse(diagnosis_id)
            if not diagnosis_repair.exists():
                return Response(
                    json.dumps({"status": "failure", "message": "Diagnosis Repair record not found"}),
                    content_type='application/json;charset=utf-8', status=404
                )

            # Use direct search to bypass the domain that's causing the singleton error
            diagnosis_repair_lines = request.env['diagnosis.repair.lines'].sudo().search([
                ('diagnosis_repair', '=', diagnosis_repair.id)
            ])

            # Prepare diagnosis repair lines data with explicit serialization
            diagnosis_repair_lines_data = []
            for line in diagnosis_repair_lines:
                line_data = {
                    'rep_seq': line.rep_seq,
                    'diagnosis_status': line.diagnosis_status,
                    'symptoms': line.symptoms.id if line.symptoms else None,
                    'engineer': line.engineer.ids if line.engineer else [],
                    'possible_solution_id': line.possible_solution,
                    'possible_solution': line.possible_solution.possible_solution,
                    'engineer_observation': line.engineer_observation,
                    'diagnosis_date': line.diagnosis_date and line.diagnosis_date.strftime(
                        '%Y-%m-%d %H:%M:%S') or None,
                    'possible_delivery_date': line.possible_delivery_date and line.possible_delivery_date.strftime(
                        '%Y-%m-%d %H:%M:%S') or None,
                    'service_charge': line.service_charge,
                    'customer_confirmation': line.customer_confirmation,
                    'faulty_tag': line.faulty_tag,
                    'remarks': line.remarks if line.remarks else None,
                    'task_status1_id': line.task_status1.id if line.task_status1 else None,
                    'task_status1_name': line.task_status1.repair_status if line.task_status1 else None,
                }
                diagnosis_repair_lines_data.append(line_data)

            add_part_line = request.env['add.part'].sudo().search([
                ('diagnosis_id', '=', diagnosis_repair.id)
            ])
            print("|" * 50, add_part_line)

            # Prepare diagnosis repair lines data with explicit serialization
            add_part_lines_data = []
            for part_line in add_part_line:
                line_data = {
                    'symptom_id': part_line.symptom_id.id if part_line.symptom_id else None,
                    'part_id': part_line.part_id.id if part_line.part_id else None,
                    'part_type': part_line.part_type,
                    'stock_type': part_line.stock_type,
                    'stock_availability': part_line.stock_availability,
                    'recent_stock_availability': part_line.recent_stock_availability,
                    'defective_sno': part_line.defective_sno,
                    'total_consume_qty': part_line.total_consume_qty,
                    'lot_id': part_line.lot_id.ids if hasattr(part_line.lot_id, 'ids') else (
                        part_line.lot_id.id if part_line.lot_id else None),
                    'quantity': part_line.quantity,
                    'request_qty': part_line.request_qty,
                    'line_consume_qty': part_line.line_consume_qty,
                    'unit_price': part_line.unit_price,
                    'total_price': part_line.total_price,
                }
                add_part_lines_data.append(line_data)

            stock_request_item_ids = request.env['stock.request.item'].sudo().search([
                ('request_diagnosis_id', '=', diagnosis_repair.id)
            ])
            print("|" * 50, stock_request_item_ids)

            # Prepare diagnosis repair lines data with explicit serialization
            stock_request_data = []
            for stock_item in stock_request_item_ids:
                line_data = {
                    'request_diagnosis_id': stock_item.request_diagnosis_id.id if stock_item.request_diagnosis_id else None,
                    'dr_picking_id': stock_item.dr_picking_id.id if stock_item.dr_picking_id else None,
                    'dr_picking_state': stock_item.dr_picking_state,
                    'part_line_id': stock_item.part_line_id.id if stock_item.part_line_id else None,
                    'reference': stock_item.reference,
                    'product_id': stock_item.product_id.id if stock_item.product_id else None,
                    'stock_type': stock_item.stock_type,
                    'demand_qty': stock_item.demand_qty,
                    'modify_demand_qty': stock_item.modify_demand_qty,
                    'location_id': stock_item.location_id.id if stock_item.location_id else None,
                    'location_dest_id': stock_item.location_dest_id.id if stock_item.location_dest_id else None,
                    'state': stock_item.state,
                    'receive_status': stock_item.receive_status,
                    'show_prepare_stock_remove_button': stock_item.show_prepare_stock_remove_button,
                }
                stock_request_data.append(line_data)

            consume_item_ids = request.env['so.item.consumption'].sudo().search([
                ('diagnosis_id', '=', diagnosis_repair.id)
            ])
            print("|" * 50, consume_item_ids)

            # Prepare diagnosis repair lines data with explicit serialization
            consume_item_data = []
            for consume_item in consume_item_ids:
                line_data = {
                    'consumed_picking_id': consume_item.consumed_picking_id.id if consume_item.consumed_picking_id else None,
                    'consumed_picking_name': consume_item.consumed_picking_id.name if consume_item.consumed_picking_id else None,
                    'product_id': consume_item.product_id.id if consume_item.product_id else None,
                    'product_name': consume_item.product_id.name if consume_item.product_id else None,
                    'stock_type': consume_item.stock_type,
                    'default_location_id': consume_item.deafault_location_id.id if consume_item.deafault_location_id else None,
                    'default_location_name': consume_item.deafault_location_id.name if consume_item.deafault_location_id else None,
                    'location_id': consume_item.location_id.id if consume_item.location_id else None,
                    'location_name': consume_item.location_id.name if consume_item.location_id else None,
                    'consume_quantity': consume_item.consume_quantity,
                    'default_allocated_lot': consume_item.default_allocated_lot,
                    'allocated_lot': consume_item.allocated_lot,
                    'manual_consume_lot': consume_item.manual_consume_lot,
                    # FIXED: Check if lot_id is Many2many or Many2one field
                    'lot_id': consume_item.lot_id.ids if hasattr(consume_item.lot_id, 'ids') else (
                        consume_item.lot_id.id if consume_item.lot_id else None),
                    'return_qty': consume_item.return_qty,
                    'product_type': consume_item.product_type,
                    'last_purchase_price': consume_item.last_purchase_price,
                    'is_parts_claimed': consume_item.is_parts_claimed,
                    'is_labour_claimed': consume_item.is_labour_claimed,
                    'consumed_status': consume_item.consumed_status,
                }
                consume_item_data.append(line_data)

            # Prepare the main data dictionary with explicit serialization
            data = {
                'order_id': diagnosis_repair.order_id.id if diagnosis_repair.order_id else None,
                'order_no': diagnosis_repair.order_id.order_no if diagnosis_repair.order_id else None,
                'department_id': diagnosis_repair.department_id.id if diagnosis_repair.department_id else None,
                'department_name': diagnosis_repair.department_id.name if diagnosis_repair.department_id else None,
                'current_repair_status_id': diagnosis_repair.current_repair_status.id if diagnosis_repair.current_repair_status else None,
                'current_repair_status_name': diagnosis_repair.current_repair_status.repair_status if diagnosis_repair.current_repair_status else None,
                'repair_status_id': diagnosis_repair.repair_status_id.id if diagnosis_repair.repair_status_id else None,
                'repair_status_name': diagnosis_repair.repair_status_id.repair_status if diagnosis_repair.repair_status_id else None,
                'priority': diagnosis_repair.priority if diagnosis_repair.priority else None,
                'priority_level_duration': diagnosis_repair.priority_lavel_duration if diagnosis_repair.priority_lavel_duration else None,
                'warranty': diagnosis_repair.warranty.id if diagnosis_repair.warranty else None,
                'diagnosis_repair_lines': diagnosis_repair_lines_data,
                'necessary_parts': add_part_lines_data,
                'current_stock_request': stock_request_data,
                'consumed_parts': consume_item_data,
            }

            # Convert all values to ensure they are JSON serializable
            def make_serializable(obj):
                if isinstance(obj, (str, int, float, bool, type(None))):
                    return obj
                elif isinstance(obj, (list, tuple)):
                    return [make_serializable(item) for item in obj]
                elif isinstance(obj, dict):
                    return {key: make_serializable(value) for key, value in obj.items()}
                else:
                    # For Odoo model objects, try to get their ID or string representation
                    if hasattr(obj, 'id'):
                        return int(obj.id)
                    else:
                        return str(obj)

            # Ensure all data is serializable
            serializable_data = make_serializable(data)

            # Successful response
            return Response(
                json.dumps({"status": "success", "data": serializable_data}),
                content_type='application/json;charset=utf-8', status=200
            )

        except Exception as e:
            # Logging and returning a failure message in case of an error
            import traceback
            error_traceback = traceback.format_exc()
            print("Error Traceback:", error_traceback)
            error_message = f"An error occurred: {str(e)}"
            return Response(
                json.dumps({"status": "failure", "message": error_message}),
                content_type='application/json;charset=utf-8', status=500
            )

    @http.route('/api/diagnosis_repair/master_data', type='http', auth='none', methods=['GET'], csrf=False)
    def get_master_data(self):

        try:
            # Engineer Observations
            engineer_observations = request.env['engineer.observation'].sudo().search([
                ('active', '=', True)
            ])

            engineer_observation_data = [
                {
                    'id': rec.id,
                    'name': rec.engineer_observation
                }
                for rec in engineer_observations
            ]

            # Reason Types (Failed Reason)
            reason_types = request.env['reason.type'].sudo().search([
                ('active', '=', True)
            ])

            reason_type_data = [
                {
                    'id': rec.id,
                    'name': rec.name
                }
                for rec in reason_types
            ]

            # Defect Types
            defect_types = request.env['defect.type'].sudo().search([])

            defect_type_data = [
                {
                    'id': rec.id,
                    'name': rec.name,
                    'code': rec.code
                }
                for rec in defect_types
            ]

            # -----------------------------
            # Service Charges (ONSITE only)
            # -----------------------------
            onsite_service = request.env['service.type'].sudo().search([
                ('is_onsite', '=', True)
            ])

            service_charge_lines = request.env['fixed.labour.config'].sudo().search([
                ('service_type', 'in', onsite_service.ids)
            ])

            service_charge_data = [
                {
                    'id': rec.id,
                    'service_type': rec.service_type.name if rec.service_type else None,
                    'customer_category': rec.customer_category.name if rec.customer_category else None,
                    'customer': rec.customer.name if rec.customer else None,
                    'item_category': rec.item_category.name if rec.item_category else None,
                    'item_brand': rec.item_brand.name if rec.item_brand else None,
                    'fixed_amount': rec.fixed_amount,
                    'is_non_serial': rec.is_non_serial,
                }
                for rec in service_charge_lines
            ]

            # -----------------------------
            # Stock Type Config
            # -----------------------------
            stock_types = request.env['stock.type.config'].sudo().search([
                ('is_active', '=', True)
            ])

            stock_type_data = [
                {
                    'id': rec.id,
                    'name': rec.name,
                    'is_purchase': rec.is_purchase,
                    'is_sales': rec.is_sales,
                    'is_service': rec.is_service,
                }
                for rec in stock_types
            ]

            # -----------------------------
            pricelists = request.env['product.pricelist'].sudo().search([
                ('active', '=', True)
            ])

            pricelist_data = [
                {
                    'id': rec.id,
                    'name': rec.name,
                    'currency': rec.currency_id.name if rec.currency_id else None,
                    'company_id': rec.company_id.id if rec.company_id else None,
                    'company_name': rec.company_id.name if rec.company_id else None,
                }
                for rec in pricelists
            ]

            # -----------------------------
            # Product (Spare Parts Only)
            # -----------------------------
            spare_part = request.env['product.template'].sudo().search([
                ('is_spare_part', '=', True)
            ])

            spare_part_data = [
                {
                    'id': rec.id,
                    'name': rec.name
                }
                for rec in spare_part
            ]

            return Response(
                json.dumps({
                    'status': 'success',
                    'data': {
                        'engineer_observations': engineer_observation_data,
                        'reason_types': reason_type_data,
                        'defect_types': defect_type_data,
                        'service_charges': service_charge_data,
                        'stock_types': stock_type_data,
                        'spare_part': spare_part_data,
                        'pricelists': pricelist_data,  # ← add this

                    }
                }),
                content_type='application/json;charset=utf-8',
                status=200
            )

        except Exception as e:
            return Response(
                json.dumps({
                    'status': 'failure',
                    'message': str(e)
                }),
                content_type='application/json;charset=utf-8',
                status=500
            )

    @http.route('/api/diagnosis_repair/stock_locations', type='http', auth='none', methods=['GET'], csrf=False)
    def get_stock_locations(self, **kwargs):
        try:
            stock_type = kwargs.get('stock_type')
            user_id = kwargs.get('user_id')
            branch_id = kwargs.get('branch_id')

            if not stock_type:
                return Response(
                    json.dumps({'status': 'failure', 'message': 'stock_type is required'}),
                    content_type='application/json;charset=utf-8',
                    status=400
                )

            if not user_id:
                return Response(
                    json.dumps({'status': 'failure', 'message': 'user_id is required'}),
                    content_type='application/json;charset=utf-8',
                    status=400
                )

            user = request.env['res.users'].sudo().browse(int(user_id))
            if not user.exists():
                return Response(
                    json.dumps({'status': 'failure', 'message': 'User not found'}),
                    content_type='application/json;charset=utf-8',
                    status=404
                )

            allowed_warehouses = user.allowed_warehouse_ids
            branch_id = int(branch_id) if branch_id else False

            if stock_type == 'warranty':
                warehouse_list = allowed_warehouses.filtered(
                    lambda w: w.is_warranty_warehouse
                              and w.is_engineering_warehouse
                              and not w.is_returnable_warehouse
                              and (not branch_id or w.branch_id.id == branch_id)
                )
            elif stock_type == 'none':
                warehouse_list = allowed_warehouses.filtered(
                    lambda w: not w.is_warranty_warehouse
                              and not w.is_returnable_warehouse
                              and not w.is_non_saleable_warehouse
                              and w.is_engineering_warehouse
                              and (not branch_id or w.branch_id.id == branch_id)
                )
            else:
                return Response(
                    json.dumps({'status': 'failure', 'message': 'Invalid stock_type. Use warranty or none'}),
                    content_type='application/json;charset=utf-8',
                    status=400
                )

            locations = warehouse_list.mapped('lot_stock_id')

            location_data = [
                {
                    'id': loc.id,
                    'name': loc.name,
                    'complete_name': loc.complete_name,
                    'warehouse_id': loc.warehouse_id.id if loc.warehouse_id else None,
                    'warehouse_name': loc.warehouse_id.name if loc.warehouse_id else None,
                }
                for loc in locations
            ]

            return Response(
                json.dumps({
                    'status': 'success',
                    'stock_type': stock_type,
                    'data': location_data
                }),
                content_type='application/json;charset=utf-8',
                status=200
            )

        except Exception as e:
            return Response(
                json.dumps({'status': 'failure', 'message': str(e)}),
                content_type='application/json;charset=utf-8',
                status=500
            )




    @http.route(
        '/api/diagnosis_repair/product_stock_details',
        type='http',
        auth='none',
        methods=['GET'],
        csrf=False
    )
    def get_product_stock(self, **kwargs):

        try:
            branch_id = kwargs.get('branch_id')
            product_tmpl_id = kwargs.get('product_id')
            stock_type_id = kwargs.get('stock_type_id')

            if not branch_id:
                raise ValueError("Branch Id is required")

            if not product_tmpl_id:
                raise ValueError("Product is required")

            if not stock_type_id:
                raise ValueError("Stock Type is required")

            product_tmpl_id = int(product_tmpl_id)
            branch_id = int(branch_id)
            stock_type_id = int(stock_type_id)

            product_tmpl = request.env['product.template'].sudo().browse(product_tmpl_id)

            if not product_tmpl.exists():
                raise ValueError("Invalid product.template id")

            # -----------------------------
            # OWN BRANCH WAREHOUSES
            # -----------------------------
            own_warehouses = request.env['stock.warehouse'].sudo().search([
                ('branch_id', '=', branch_id),
                ('stock_type', '=', stock_type_id),
                ('is_non_saleable_warehouse', '=', False),
                ('is_returnable_warehouse', '=', False),
            ])

            own_locations = own_warehouses.mapped('lot_stock_id').ids

            own_qty = sum(
                request.env['stock.quant'].sudo().search([
                    ('location_id', 'in', own_locations),
                    ('product_id.product_tmpl_id', '=', product_tmpl_id)
                ]).mapped('quantity')
            )

            own_reserved_qty = sum(
                request.env['stock.quant'].sudo().search([
                    ('location_id', 'in', own_locations),
                    ('product_id.product_tmpl_id', '=', product_tmpl_id)
                ]).mapped('reserved_quantity')
            )

            # -----------------------------
            # ALL BRANCHES
            # -----------------------------
            all_warehouses = request.env['stock.warehouse'].sudo().search([
                ('stock_type', '=', stock_type_id),
                ('is_non_saleable_warehouse', '=', False),
                ('is_returnable_warehouse', '=', False),
            ])

            all_locations = all_warehouses.mapped('lot_stock_id').ids

            all_qty = sum(
                request.env['stock.quant'].sudo().search([
                    ('location_id', 'in', all_locations),
                    ('product_id.product_tmpl_id', '=', product_tmpl_id)
                ]).mapped('quantity')
            )

            all_reserved_qty = sum(
                request.env['stock.quant'].sudo().search([
                    ('location_id', 'in', all_locations),
                    ('product_id.product_tmpl_id', '=', product_tmpl_id)
                ]).mapped('reserved_quantity')
            )

            existing_cost_price_record = request.env['stock.type.cost.price'].sudo().search([
                ('stock_type_id', '=', stock_type_id),
                ('product_product_id.product_tmpl_id', '=', product_tmpl_id)
            ], limit=1)

            existing_cost_price = existing_cost_price_record.cost_price if existing_cost_price_record else 0

            return Response(
                json.dumps({
                    'status': 'success',
                    'data': {
                        'product_tmpl_id': product_tmpl.id,
                        'product_name': product_tmpl.name,
                        'own_branch_available_qty': (own_qty - own_reserved_qty),
                        'all_branch_available_qty': (all_qty - all_reserved_qty),
                        'existing_cost_price': existing_cost_price,
                    }
                }),
                content_type='application/json;charset=utf-8',
                status=200
            )

        except Exception as e:
            return Response(
                json.dumps({
                    'status': 'failure',
                    'message': str(e)
                }),
                content_type='application/json;charset=utf-8',
                status=500
            )

    @http.route('/api/start_repair', type='http', auth='user', methods=['POST'], csrf=False)
    def api_start_repair(self, **kwargs):

        try:
            data = json.loads(request.httprequest.data or "{}")

            record_id = data.get("record_id")
            engr_id = data.get("engr_id")

            if not record_id or not engr_id:
                return Response(
                    json.dumps({
                        "success": False,
                        "message": "record_id and engr_id are required."
                    }),
                    content_type="application/json",
                    status=400
                )

            record = request.env['diagnosis.repair.lines'].sudo().search([
                ('onsite_job_id', '=', int(record_id)),
                ('engineer', '=', int(engr_id)),
            ], limit=1)

            if not record:
                return Response(
                    json.dumps({
                        "success": False,
                        "message": "Repair line not found."
                    }),
                    content_type="application/json",
                    status=404
                )

            # Call your existing function
            record.start_repair()

            return Response(
                json.dumps({
                    "success": True,
                    "message": "Repair started successfully.",
                    "line_id": record.id,
                    "diagnosis_status": record.diagnosis_status,
                }),
                content_type="application/json",
                status=200
            )

        except ValidationError as e:
            return Response(
                json.dumps({
                    "success": False,
                    "message": str(e)
                }),
                content_type="application/json",
                status=400
            )

        except UserError as e:
            return Response(
                json.dumps({
                    "success": False,
                    "message": str(e)
                }),
                content_type="application/json",
                status=400
            )

        except Exception as e:
            return Response(
                json.dumps({
                    "success": False,
                    "message": str(e)
                }),
                content_type="application/json",
                status=500
            )