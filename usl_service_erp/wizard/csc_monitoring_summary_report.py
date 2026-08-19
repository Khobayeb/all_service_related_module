
from odoo import api, fields, models
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError
from collections import defaultdict
from datetime import timedelta



class ServiceOrderDeliveryAging(models.TransientModel):
    _name = "csc.monitoring.summary.report"
    _description = "CSS Monitoring Summary Report"

    start_date = fields.Date(string="Start Date", required=1)
    end_date = fields.Date(string="End Date", default=lambda self: fields.Date.today(),required=1)
    department_id = fields.Many2many('operating.unit', string='Department')
    branch_id = fields.Many2many('res.branch', string="CSS Name", required=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 readonly=True)

    datas = fields.Binary('File', readonly=True)
    datas_fname = fields.Char('Filename', readonly=True)

    def print_excel_report(self):
        for rec in self:
            start_date = rec.start_date
            end_date = rec.end_date
            department_id = rec.department_id.ids
            company_id = rec.company_id.id
            # branch_id = "1=1"
            # if rec.branch_id:
            #     branch_id = "fs.branch_name = {}".format(rec.branch_id.id)
            # dept_condition = "1=1"
            # if department_id:
            #     dept_condition = "fs.departments in {}".format(str(tuple(department_id)).replace(',)', ')'))
            # date_condition = "1=1"
            # if start_date:
            #     date_condition = "fs.order_date between '{}' and '{}' ".format(start_date, end_date)

            # Receive And Delivery Status Table


            days_difference = (end_date - start_date).days + 1
            if self.branch_id:
                branch_ids = self.branch_id.ids
            else:
                branch_ids = self.env['res.branch'].search([]).ids

            if self.department_id:
                all_departments = self.department_id
            else:
                all_departments = self.env['operating.unit'].search([])

            all_so = self.env['field.service'].search([('branch_name', 'in', branch_ids),('departments','in',all_departments.ids),
                                                       ('state', '=', 'confirm'),('order_date','>=',start_date),
                                                       ('order_date','<=',end_date)])
            if self.department_id:
                all_so = all_so.filtered(lambda x:x.departments == self.department_id.ids)

            per_day_received_avg = len(all_so) / days_difference

            total_serial_so = all_so.filtered(lambda x: x.product_id.tracking == 'serial')
            total_serial_so_received = len(total_serial_so) # Total Serial Received 1

            total_non_serial_so = all_so.filtered(lambda x: x.product_id.tracking == 'none')
            total_non_serial_so_received = len(total_non_serial_so) # Total NonSerial received 3
            total = total_serial_so_received + total_non_serial_so_received
            if total > 0:
                total_serial_percentage = (total_serial_so_received/total) * 100
                total__non_serial_percentage = (total_non_serial_so_received/total) * 100
            else:
                total_serial_percentage = 0
                total__non_serial_percentage = 0


            # Serial So delivery Complete And Percentage
            serial_so_delivery = self.env['service.transaction.log'].search([('service_order_id','in',total_serial_so.ids)])
            serial_so_delivery_complete = serial_so_delivery.filtered(lambda x:x.so_delivery_id.state == 'done')
            serial_so_delivery_complete_quantity = len(serial_so_delivery_complete) # Total Delivery complete So Serial 4
            if total_serial_so_received !=0:
                serial_delivery_percentage = (serial_so_delivery_complete_quantity/total_serial_so_received)* 100
            else:
                serial_delivery_percentage = 0

            # NonSerial So delivery Complete And Percentage
            non_serial_so_delivery = self.env['service.transaction.log'].search([('service_order_id','in',total_non_serial_so.ids)])
            non_serial_so_delivery_complete = non_serial_so_delivery.filtered(lambda x:x.so_delivery_id.state == 'done')
            non_serial_so_delivery_complete_quantity = len(non_serial_so_delivery_complete)  # Total Delivery complete So NonSerial 5
            if total_non_serial_so_received !=0:
                non_serial_delivery_percentage = (non_serial_so_delivery_complete_quantity / total_non_serial_so_received) * 100
            else:
                non_serial_delivery_percentage = 0

            repair_status_id = self.env['repair.status'].search([('repair_status','=','Ready For QC')],limit = 1)
            # Repair Quantity Serial
            serial_so_repair_complete = self.env['diagnosis.repair'].search([('order_id','in',total_serial_so.ids),('repair_status_id','=',repair_status_id.id),
                                                                      ('order_id','not in', serial_so_delivery_complete.ids)]) # 6
            if total_serial_so_received!=0:
                serial_so_repair_complete_percentage = (len(serial_so_repair_complete)/total_serial_so_received) * 100 #Serial SO Repair Complete %
            else:
                serial_so_repair_complete_percentage = 0
            if days_difference!= 0:
                per_day_repair_avg = len(serial_so_repair_complete)/ days_difference  # Per day Repair Average 7
            else:
                per_day_repair_avg = 0

            if len(serial_so_repair_complete) == 0:
                per_day_repair_avg_percentage = 0
            else:
                per_day_repair_avg_percentage = (per_day_repair_avg / len(serial_so_repair_complete)) * 100 # Per day Repair Average Percentage




