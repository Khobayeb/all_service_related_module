from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError
from bs4 import BeautifulSoup


class FieldService(models.TransientModel):
    _name = "so.pending.report.wizard"
    _description = "Service Order Pending Report"

    branch = fields.Many2one('res.branch', string='Branch')
    so_pending_duration = fields.Integer(string='SO Pending Duration')
    department = fields.Many2one('field.service.department', string='Department')
    warranty_status = fields.Many2one('warranty.status', string=' Warranty Status', tracking=True)
    repair_status = fields.Many2one('repair.status', string='Repair Status')
    item = fields.Many2one('product.product', string="Product")
    customer = fields.Many2one('res.partner')

    def action_so_pending_report(self):
        print('Success')
        domain = []
        branch = self.branch
        so_pending_duration = self.so_pending_duration
        department = self.department
        warranty_status = self.warranty_status
        repair_status = self.repair_status
        item = self.item
        customer = self.customer
        if branch:
            domain += [('so_created_branch', '=', self.branch.id)]
        if so_pending_duration:
            domain += [('tat1', '>=', so_pending_duration)]
        if repair_status:
            domain += [('repair_status1', '=', self.repair_status.id)]
        if department:
            domain += [('departments', '=', self.department.id)]
        if warranty_status:
            domain += [('warranty_status', '=', self.warranty_status.id)]
        if item:
            domain += [('product_id', '=', self.item.id)]
        get_wanted_repair_status = self.env['repair.status'].sudo().search(
            [('repair_status', '=', 'Closed/Delivered')], limit=1)
        domain += [('repair_status1', '!=', get_wanted_repair_status.id)]

        service_order = self.env['field.service'].search(domain)
        so_list = []
        for so in service_order:
            vals = {
                'order_no': so.order_no,
                'product_id': so.product_id.name,
                'warranty_status': so.warranty_status.name,
                'repair_status1': so.repair_status1.repair_status,
                'product_receive_date': so.order_date,
                'customer_id': so.customer_id.name,
                'phone': so.phone,
                'customer_email': so.customer_id.email,
                # 'tat' :fields.Date.today().day() - so.product_receive_date.days ,
                'tat': (date.today() - so.order_date.date()).days,
                'imei_no': so.imei_no,
                'branch_name': so.branch_name.name,
                'remark': BeautifulSoup(so.remark).get_text(),
                'so_created_branch': so.so_created_branch.name,
                'departments': so.departments.name,
            }
            so_list.append(vals)

        data = {
            'form': self.read()[0],
            'service_order1': so_list
        }
        return self.env.ref('usl_service_erp.action_so_pending_report').report_action(self, data=data)
