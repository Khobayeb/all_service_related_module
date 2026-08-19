from numpy.distutils.fcompiler import none

from odoo import http
from odoo.http import request,Response
import json
from datetime import datetime


class DiagnosisRepairAPI(http.Controller):

    @http.route('/api/diagnosis_repair_lines_api', type='http', methods=['POST'], auth="none", csrf=False)
    def create_diagnosis_repair_line(self, **post):
        try:
            diagnosis_status = post.get("diagnosis_status")

            is_part_required_val = post.get("is_part_required")
            is_part_required = False
            if is_part_required_val is not None:
                is_part_required = str(is_part_required_val).lower() in ['true', '1', 'yes']

            if diagnosis_status and diagnosis_status.lower() in ('cancel',):
                diagnosis_reason = post.get("diagnosis_reason")
                tag = request.env['reason.type'].sudo().search([('id', '=', int(diagnosis_reason))], limit=1)
                diagnosis_reason_id = tag


            else:
                diagnosis_reason_id = False

            # Try to find an existing record
            # Create if not found
            defect_type = post.get("defect_type")
            defect_type_id = False
            if defect_type:
                tag = request.env['defect.type'].sudo().search([('name', '=', defect_type)], limit=1)
                if not tag:
                    tag = request.env['defect.type'].sudo().create({'name': defect_type})
                defect_type_id = tag.id

            # Try to find an existing record
            # Create if not found
            solution_type = post.get("solution_type")
            solution_type_id = False
            if solution_type:
                tag = request.env['solution.type'].sudo().search([('name', '=', solution_type)], limit=1)
                if not tag:
                    tag = request.env['solution.type'].sudo().create({'name': solution_type})
                solution_type_id = tag.id

            # Try to find an existing record
            # Create if not found
            possible_solution = post.get("possible_solution")
            possible_solution_id = False
            if possible_solution:
                tag = request.env['possible.solution.lines'].sudo().search([('possible_solution', '=', possible_solution)], limit=1)
                if not tag:
                    tag = request.env['possible.solution.lines'].sudo().create({'possible_solution': possible_solution})
                possible_solution_id = tag.id

            # Try to find an existing record
            # Create if not found
            engineer_observation = post.get("engineer_observation")
            engineer_observation_id = False
            if engineer_observation:
                tag = request.env['engineer.observation'].sudo().search([('engineer_observation', '=', engineer_observation)], limit=1)
                if not tag:
                    tag = request.env['engineer.observation'].sudo().create({'engineer_observation': engineer_observation})
                engineer_observation_id = tag.id

            possible_delivery_date = post.get("possible_delivery_date")
            if possible_delivery_date:
                try:
                    possible_delivery_date = datetime.strptime(possible_delivery_date, "%m/%d/%Y").strftime("%Y-%m-%d")
                except ValueError:
                    pass
            faulty_tag = post.get("faulty_tag") if post.get("faulty_tag") else ''
            remarks = post.get("remarks") if post.get("remarks") else ''
            customer_confirmation = post.get("customer_confirmation") if post.get("customer_confirmation") else 'confirmed'

            # Create the diagnosis record
            record = request.env['diagnosis.repair.lines'].sudo().create({
                "diagnosis_status": diagnosis_status,
                "is_part_required": is_part_required,
                "failed_reason": diagnosis_reason_id,
                "defect_type": defect_type_id,
                "solution_type": solution_type_id,
                "possible_solution": possible_solution_id,
                "engineer_observation": engineer_observation_id,
                "possible_delivery_date": possible_delivery_date,
                "customer_confirmation": customer_confirmation,
                "faulty_tag": faulty_tag,
                "remarks": remarks,
            })
            response_data = {
                "status": "success",
                "message": "Record created successfully",
                "id": record.id
            }

            return Response(json.dumps(response_data), content_type='application/json', status=200)

        except Exception as e:
            error_response = {
                "status": "error",
                "message": str(e)
            }
            return Response(json.dumps(error_response), content_type='application/json', status=500)

    @http.route('/api/diagnosis_repair_form_api/<int:diagnosis_id>/<int:symptoms_id>', type='http', methods=['GET'], auth="none", csrf=False)
    def get_diagnosis_repair_form_data(self, symptoms_id):
        try:
            print('<' * 50, "Test")
            # Fetch the DiagnosisRepair record by ID
            symptoms_type = request.env['symptoms.type'].sudo().browse(symptoms_id)
            if not symptoms_type.exists():
                return Response(
                    json.dumps({"status": "failure", "message": "Diagnosis Repair record not found"}),
                    content_type='application/json;charset=utf-8', status=404
                )
            # Use direct search to bypass the domain that's causing the singleton error
            possible_solution_lines = request.env['possible.solution.lines'].sudo().search([
                ('symptoms_type', '=', symptoms_type.id)
            ])
            print("|" * 50, possible_solution_lines)
            # Prepare diagnosis repair lines data with explicit serialization
            possible_solution_lines_data = []
            for line in possible_solution_lines:
                line_data = {
                    'possible_solution_id': line.id,
                    'possible_solution': line.possible_solution,
                }
                possible_solution_lines_data.append(line_data)

            print("{"*50, symptoms_type.defect_type.id)
            defect_type = request.env['defect.type'].sudo().search([('id', '=', symptoms_type.defect_type.id)])
            print("}"*50, defect_type)
            defect_type_lines_data = []
            for line in defect_type:
                line_data = {
                    'defect_type_id': line.id,
                    'defect_type': line.name,
                }
                defect_type_lines_data.append(line_data)
            # Prepare the main data dictionary with explicit serialization
            data = {
                'possible_solution_lines': possible_solution_lines_data,
                'defect_type_lines': defect_type_lines_data,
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

    class DiagnosisRepairController(http.Controller):

        @http.route('/api/symptoms_list/<int:service_order>', type='http', auth="none", methods=['GET'], csrf=False)
        def get_symptoms_list(self, service_order):
            try:
                # Fetch the DiagnosisRepair record
                diagnosis_repair = request.env['diagnosis.repair'].sudo().search([('order_id', '=', service_order)], limit=1)
                if not diagnosis_repair.exists():
                    return Response(
                        json.dumps({"status": "failure", "message": "Diagnosis Repair record not found"}),
                        content_type='application/json;charset=utf-8', status=404
                    )

                # Fetch related lines
                diagnosis_repair_lines = request.env['diagnosis.repair.lines'].sudo().search([
                    ('diagnosis_repair', '=', diagnosis_repair.id)
                ])

                # Build the response list (flat structure)
                symptoms_list = []
                for line in diagnosis_repair_lines:
                    if line.symptoms:
                        symptoms_list.append({
                            "id": line.symptoms.id,
                            "name": line.symptoms.symptom or line.symptoms.display_name or None
                        })

                # Return response
                return Response(
                    json.dumps({"status": "success", "data": symptoms_list}),
                    content_type='application/json;charset=utf-8', status=200
                )

            except Exception as e:
                import traceback
                error_traceback = traceback.format_exc()
                print("Error Traceback:", error_traceback)

                return Response(
                    json.dumps({"status": "failure", "message": str(e)}),
                    content_type='application/json;charset=utf-8', status=500
                )




    @http.route('/api/update_diagnosis_repair_lines_api', type='http', methods=['POST'], auth="public", csrf=False)
    def update_diagnosis_repair_line(self, **post):
        try:
            diagnosis_status = post.get("diagnosis_status")

            # is_part_required_val = post.get("is_part_required")
            # is_part_required = False
            # if is_part_required_val is not None:
            #     is_part_required = str(is_part_required_val).lower() in ['true', '1', 'yes']

            if diagnosis_status and diagnosis_status.lower() in ('cancel',):
                diagnosis_reason = post.get("diagnosis_reason")
            else:
                diagnosis_reason = ''

            # Try to find an existing record
            # Create if not found
            defect_type = post.get("faulty_tag")
            defect_type_id = False
            if defect_type:
                tag = request.env['defect.type'].sudo().search([('id', '=', int(defect_type))], limit=1)
                # if not tag:
                #     tag = request.env['defect.type'].sudo().create({'name': defect_type})
                defect_type_id = tag

            symptom_type = post.get("symptom_id")
            symptom_type_id = False
            if symptom_type:
                tag = request.env['symptoms.type'].sudo().search([('id', '=', int(symptom_type))], limit=1)
                # if not tag:
                #     tag = request.env['defect.type'].sudo().create({'name': defect_type})
                symptom_type_id = tag

            # Try to find an existing record
            # Create if not found
            solution_type = post.get("solution_type")
            solution_type_id = False
            if solution_type:
                tag = request.env['solution.type'].sudo().search([('name', 'ilike', solution_type)], limit=1)
                # if not tag:
                #     tag = request.env['solution.type'].sudo().create({'name': solution_type})
                solution_type_id = tag

            # Try to find an existing record
            # Create if not found
            possible_solution = post.get("possible_solution")
            possible_solution_id = False
            if possible_solution:
                tag = request.env['possible.solution.lines'].sudo().search([('id', '=', int(possible_solution))], limit=1)
                # if not tag:
                #     tag = request.env['possible.solution.lines'].sudo().create({'possible_solution': possible_solution})
                possible_solution_id = tag

            # Try to find an existing record
            # Create if not found
            engineer_observation = post.get("engineer_observation")
            engineer_observation_id = False
            if engineer_observation:
                tag = request.env['engineer.observation'].sudo().search([('id', '=', int(engineer_observation))], limit=1)
                # if not tag:
                #     tag = request.env['engineer.observation'].sudo().create({'engineer_observation': engineer_observation})
                engineer_observation_id = tag

            possible_delivery_date = post.get("possible_delivery_date")
            if possible_delivery_date:
                try:
                    possible_delivery_date = datetime.strptime(possible_delivery_date, "%m/%d/%Y").strftime("%Y-%m-%d")
                except ValueError:
                    pass
            faulty_tag = post.get("faulty_tag") if post.get("faulty_tag") else ''
            remarks = post.get("remarks") if post.get("remarks") else ''

            record_id = post.get("record_id")
            engr_id = post.get("engr_id")

            customer_confirmation = post.get("customer_confirmation") if post.get("customer_confirmation") else 'confirmed'

            record = request.env['diagnosis.repair.lines'].sudo().search([
                ('onsite_job_id', '=', int(record_id)),
                # ('engineer', '=', int(engr_id)),
            ])

            if not record:
                return Response(
                    json.dumps({
                        "status": "error",
                        "message": "Record not found"
                    }),
                    content_type='application/json',
                    status=404
                )

            created_parts = []
            parts = post.get("parts", [])
            stock_type_map = {
                "warranty": "warranty",
                "non-warranty": "none",
                "non_warranty": "none",
                "none": "none",
            }

            # Create the diagnosis record
            if record:
                record.write({
                "diagnosis_status": diagnosis_status,
                # "is_part_required": is_part_required,
                "diagnosis_reason": diagnosis_reason,
                "defect_type": defect_type_id,
                "solution_type": solution_type_id,
                "symptoms": symptom_type_id,
                "possible_solution": possible_solution_id,
                "engineer_observation": engineer_observation_id,
                "possible_delivery_date": possible_delivery_date,
                # "customer_confirmation": customer_confirmation,
                # "faulty_tag": faulty_tag.name,
                "remarks": remarks,

                "is_part_required" : True if parts else False,
            })

                # ---- Add parts ----


                if isinstance(parts, str):
                    try:
                        parts = json.loads(parts)
                    except (ValueError, TypeError):
                        parts = []

                if not isinstance(parts, list):
                    parts = []

                incoming_part_ids = set()
                for part in parts:
                    if not isinstance(part, dict):
                        continue
                    pid = part.get("part_id")
                    if pid:
                        try:
                            incoming_part_ids.add(int(pid))
                        except (ValueError, TypeError):
                            continue

                existing_parts = request.env['add.part'].sudo().search([
                    ('diagnosis_line_id', '=', record.id),
                ])
                parts_to_remove = existing_parts.filtered(
                    lambda p: p.part_id.id not in incoming_part_ids
                )
                if parts_to_remove:
                    deleted_parts = parts_to_remove.ids
                    parts_to_remove.unlink()

                for part in parts:
                    if not isinstance(part, dict):
                        continue  # skip malformed entries instead of crashing
                    part_id = part.get("part_id")
                    if not part_id:
                        continue

                    raw_stock_type = str(part.get("stock_type", "")).lower()
                    stock_type = stock_type_map.get(raw_stock_type, "none")

                    # Resolve warehouse_id -> stock.location (lot_stock_id)
                    warehouse_location_id = False
                    location_id = part.get("location_id")
                    if location_id:
                        warehouse_location_id = request.env['stock.location'].sudo().browse(int(location_id))


                    pricelist_id = part.get("price_list_id")
                    qty = part.get("quantity", 1)
                    unit_price = part.get("price", 0)

                    vals = {
                        "diagnosis_id": record.diagnosis_repair.id,
                        "diagnosis_line_id": record.id,
                        "symptom_id": record.symptoms.id,
                        "part_id": int(part_id),
                        "stock_type": stock_type,
                        "warehouse_location": warehouse_location_id.id,
                        "pricelist_id": int(pricelist_id) if pricelist_id else False,
                        "total_consume_qty": qty,
                        "unit_price": unit_price,
                        "new_serial": part.get("serial_no") or False,
                        "company_id": request.env.company.id,
                    }

                    duplicate = request.env['add.part'].sudo().search([
                        ('diagnosis_id', '=', vals["diagnosis_id"]),
                        ('diagnosis_line_id', '=', vals["diagnosis_line_id"]),
                        ('symptom_id', '=', vals["symptom_id"]),
                        ('part_id', '=', vals["part_id"]),
                        ('stock_type', '=', vals["stock_type"]),
                        ('warehouse_location', '=', vals["warehouse_location"]),
                        ('pricelist_id', '=', vals["pricelist_id"]),
                        ('total_consume_qty', '=', vals["total_consume_qty"]),
                        ('unit_price', '=', vals["unit_price"]),
                        ('new_serial', '=', vals["new_serial"]),
                        ('company_id', '=', vals["company_id"]),
                    ], limit=1)

                    if not duplicate:
                        new_part = request.env['add.part'].sudo().create(vals)

                        # currency_id and requisition "quantity" are onchange-only fields,
                        # so set them manually to mirror UI behaviour
                        currency_id = (
                            new_part.pricelist_id.currency_id.id
                            if new_part.pricelist_id
                            else new_part.company_id.currency_id.id
                        )

                        required_qty = 0
                        if new_part.recent_stock_availability < new_part.total_consume_qty:
                            required_qty = abs(new_part.recent_stock_availability - new_part.total_consume_qty)

                        new_part.write({
                            "currency_id": currency_id,
                            "quantity": required_qty,
                        })

                        created_parts.append(new_part.id)

                response_data = {
                    "status": "success",
                    "message": "Record updated successfully",
                    "id": record.id,
                    "part_ids": created_parts,
                }

            return Response(json.dumps(response_data), content_type='application/json', status=200)

        except Exception as e:
            error_response = {
                "status": "error",
                "message": str(e)
            }
            return Response(json.dumps(error_response), content_type='application/json', status=500)


    @http.route(
        '/api/get_diagnosis_repair_lines_api',
        type='http',
        methods=['GET'],
        auth='none',
        csrf=False
    )
    def get_diagnosis_repair_line(self, **kwargs):
        try:
            record_id = kwargs.get("record_id")
            engr_id = kwargs.get("engr_id")

            if not record_id or not engr_id:
                return Response(
                    json.dumps({
                        "status": "error",
                        "message": "record_id and engr_id are required"
                    }),
                    content_type='application/json',
                    status=400
                )

            record = request.env['diagnosis.repair.lines'].sudo().search([
                ('onsite_job_id', '=', int(record_id)),
                ('engineer', '=', int(engr_id))
            ], limit=1)

            if not record:
                return Response(
                    json.dumps({
                        "status": "error",
                        "message": "Record not found"
                    }),
                    content_type='application/json',
                    status=404
                )

            # ---- Fetch related parts ----
            parts = request.env['add.part'].sudo().search([
                ('diagnosis_line_id', '=', record.id)
            ])

            parts_data = []
            for part in parts:
                parts_data.append({
                    "id": part.id,
                    "part_id": part.part_id.id if part.part_id else "",
                    "part_name": part.part_id.name if part.part_id else "",
                    "stock_type": part.stock_type or "",
                    "warehouse_location_id": part.warehouse_location.id if part.warehouse_location else "",
                    "warehouse_location_name": part.warehouse_location.display_name if part.warehouse_location else "",
                    "pricelist_id": part.pricelist_id.id if part.pricelist_id else "",
                    "quantity": part.total_consume_qty or 0,
                    "unit_price": part.unit_price or 0,
                    "currency_id": part.currency_id.id if part.currency_id else "",
                    "serial_no": part.new_serial or "",
                    "required_qty": part.quantity or 0,
                })

            response_data = {
                "status": "success",
                "data": {
                    "id": record.id,
                    "diagnosis_status": record.diagnosis_status,
                    "diagnosis_reason": record.diagnosis_reason,
                    "defect_type": record.defect_type.id if record.defect_type else "",
                    "solution_type": record.solution_type.name if record.solution_type else "",
                    "symptom_type": record.symptoms.id if record.symptoms else "",
                    "possible_solution": record.possible_solution.id if record.possible_solution else "",
                    "engineer_observation": record.engineer_observation.engineer_observation if record.engineer_observation else "",
                    "possible_delivery_date": str(
                        record.possible_delivery_date) if record.possible_delivery_date else "",
                    "faulty_tag": record.faulty_tag or "",
                    "remarks": record.remarks or "",
                    "customer_confirmation": record.customer_confirmation or "",
                    "parts": parts_data,

                }
            }

            return Response(
                json.dumps(response_data),
                content_type='application/json',
                status=200
            )

        except Exception as e:
            return Response(
                json.dumps({
                    "status": "error",
                    "message": str(e)
                }),
                content_type='application/json',
                status=500
            )