# BackLog Status Table
            service_order = self.env['field.service'].search([('branch_name', 'in', branch_ids),('state','=','confirm'),('is_delivered','=',False),
                                                              ('order_date','>=',start_date),('order_date','<=',end_date),('departments','=',all_departments.ids),])

            total_pending_so = service_order.filtered(lambda x: x.repair_status1.repair_status != 'Closed/Delivered')
            total_pending_so_quantity = len(total_pending_so)

            repair_status_counts = {}
            all_repair_status =  self.env['repair.status'].search([('is_closed','=',False)])
            for repair_status in all_repair_status.mapped('repair_status'):
                # Filter for each repair status and count
                count = len(total_pending_so.filtered(lambda x: x.repair_status1.repair_status == repair_status))
                percentage = (count / total_pending_so_quantity) * 100 if total_pending_so_quantity > 0 else 0

                # Add to the dictionary
                repair_status_counts[repair_status] = {
                    'count': count,
                    'percentage': percentage
                }

            print(repair_status_counts)
            for status, data in repair_status_counts.items():
                print(f"Repair Status: {status}, Count: {data['count']}")

            fifteen_days_nos_serial_pending_so = total_pending_so.filtered(lambda x:x.product_id.tracking == 'none')

            # Ready For Delivery

            repair_status_id = self.env['repair.status'].search([('repair_status','=ilike','Ready To Deliver')],limit=1).id
            ready_to_deliver_so = self.env['field.service'].search([('repair_status','=',repair_status_id),('departments','=',all_departments.ids),
                                                                    ('state','=','confirm'),('order_date','>=',start_date),('order_date','<=',end_date)])
            ready_to_deliver_so = ready_to_deliver_so.filtered(lambda x:x.product_id.tracking =='serial')
            ready_to_deliver_so_count = len(ready_to_deliver_so)

            # Calculate date ranges
            three_days_before = fields.Datetime.now() - timedelta(days=3)
            seven_days_before = fields.Datetime.now() - timedelta(days=7)
            thirty_days_before = fields.Datetime.now() - timedelta(days=30)

            # Fetch logs within the respective date ranges
            so_service_transaction_log = self.env['service.transaction.log'].search([
                ('service_order_id', 'in', ready_to_deliver_so.ids),
                ('delivery_date', '!=', False)  # Exclude null dates
            ])

            # Logs older than three days
            three_days_pending_so_log = so_service_transaction_log.filtered(lambda x: x.so_ready_to_delivery_date_time <= three_days_before)
            three_days_delivery_pending_so = three_days_pending_so_log.mapped('service_order_id')
            if ready_to_deliver_so_count == 0:
                three_days_delivery_pending_so_percentage = 0
            else:
                three_days_delivery_pending_so_percentage = (len(three_days_delivery_pending_so)/ready_to_deliver_so_count) * 100



            # Logs between four and seven days
            four_to_seven_days_pending_so_log = so_service_transaction_log.filtered(lambda x: three_days_before < x.so_ready_to_delivery_date_time <= seven_days_before)
            four_to_seven_days_delivery_pending_so = four_to_seven_days_pending_so_log.mapped('service_order_id')
            four_to_seven_days_delivery_pending_so_count = len(four_to_seven_days_delivery_pending_so)
            if ready_to_deliver_so_count == 0:
                four_to_seven_days_delivery_pending_so_percentage = 0
            else:
                four_to_seven_days_delivery_pending_so_percentage = (four_to_seven_days_delivery_pending_so_count/ready_to_deliver_so_count) * 100

            # Logs between eight and thirty days
            eight_to_thirty_days_pending_so_log = so_service_transaction_log.filtered(lambda x: seven_days_before < x.so_ready_to_delivery_date_time <= thirty_days_before)
            eight_to_thirty_days_delivery_pending_so = eight_to_thirty_days_pending_so_log.mapped('service_order_id')
            eight_to_thirty_days_delivery_pending_so_count = len(eight_to_thirty_days_delivery_pending_so)
            if ready_to_deliver_so_count == 0:
                eight_to_thirty_days_delivery_pending_so_percentage = 0
            else:
                eight_to_thirty_days_delivery_pending_so_percentage = (eight_to_thirty_days_delivery_pending_so_count/ready_to_deliver_so_count) * 100

            # Logs between eight and thirty days
            thirty_plus_days_pending_so_log = so_service_transaction_log.filtered(lambda x: x.so_ready_to_delivery_date_time > thirty_days_before)
            thirty_plus_days_delivery_pending_so = thirty_plus_days_pending_so_log.mapped('service_order_id')
            thirty_plus_days_delivery_pending_so_count = len(thirty_plus_days_delivery_pending_so)
            if ready_to_deliver_so_count == 0:
                thirty_plus_days_days_delivery_pending_so_percentage = 0
            else:
                thirty_plus_days_days_delivery_pending_so_percentage = (thirty_plus_days_delivery_pending_so_count/ready_to_deliver_so_count) * 100




# OW Delivery Pending of Corporate(Non-Warranty) Table
            service_order = self.env['field.service'].search([('state', '=', 'confirm'), ('is_delivered', '=', False),('order_date','>=',start_date),
                                                              ('order_date','<=',end_date),('departments','=',all_departments.ids),])
            non_warranty_so = service_order.filtered(lambda x: x.warranty_status.is_warranty == False)
            transaction_log = self.env['service.transaction.log'].search([('service_order_id','in',non_warranty_so.ids)])

            total_transaction_log_so_pending = len(transaction_log.mapped('service_order_id'))

            seven_days_before = fields.Datetime.now() - timedelta(days=7)
            thirty_days_before = fields.Datetime.now() - timedelta(days=30)

            # 00-07 Days Corporate (OW)
            ow_so_transaction_log = transaction_log.filtered(lambda x: x.so_ready_to_delivery_date_time and x.so_ready_to_delivery_date_time.date() <= seven_days_before.date())
            seven_days_final_ow_so = ow_so_transaction_log.mapped('service_order_id')
            seven_days_final_ow_so_count = len(seven_days_final_ow_so)
            seven_days_final_ow_so_percentage = 0 if total_transaction_log_so_pending == 0 else (seven_days_final_ow_so_count/total_transaction_log_so_pending)*100

            # 08 - 30 Days Corporate(OW)
            ow_so_transaction_log = transaction_log.filtered(lambda x: x.so_ready_to_delivery_date_time and seven_days_before.date() < x.so_ready_to_delivery_date_time.date() <= thirty_days_before.date())
            eight_to_thirty_days_final_ow_so = ow_so_transaction_log.mapped('service_order_id')
            eight_to_thirty_days_final_ow_so_count = len(eight_to_thirty_days_final_ow_so)
            eight_to_thirty_days_final_ow_so_percentage = 0 if total_transaction_log_so_pending == 0 else (eight_to_thirty_days_final_ow_so_count / total_transaction_log_so_pending) * 100

            # 30 + Days Corporate(OW)
            ow_so_transaction_log = transaction_log.filtered(lambda x:x.so_ready_to_delivery_date_time and thirty_days_before.date() < x.so_ready_to_delivery_date_time.date())
            thirty_days_plus_final_ow_so = ow_so_transaction_log.mapped('service_order_id')
            thirty_days_plus_final_ow_so_count = len(thirty_days_plus_final_ow_so)
            thirty_days_plus_final_ow_so_percentage = 0 if total_transaction_log_so_pending == 0 else (thirty_days_plus_final_ow_so_count/total_transaction_log_so_pending)*100

            total_of_all = seven_days_final_ow_so_count+eight_to_thirty_days_final_ow_so_count+thirty_days_plus_final_ow_so_count

# KPI Of The MONTH
            service_order = self.env['field.service'].search([('state', '=', 'confirm'),('order_date','>=',start_date),('order_date','<=',end_date),('departments','=',all_departments.ids),])
            so_transaction_log = self.env['service.transaction.log'].search([('service_order_id','in',service_order.ids)])
            so_transaction_log = so_transaction_log.filtered(lambda x:x.send_to_ready_for_qc_date_time)

            three_days_before = fields.Datetime.now() - timedelta(days=3)
            seven_days_before = fields.Datetime.now() - timedelta(days=7)
            thirty_days_before = fields.Datetime.now() - timedelta(days=30)
            same_day_complete_count_warranty=0
            same_day_complete_count_non_warranty=0
            zero_to_three_days_count_warranty=0
            zero_to_three_days_count_non_warranty=0
            zero_to_seven_days_count_warranty=0
            zero_to_seven_days_count_non_warranty=0
            zero_to_thirty_days_count_warranty=0
            zero_to_thirty_days_count_non_warranty=0
            self_completion_count=0
            seven_days_before_delivery_complete_count=0
            thirty_days_before_delivery_complete_count=0
            if so_transaction_log:
                warranty_id = self.env['warranty.status'].search([('name','=','Warranty')]).id
                non_warranty_id = self.env['warranty.status'].search([('name','=','Non-Warranty')]).id

                # For Warranty Record SameDay
                same_day_complete = so_transaction_log.filtered(lambda x:x.service_order_id.order_date == x.send_to_ready_for_qc_date_time
                                                                         and x.service_order_id.warranty_status == warranty_id)
                same_day_complete_count_warranty = len(same_day_complete)

                # For Non-Warranty Record SameDay
                same_day_complete = so_transaction_log.filtered(lambda x: x.service_order_id.order_date == x.send_to_ready_for_qc_date_time
                                                                          and x.service_order_id.warranty_status == non_warranty_id)
                same_day_complete_count_non_warranty = len(same_day_complete)

                # For Warranty Record 0-3
                zero_to_three_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 3
                                                                           and x.service_order_id.warranty_status == warranty_id)
                zero_to_three_days_count_warranty = len(zero_to_three_days)

                # For Non-Warranty Record 0-3
                zero_to_three_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 3
                                                                            and x.service_order_id.warranty_status == non_warranty_id)
                zero_to_three_days_count_non_warranty = len(zero_to_three_days)

                # For Warranty Record 0-7
                zero_to_seven_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 7
                                                                           and x.service_order_id.warranty_status == warranty_id)
                zero_to_seven_days_count_warranty = len(zero_to_seven_days)
                # For Non-Warranty Record 0-7
                zero_to_seven_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 7
                                                                           and x.service_order_id.warranty_status == non_warranty_id)
                zero_to_seven_days_count_non_warranty = len(zero_to_seven_days)


                # For Warranty Record 0-30
                zero_to_thirty_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 30
                              and x.service_order_id.warranty_status == warranty_id)
                zero_to_thirty_days_count_warranty = len(zero_to_thirty_days)

                # For Non-Warranty Record 0-30
                zero_to_thirty_days = so_transaction_log.filtered(lambda x: (x.send_to_ready_for_qc_date_time - x.service_order_id.order_date).days <= 30
                                                                            and x.service_order_id.warranty_status == non_warranty_id)
                zero_to_thirty_days_count_non_warranty = len(zero_to_thirty_days)

                # diagnosis_same_day = so_transaction_log.filtered(lambda x:x.so_delivery_id)

                so_transaction_log_delivered = so_transaction_log.filtered(lambda x:x.so_delivery_id and x.so_delivery_id.state == 'done')
                picking_record = self.env['stock.picking'].search([('service_order_id','in',so_transaction_log_delivered.service_order_id.ids),('dest_type','!=','branch')])
                self_completion_count = len(picking_record.mapped('service_order_id'))
                # so_transaction_log.filtered(lambda x:x.)

                seven_days_before_delivery_complete = so_transaction_log.filtered(lambda x:x.so_delivery_date and (x.so_delivery_date.date() -  x.service_order_id.order_date.date()).days <=7)
                seven_days_before_delivery_complete_count = len(seven_days_before_delivery_complete)
                thirty_days_before_delivery_complete = so_transaction_log.filtered(lambda x:x.so_delivery_date and (x.so_delivery_date.date() -  x.service_order_id.order_date.date()                                                      ).days <=7)
                thirty_days_before_delivery_complete_count = len(thirty_days_before_delivery_complete)
# Financial Status
            trade_sale = 0
            # sale_rec = self.env['sale.order'].search([('state','=','sale'),('date_order','>=',start_date),('date_order','<=',end_date)])
            # ('invoice_origin', 'in', sale_rec.mapped('name')),
            move_rec = self.env['account.move'].search([('branch_id','in',branch_ids),('so_number', '=', False),('state','=','posted'),('invoice_date','>=',start_date),('invoice_date','<=',end_date)])
            for move in move_rec:
                trade_sale += move.amount_total
            service_sale = 0
            service_move_rec = self.env['account.move'].search([('branch_id','in',branch_ids),('so_number', '!=', False),('invoice_date','>=',start_date),('invoice_date','<=',end_date),('state','=','posted')])
            service_move_rec = service_move_rec.filtered(lambda x:x.so_number.departments in all_departments.ids and x.branch_id in branch_ids)

            for service in service_move_rec:
                service_sale = service.amount_total

# Revenue Vs Collection
            trade_sale_collection = 0
            # all_invoices
            ac_rec = self.env['account.move'].search([('branch_id','in',branch_ids),('so_number', '=', False),('state','=','posted'),('invoice_date','>=',start_date),('invoice_date','<=',end_date)])
            receivable_id = self.env['account.account'].search([('name','=','Account Receivable')]).id
            move_line_rec = self.env['account.move.line'].search([('move_id','in',ac_rec.ids),('account_id','=',receivable_id)])
            all_collection_rec = self.env['account.partial.reconcile'].search([('debit_move_id','in',tuple(move_line_rec.ids))])
            for collection in all_collection_rec:
                trade_sale_collection += collection.amount

            trade_sale_return_amount = 0
            all_return_invoice = self.env['account.move'].search([('branch_id','in',branch_ids),('ref', 'ilike', 'Reversal of:%'),('so_number', '=', False),('state','=','posted'),('date','>=',start_date),('date','<=',end_date)])
            for all_rec in all_return_invoice:
                trade_sale_return_amount+= all_rec.amount_total



            service_sale_collection = 0
            ac_rec = self.env['account.move'].search(
                [('branch_id','in',branch_ids),('so_number', '!=', False), ('state', '=', 'posted'), ('invoice_date', '>=', start_date),('invoice_date', '<=', end_date)])
            receivable_id = self.env['account.account'].search([('name', '=', 'Account Receivable')]).id
            move_line_rec = self.env['account.move.line'].search([('move_id', 'in', ac_rec.ids), ('account_id', '=', receivable_id)])
            all_collection_rec = self.env['account.partial.reconcile'].search([('debit_move_id', 'in', tuple(move_line_rec.ids))])
            for collection in all_collection_rec:
                service_sale_collection += collection.amount

            service_sale_return_amount = 0
            all_return_service_invoice = self.env['account.move'].search([('branch_id','in',branch_ids),('ref', 'ilike', 'Reversal of:'),('so_number', '!=', False),('state','=','posted'),('date','>=',start_date),('date','<=',end_date)])
            for all_rec in all_return_service_invoice:
                service_sale_return_amount+= all_rec.amount_total



# Attendance Status
            user_rec = self.env['res.users'].search([('branch_id','=',self.branch_id.id),('default_operating_unit_id','=',self.department_id.id),('active','=',True)])
            employee_user_rec = self.env['hr.employee'].search([('user_id','in',user_rec.ids)]).ids
            employee_attendance_rec = {}
            for employee_id in employee_user_rec:
                employee_name = self.env['hr.employee'].search([('id','=',employee_id)]).name
                hr_attendance_all_rec = self.env['hr.attendance'].search([('employee_id','=',employee_id),('state','=','approved'),('date','<=',start_date),('date','<=',end_date)])
                hr_attendance_leave = len(hr_attendance_all_rec.filtered(lambda x:x.is_leave == True))
                hr_attendance_absent = len(hr_attendance_all_rec.filtered(lambda x:x.is_absent == True and x.delay_status=='A'))
                hr_attendance_late = len(hr_attendance_all_rec.filtered(lambda x: x.delay_status=='L'))
                hr_attendance_present = len(hr_attendance_all_rec.filtered(lambda x:x.delay_status == 'L' or x.delay_status == 'P' or x.delay_status == 'E' or x.delay_status == 'LE'))
                employee_attendance_rec[employee_id] = {
                    'employee_name': employee_name,
                    'attend': hr_attendance_present,
                    'late': hr_attendance_late,
                    'leave': hr_attendance_leave,
                    'absent': hr_attendance_absent,
                }

# CSE Productivity Report
#             receive_by
#             receive_by_name
#             so_delivery_by
#             so_delivery_by_name
            # Search for service orders and transaction logs
            service_order = self.env['field.service'].search([('branch_name', 'in', branch_ids),('departments','=',all_departments.ids),
                                                              ('state', '=', 'confirm'),('order_date', '>=', start_date),('order_date', '<=', end_date)
            ])
            so_transaction_log = self.env['service.transaction.log'].search([('service_order_id', 'in', service_order.ids)])

            # Prepare received and delivery dictionaries
            received_dict = {
                emp.id: {
                    'emp_name': emp.partner_id.name,
                    'total_received_qty': len(so_transaction_log.filtered(lambda x: x.receive_by == emp.id and x.service_order_id.state == 'confirm')),
                    'total_delivery_pending': len(so_transaction_log.filtered(lambda x: x.receive_by == emp.id and x.service_order_id.state == 'confirm' and x.so_delivery_id == False)),
                } for emp in so_transaction_log.mapped('receive_by')
            }

            delivery_logs = self.env['service.transaction.log'].search([('so_delivery_date', '>=', start_date),('so_delivery_date', '<=', end_date)])
            delivery_logs = delivery_logs.filtered(lambda x:x.departments in all_departments and x.branch_id in branch_ids)
            delivery_dict = {
                emp.id: {
                    'emp_name': emp.partner_id.name,
                    'total_delivery_qty': len(delivery_logs.filtered(lambda x: x.so_delivery_by == emp.id and x.service_order_id.state == 'confirm' )),
                } for emp in delivery_logs.mapped('so_delivery_by')
            }

            delivery_pending = 0

            # Combine received and delivery data
            combined_dict = {}
            for emp_id, received_data in received_dict.items():
                combined_dict[emp_id] = {
                    'emp_name': received_data['emp_name'],
                    'total_received_qty': received_data['total_received_qty'],
                    'total_delivery_qty': delivery_dict.get(emp_id, {}).get('total_delivery_qty', 0),
                    'total_delivery_pending': received_data['total_delivery_pending'],
                }

            for emp_id, delivery_data in delivery_dict.items():
                if emp_id not in combined_dict:
                    combined_dict[emp_id] = {
                        'emp_name': delivery_data['emp_name'],
                        'total_received_qty': 0,
                        'total_delivery_qty': delivery_data['total_delivery_qty'],
                        'total_delivery_pending': 0,
                    }

            # Convert the combined dictionary to a list if required
            combined_list = list(combined_dict.values())
            for record in combined_list:
                print(f"Employee Name: {record['emp_name']}")
                print(f"  Total Received Quantity: {record['total_received_qty']}")
                print(f"  Total Delivery Quantity: {record['total_delivery_qty']}")
                print(f"  Total Delivery Quantity: {record['total_delivery_pending']}")
                print("-" * 40)  # Separator for clarity

            # Technical Productivity Report

            diagnosis_repair_lines = self.env['diagnosis.repair.lines'].search([])
            diagnosis_repair_lines = diagnosis_repair_lines.filtered(lambda x:x.diagnosis_repair.order_id.state == 'confirm' and x.diagnosis_repair and start_date <= x.diagnosis_repair.order_id.order_date.date() <= end_date)
            all_engineer_ids = diagnosis_repair_lines.mapped('engineer')
            technical_productivity = {}
            for engineer_id in all_engineer_ids:
                engineer_name = self.env['res.users'].search([('id','=',engineer_id.id)]).partner_id.name
                eng_diagnosis_lines = self.env['diagnosis.repair.lines'].search([('engineer','=',engineer_id.id),('id','in',diagnosis_repair_lines.ids)])
                complete_rec = eng_diagnosis_lines.filtered(lambda x:x.diagnosis_status == 'complete')
                pending_rec = eng_diagnosis_lines.filtered(lambda x:x.diagnosis_status != 'complete' and x.diagnosis_status != 'cancel' and x.diagnosis_status != 'cancel_completed')
                cancel_rec = eng_diagnosis_lines.filtered(lambda x:x.diagnosis_status == 'cancel')
                # Store the counts in the dictionary
                technical_productivity[engineer_id] = {
                    'engineer_name': engineer_name,
                    'repair_volume':len(eng_diagnosis_lines),
                    'complete_count': len(complete_rec),
                    'pending_count': len(pending_rec),
                    'cancel_count': len(cancel_rec),
                    'ratio': (len(complete_rec)/len(eng_diagnosis_lines))*100,
                }
            # Receivable & Payable Ageing




            report_name = 'CSC Monitoring Summary Report'
            filename = '%s' % (report_name)
            fp = BytesIO()
            workbook = xlsxwriter.Workbook(fp)
            wbf, workbook = self.add_workbook_format(workbook=workbook)
            monitoring_summary = workbook.add_worksheet(report_name)
            monitoring_summary.merge_range('B2:H3', 'The Summary Report of CSC', wbf['header_top'])
            monitoring_summary.merge_range('J2:J3', 'Date:', wbf['header_date'])
            formatted_start_date = start_date.strftime('%Y-%m-%d')  # Format as YYYY-MM-DD
            formatted_end_date = end_date.strftime('%Y-%m-%d')  # Format as YYYY-MM-DD
            monitoring_summary.merge_range('K2:M3', formatted_start_date + " To " + formatted_end_date, wbf['header_green'])
            branch_rec = self.env['res.branch'].search([('id', '=', self.branch_id.id)], limit=1)
            branch_name = branch_rec.name if branch_rec.name else "Unknown"  # Handle False case
            monitoring_summary.merge_range('B4:P4', 'CSC Name: ' + branch_name, wbf['header_csc'])


            # For Received And Delivery Status
            col = 1
            row = 6
            monitoring_summary.merge_range('B6:D6', 'Received & Delivery Status', wbf['header_2'])
            columns_received_delivery = [
                ('Criteria', 20, 1, 0),
                ('QTY', 10, 1, 0),
                ('Ratio (%)', 10, 1, 0),
            ]

            column_map_dict = dict()
            for column in columns_received_delivery:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 1
            row = 7

            monitoring_summary.write(row , col, 'Received (Serial)', wbf['content'])
            monitoring_summary.write(row , col +1, total_serial_so_received, wbf['content'])
            monitoring_summary.write(row , col +2, total_serial_percentage, wbf['content'])
            monitoring_summary.write(row + 1, col, 'Per Day Received (Avg.)', wbf['header_l_green'])
            monitoring_summary.write(row + 1, col+1, per_day_received_avg, wbf['header_l_green'])
            monitoring_summary.write(row + 1, col+2, total__non_serial_percentage, wbf['header_l_green'])
            monitoring_summary.write(row + 2, col, 'Received (Non Serial)', wbf['content'])
            monitoring_summary.write(row + 2, col+1, total_non_serial_so_received, wbf['content'])
            monitoring_summary.write(row + 3, col, 'Delivery (Serial)', wbf['content'])
            monitoring_summary.write(row + 3, col+1, serial_so_delivery_complete_quantity, wbf['content'])
            monitoring_summary.write(row + 3, col+2, serial_delivery_percentage, wbf['content'])
            monitoring_summary.write(row + 4, col, 'Delivery (Non Serial)', wbf['content'])
            monitoring_summary.write(row + 4, col+1, non_serial_so_delivery_complete_quantity, wbf['content'])
            monitoring_summary.write(row + 4, col+2, non_serial_delivery_percentage, wbf['content'])
            monitoring_summary.write(row + 5, col, 'Repair Qty (Serial)', wbf['content'])
            monitoring_summary.write(row + 5, col+1, len(serial_so_repair_complete), wbf['content'])
            monitoring_summary.write(row + 5, col+2, serial_so_repair_complete_percentage, wbf['content'])
            monitoring_summary.write(row + 6, col, 'Per Day Repair (Avg.)', wbf['header_l_green'])
            monitoring_summary.write(row + 6, col+1, per_day_repair_avg, wbf['header_l_green'])
            monitoring_summary.write(row + 6, col+2, per_day_repair_avg_percentage, wbf['header_l_green'])

            # Backlog Status
            monitoring_summary.merge_range('F6:H6', 'Backlog Status', wbf['header_2'])
            columns_backlog_status = [
                ('Criteria', 40, 1, 0),
                ('QTY', 10, 1, 0),
                ('Ratio (%)', 10, 1, 0),
            ]
            col = 5
            row = 6
            column_map_dict = dict()
            for column in columns_backlog_status:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_gray'])
                col += (1 + column_add)
            col += 1

            col = 5
            row = 7
            monitoring_summary.write(row, col, 'Total Pending Qty', wbf['content'])
            monitoring_summary.write(row, col + 1, total_pending_so_quantity, wbf['content'])
            row+=1
            for status, data in repair_status_counts.items():
                monitoring_summary.write(row, col, status, wbf['content'])
                monitoring_summary.write(row, col+1, data['count'], wbf['content'])
                monitoring_summary.write(row, col+2, data['percentage'], wbf['content'])
                row += 1
                # print(f"Repair Status: {status}, Count: {data['count']}")
            # row += 1
            row -= 1
            # monitoring_summary.write(row + 1, col, '15 days+ pending (non serial)', wbf['content'])
            # monitoring_summary.write(row + 2, col, 'Assigned Qty', wbf['content'])
            # monitoring_summary.write(row + 3, col, 'Under Diagnosis Qty', wbf['content'])
            # monitoring_summary.write(row + 4, col, 'Under Repair Qty', wbf['content'])
            # monitoring_summary.write(row + 5, col, 'QA Return Qty', wbf['content'])
            # monitoring_summary.write(row + 6, col, 'Waiting for Customer Consent Qty', wbf['content'])
            # monitoring_summary.write(row + 7, col, 'Part In Transit Qty', wbf['content'])
            # monitoring_summary.write(row + 8, col, 'Ready For Replacement', wbf['content'])
            # monitoring_summary.write(row + 9, col, 'Ready For QC Qty', wbf['content'])
            monitoring_summary.write(row + 1, col, '15 days+ pending (non serial)', wbf['content'])
            monitoring_summary.write(row + 1, col+1, len(fifteen_days_nos_serial_pending_so), wbf['content'])
            monitoring_summary.write(row + 2, col, 'Ready for delivery (serial)', wbf['content'])
            monitoring_summary.write(row + 2, col+1, ready_to_deliver_so_count, wbf['content'])
            monitoring_summary.write(row + 3, col, '00-03 Days Delivery Pending (serial)', wbf['content'])
            monitoring_summary.write(row + 3, col+1, len(three_days_delivery_pending_so), wbf['content'])
            monitoring_summary.write(row + 3, col+2, three_days_delivery_pending_so_percentage, wbf['content'])
            monitoring_summary.write(row + 4, col, '04-07 Days Delivery Pending (serial)', wbf['content'])
            monitoring_summary.write(row + 4, col+1, four_to_seven_days_delivery_pending_so_count, wbf['content'])
            monitoring_summary.write(row + 4, col+2, four_to_seven_days_delivery_pending_so_percentage, wbf['content'])
            monitoring_summary.write(row + 5, col, '08-30 Days Delivery Pending (serial)', wbf['content'])
            monitoring_summary.write(row + 5, col+1, eight_to_thirty_days_delivery_pending_so_count, wbf['content'])
            monitoring_summary.write(row + 5, col+2, eight_to_thirty_days_delivery_pending_so_percentage, wbf['content'])
            monitoring_summary.write(row + 6, col, '30+ Days Delivery Pending (serial)', wbf['content'])
            monitoring_summary.write(row + 6, col+1, thirty_plus_days_delivery_pending_so_count, wbf['content'])
            monitoring_summary.write(row + 6, col+2, thirty_plus_days_days_delivery_pending_so_percentage, wbf['content'])
            # Backlog Status Finish

            # Down of Backlog
            row = row + 8
            # monitoring_summary.merge_range('F25:H25', 'OW Delivery Pending of Corporate', wbf['header_2'])
            monitoring_summary.merge_range(row, col, row, col+2, 'OW Delivery Pending of Corporate', wbf['header_2'])

            columns_ow_delivery_pending = [
                ('Criteria', 40, 1, 0),
                ('Qty', 15, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 5
            row += 1
            column_map_dict = dict()
            for column in columns_ow_delivery_pending:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_gray'])
                col += (1 + column_add)
            col += 1

            col = 5
            row += 1

            monitoring_summary.write(row, col, '00-07 Days Corporate (OW)', wbf['content'])
            monitoring_summary.write(row, col+1, seven_days_final_ow_so_count, wbf['content'])
            monitoring_summary.write(row, col+2, seven_days_final_ow_so_percentage, wbf['content'])
            monitoring_summary.write(row + 1, col, '08-30 Days Corporate (OW)', wbf['content'])
            monitoring_summary.write(row + 1, col+1, eight_to_thirty_days_final_ow_so_count, wbf['content'])
            monitoring_summary.write(row + 1, col+2, eight_to_thirty_days_final_ow_so_percentage, wbf['content'])
            monitoring_summary.write(row + 2, col, '30+ Days Corporate (OW)', wbf['content'])
            monitoring_summary.write(row + 2, col+1, thirty_days_plus_final_ow_so_count, wbf['content'])
            monitoring_summary.write(row + 2, col+2, thirty_days_plus_final_ow_so_percentage, wbf['content'])
            monitoring_summary.write(row + 3, col, 'Total', wbf['content'])
            monitoring_summary.write(row + 3, col+1, total_of_all, wbf['content'])

            # KPI OF THE MONTH
            monitoring_summary.merge_range('J6:P6', 'KPI of  ' + formatted_start_date + " To " + formatted_end_date, wbf['header_3'])
            columns_kpi = [
                ('Criteria', 25, 1, 0),
                ('IW Qty', 15, 1, 0),
                ('Target', 10, 1, 0),
                ('Ratio', 10, 1, 0),
                ('OW', 10, 1, 0),
                ('Target', 10, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 9
            row = 6
            column_map_dict = dict()
            for column in columns_kpi:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_blue'])
                col += (1 + column_add)
            col += 1

            col = 9
            row = 7

            monitoring_summary.write(row, col, 'Same day ', wbf['content'])
            monitoring_summary.write(row, col+1, same_day_complete_count_warranty, wbf['content'])
            monitoring_summary.write(row, col+4, same_day_complete_count_non_warranty, wbf['content'])
            monitoring_summary.write(row + 1, col, '0-3 days', wbf['content'])
            monitoring_summary.write(row + 1, col+1, zero_to_three_days_count_warranty, wbf['content'])
            monitoring_summary.write(row + 1, col+4, zero_to_three_days_count_non_warranty, wbf['content'])
            monitoring_summary.write(row + 2, col, '0-7 days', wbf['content'])
            monitoring_summary.write(row + 2, col+1, zero_to_seven_days_count_warranty, wbf['content'])
            monitoring_summary.write(row + 2, col+4, zero_to_seven_days_count_non_warranty, wbf['content'])
            monitoring_summary.write(row + 3, col, '0-30 days', wbf['content'])
            monitoring_summary.write(row + 3, col+1, zero_to_thirty_days_count_warranty, wbf['content'])
            monitoring_summary.write(row + 3, col+4, zero_to_thirty_days_count_non_warranty, wbf['content'])
            monitoring_summary.write(row + 4, col, 'Self-Completion', wbf['content'])
            monitoring_summary.write(row + 4, col+1, self_completion_count, wbf['content'])
            monitoring_summary.write(row + 5, col, 'Diagnosis (Same Day)', wbf['content'])
            monitoring_summary.write(row + 6, col, 'Delivered (07 Days)', wbf['content'])
            monitoring_summary.write(row + 6, col+1, seven_days_before_delivery_complete_count, wbf['content'])
            monitoring_summary.write(row + 7, col, 'Delivered (30 Days)', wbf['content'])
            monitoring_summary.write(row + 7, col+1, thirty_days_before_delivery_complete_count, wbf['content'])
            # KIP Closed

            # Financial Status
            monitoring_summary.merge_range('J17:L17', 'Financial Status' , wbf['header'])
            columns_financial_status = [
                ('Criteria', 25, 1, 0),
                ('Value', 15, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 9
            row = 17
            column_map_dict = dict()
            for column in columns_financial_status:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 9
            row = 18
            monitoring_summary.write(row, col, 'Trade Sales', wbf['content'])
            monitoring_summary.write(row, col+1, trade_sale, wbf['content'])
            monitoring_summary.write(row + 1, col, 'Service sales', wbf['content'])
            monitoring_summary.write(row + 1, col+1, service_sale, wbf['content'])
            monitoring_summary.write(row + 2, col, 'Financial Target', wbf['content'])
            monitoring_summary.write(row + 3, col, 'Achievement', wbf['content'])
            monitoring_summary.write(row + 3, col+1, trade_sale + service_sale, wbf['content'])
            # Financial Status END

            # Revenue Vs Collection
            monitoring_summary.merge_range('J25:N25', 'Revenue Vs Collection', wbf['header'])
            columns_rev_collection = [
                ('Criteria', 25, 1, 0),
                ('Revenue', 15, 1, 0),
                ('Return', 12, 1, 0),
                ('Collection', 12, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 9
            row = 25
            column_map_dict = dict()
            for column in columns_rev_collection:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 9
            row = 26
            monitoring_summary.write(row, col, 'Trade Sales', wbf['content'])
            monitoring_summary.write(row, col+1, trade_sale, wbf['content'])
            monitoring_summary.write(row, col+2, trade_sale_return_amount, wbf['content'])
            monitoring_summary.write(row, col+3, trade_sale_collection, wbf['content'])
            monitoring_summary.write(row, col+4, 'ratio', wbf['content'])
            monitoring_summary.write(row + 1, col, 'Service sales', wbf['content'])
            monitoring_summary.write(row + 1, col+1, service_sale, wbf['content'])
            monitoring_summary.write(row + 1, col+2, service_sale_return_amount, wbf['content'])
            monitoring_summary.write(row + 1, col+3, service_sale_collection, wbf['content'])
            monitoring_summary.write(row + 1, col+4, 'Ratio', wbf['content'])
            monitoring_summary.write(row + 2, col, 'Collection Target', wbf['content'])
            monitoring_summary.write(row + 3, col, 'Achievement', wbf['content'])
            monitoring_summary.write(row + 3, col+1, trade_sale+service_sale, wbf['content'])
            # Revenue Vs Collection END

            # CSC Productivity Report
            monitoring_summary.merge_range('R6:V6', 'CSC Productivity Report' + '', wbf['header'])
            columns_csc_productivity = [
                ('Name', 25, 1, 0),
                ('Received Volume', 20, 1, 0),
                ('Delivery Volume', 20, 1, 0),
                ('Delivery Pending', 20, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 17
            row = 6
            column_map_dict = dict()
            for column in columns_csc_productivity:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_4'])
                col += (1 + column_add)
            col += 1

            col = 17
            row = 7

            for record in combined_list:
                monitoring_summary.write(row, col, record['emp_name'], wbf['content'])
                monitoring_summary.write(row, col+1, record['total_received_qty'], wbf['content'])
                monitoring_summary.write(row, col+2, record['total_delivery_qty'], wbf['content'])
                monitoring_summary.write(row, col+3, record['total_delivery_pending'], wbf['content'])
                row += 1
                # print(f"Employee Name: {record['emp_name']}")

            # CSC Productivity Report END

            # CSC Technical Productivity Report
            col = 17
            row += 2
            monitoring_summary.merge_range(row, col, row, col+5, 'Technical Productivity Report',wbf['header'])

            # monitoring_summary.merge_range('R13:V13', 'Technical Productivity Report' + '', wbf['header'])
            columns_csc_productivity = [
                ('Name', 25, 1, 0),
                ('Repair Volume', 20, 1, 0),
                ('Success Volume', 20, 1, 0),
                ('Pending', 20, 1, 0),
                ('Cancel', 15, 1, 0),
                ('Ratio', 10, 1, 0),
            ]
            col = 17
            row += 1
            column_map_dict = dict()
            for column in columns_csc_productivity:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_4'])
                col += (1 + column_add)
            col += 1

            col = 17
            row += 1
            for engineer, data in technical_productivity.items():
                monitoring_summary.write(row, col, data['engineer_name'], wbf['content'])
                monitoring_summary.write(row, col+1, data['repair_volume'], wbf['content'])
                monitoring_summary.write(row, col+2, data['complete_count'], wbf['content'])
                monitoring_summary.write(row, col+3, data['pending_count'], wbf['content'])
                monitoring_summary.write(row, col+4, data['cancel_count'], wbf['content'])
                monitoring_summary.write(row, col+5, data['ratio'], wbf['content'])
                row += 1
            # CSC Technical Productivity Report END

            row += 2
            # Receivable & Payable Ageing
            columns_csc_productivity = [
                ('Name', 25, 1, 0),
                ('0-30', 20, 1, 0),
                ('31-60', 20, 1, 0),
                ('61-90', 15, 1, 0),
                ('90+', 10, 1, 0),
            ]
            dem = col
            column_map_dict = dict()
            for column in columns_csc_productivity:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_4'])
                col += (1 + column_add)
            col += 1

            col = dem
            row += 1
            monitoring_summary.write(row, col, 'Receivable', wbf['content'])
            monitoring_summary.write(row+1, col, 'Payable', wbf['content'])

            row += 2

            # Attendance Status
            col = dem
            row += 1
            monitoring_summary.merge_range(row, col, row, col+4, 'Attendance Status',wbf['header'])
            # monitoring_summary.merge_range('J25:N25', 'Attendance Status', wbf['header'])
            columns_attendance_status = [
                ('Name', 25, 1, 0),
                ('Attend', 15, 1, 0),
                ('Late', 10, 1, 0),
                ('Leave', 10, 1, 0),
                ('Absent', 10, 1, 0),
            ]
            col = 17
            # row = 25
            row += 1
            column_map_dict = dict()
            for column in columns_attendance_status:
                column_name = column[0]
                column_width = column[1]
                row_add = column[2]
                column_add = column[3]
                monitoring_summary.set_column(col, col + column_add, column_width)
                column_map_dict[column_name] = col
                monitoring_summary.write(row, col, column_name, wbf['header_orange'])
                col += (1 + column_add)
            col += 1

            col = 17
            row += 1
            for engineer, data in employee_attendance_rec.items():
                monitoring_summary.write(row, col, data['employee_name'], wbf['content'])
                monitoring_summary.write(row, col + 1, data['attend'], wbf['content'])
                monitoring_summary.write(row, col + 2, data['late'], wbf['content'])
                monitoring_summary.write(row, col + 3, data['leave'], wbf['content'])
                monitoring_summary.write(row, col + 4, data['absent'], wbf['content'])
                row += 1
            # Attendance Status END

            workbook.close()
            out = base64.encodebytes(fp.getvalue())
            self.write({'datas': out, 'datas_fname': filename})
            fp.close()
            filename += '%2Exlsx'

            return {
                'type': 'ir.actions.act_url',
                'target': 'new',
                'url': 'web/content/?model=' + self._name + '&id=' + str(
                    self.id) + '&field=datas&download=true&filename=' + filename,
            }

    def add_workbook_format(self, workbook):
        colors = {
            'white_orange': '#FFFFDB',
            'orange': '#FFC300',
            'red': '#FF0000',
            'yellow': '#F6FA03',
            'green': '#00FF00',
            'light_green': '#97DA2F',
            'yellow_or':'#FCDB08',

        }



        wbf = {}

        wbf['bold_side_border'] = workbook.add_format(
            {
                'border': 1,  # Thin border for all sides
                'left': 2,  # Bold left border
                'right': 2,  # Bold right border
                'align': 'center',  # Center alignment
                'valign': 'vcenter',  # Middle alignment
                'font_name': 'Georgia',
                'bg_color': '#cfceca',  # Background color (optional)

            }
        )

        wbf['header_top'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': '#cfceca', 'valign': 'vcenter', 'border': 2, 'font_size': 20,
             'font_color': '#000000', 'font_name': 'Cambria'})

        wbf['header_date'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': colors['orange'], 'valign': 'vcenter', 'border': 2, 'font_size': 18,
             'font_color': '#000000', 'font_name': 'Cambria'})
        wbf['header_csc'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': '#0BB079', 'valign': 'vcenter', 'border': 2, 'font_size': 16,
             'font_color': '#000000', 'font_name': 'Cambria'})

        wbf['header'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': '#cfceca','valign': 'vcenter', 'border':2,'font_color': '#000000', 'font_name': 'Cambria'})
        # wbf['header'].set_border()

        wbf['header_2'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': '#97DA2F','valign': 'vcenter','border':2, 'font_color': '#000000', 'font_name': 'Cambria'})

        wbf['header_3'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': '#FCDB08','valign': 'vcenter','border':2, 'font_color': '#000000', 'font_name': 'Cambria'})

        wbf['header_4'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FCDB08','valign': 'vcenter','border':1, 'font_color': '#000000', 'font_name': 'Cambria'})

        wbf['merge_content'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': '#FFFFFF', 'font_color': '#000000', 'font_name': 'Cambria'})
        wbf['merge_content'].set_border()

        wbf['header_orange'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': colors['orange'], 'font_color': '#000000','border':1,
                'left': 2,  # Bold left border
                'right': 2, 'valign': 'vcenter',
             'font_name': 'Georgia'})
        wbf['header_orange'].set_border()

        wbf['header_gray'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#cfceca', 'font_color': '#000000', 'border': 0,
             'font_name': 'Georgia'})
        wbf['header_gray'].set_border()

        wbf['header_blue'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#08C8FC', 'font_color': '#000000','border':1,
                'left': 2,  # Bold left border
                'right': 2, 'valign': 'vcenter',
             'font_name': 'Georgia'})
        wbf['header_blue'].set_border()


        wbf['header_l_green'] = workbook.add_format(
            {'bold': 0, 'align': 'center', 'bg_color': colors['light_green'], 'font_color': '#000000','num_format': '0.00',
             'font_name': 'Georgia'})
        wbf['header_l_green'].set_border()

        wbf['header_green'] = workbook.add_format(
            {'bold': 2, 'align': 'center', 'bg_color': colors['light_green'], 'font_color': '#000000','valign': 'vcenter',
             'font_name': 'Georgia'})
        wbf['header_green'].set_border()
        wbf['header_green'].set_align('vcenter')

        wbf['header_no'] = workbook.add_format(
            {'bold': 1, 'align': 'center', 'bg_color': '#FFFFDB', 'font_color': '#000000', 'font_name': 'Georgia'})
        wbf['header_no'].set_border()
        wbf['header_no'].set_align('vcenter')

        wbf['footer'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})

        wbf['content_datetime'] = workbook.add_format({'num_format': 'yyyy-mm-dd hh:mm:ss', 'font_name': 'Georgia'})
        wbf['content_datetime'].set_left()
        wbf['content_datetime'].set_right()

        wbf['content_date'] = workbook.add_format({'num_format': 'yyyy-mm-dd', 'font_name': 'Georgia'})
        wbf['content_date'].set_left()
        wbf['content_date'].set_right()

        wbf['title_doc'] = workbook.add_format({
            'bold': True,
            'align': 'center',
            # 'valign': 'vcenter',
            'font_size': 11,
            'font_name': 'Georgia',
        })

        wbf['company'] = workbook.add_format({'align': 'left', 'font_name': 'Georgia'})
        wbf['company'].set_font_size(11)

        wbf['content'] = workbook.add_format({'align': 'center', 'font_name': 'Cambria', 'border': 1, 'left': 2,'num_format': '0.00', })
        # wbf['content'].set_left()
        # wbf['content'].set_right()

        wbf['content_float'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0.00', 'font_name': 'Cambria'})
        wbf['content_float'].set_right()
        wbf['content_float'].set_left()

        wbf['content_number'] = workbook.add_format(
            {'align': 'right', 'num_format': '#,##0', 'font_name': 'Cambria'})
        wbf['content_number'].set_right()
        wbf['content_number'].set_left()

        wbf['content_percent'] = workbook.add_format(
            {'align': 'right', 'num_format': '0.00%', 'font_name': 'Cambria'})
        wbf['content_percent'].set_right()
        wbf['content_percent'].set_left()

        wbf['total_float'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float'].set_top()
        wbf['total_float'].set_bottom()
        wbf['total_float'].set_left()
        wbf['total_float'].set_right()

        wbf['total_number'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['white_orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number'].set_top()
        wbf['total_number'].set_bottom()
        wbf['total_number'].set_left()
        wbf['total_number'].set_right()

        wbf['total'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['white_orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total'].set_left()
        wbf['total'].set_right()
        wbf['total'].set_top()
        wbf['total'].set_bottom()

        wbf['total_float_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_yellow'].set_top()
        wbf['total_float_yellow'].set_bottom()
        wbf['total_float_yellow'].set_left()
        wbf['total_float_yellow'].set_right()

        wbf['total_number_yellow'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['yellow'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_yellow'].set_top()
        wbf['total_number_yellow'].set_bottom()
        wbf['total_number_yellow'].set_left()
        wbf['total_number_yellow'].set_right()

        wbf['total_yellow'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['yellow'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_yellow'].set_left()
        wbf['total_yellow'].set_right()
        wbf['total_yellow'].set_top()
        wbf['total_yellow'].set_bottom()

        wbf['total_float_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'right', 'num_format': '#,##0.00',
             'font_name': 'Georgia'})
        wbf['total_float_orange'].set_top()
        wbf['total_float_orange'].set_bottom()
        wbf['total_float_orange'].set_left()
        wbf['total_float_orange'].set_right()

        wbf['total_number_orange'] = workbook.add_format(
            {'align': 'right', 'bg_color': colors['orange'], 'bold': 1, 'num_format': '#,##0',
             'font_name': 'Georgia'})
        wbf['total_number_orange'].set_top()
        wbf['total_number_orange'].set_bottom()
        wbf['total_number_orange'].set_left()
        wbf['total_number_orange'].set_right()

        wbf['total_orange'] = workbook.add_format(
            {'bold': 1, 'bg_color': colors['orange'], 'align': 'center', 'font_name': 'Georgia'})
        wbf['total_orange'].set_left()
        wbf['total_orange'].set_right()
        wbf['total_orange'].set_top()
        wbf['total_orange'].set_bottom()

        wbf['header_detail_space'] = workbook.add_format({'font_name': 'Georgia'})
        wbf['header_detail_space'].set_left()
        wbf['header_detail_space'].set_right()
        wbf['header_detail_space'].set_top()
        wbf['header_detail_space'].set_bottom()

        wbf['header_detail'] = workbook.add_format({'bg_color': '#E0FFC2', 'font_name': 'Georgia'})
        wbf['header_detail'].set_left()
        wbf['header_detail'].set_right()
        wbf['header_detail'].set_top()
        wbf['header_detail'].set_bottom()

        return wbf, workbook
