from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime


class ServiceOrderInvoiceMonitoring(models.Model):
    _name = "service.order.invoice.monitoring"
    _description = "Service Order Invoice Monitoring"

    from_date = fields.Date(string="From Date", required=True, default=fields.Date.today)
    to_date = fields.Date(string="To Date", required=True, default=fields.Date.today)
    so_number = fields.Many2one("field.service")
    branch_id = fields.Many2one("res.branch", string="Branch")
    service_department_id = fields.Many2one("field.service.department", string="Department")
    item_id = fields.Many2one("product.product", string="Item")
    customer_id = fields.Many2one("res.partner", string="Customer")
    service_invoice_monitor_ids = fields.One2many("service.order.invoice.monitoring.lines",
                                                  'service_invoice_monitor_id',
                                                  string="Service Invoice Monitoring")

    @api.onchange('from_date', 'to_date', 'branch_id', 'service_department_id', 'customer_id', 'item_id')
    def _onchange_invoice_monitor(self):
        if not self.from_date and not self.to_date and not self.branch_id and not self.service_department_id and not self.item_id and not self.customer_id:
            self.service_invoice_monitor_ids = [(5, 0, 0)]
        else:
            data = {
                'model': self._name,
                'ids': self.ids,
                'form': {
                    'from_date': self.from_date,
                    'to_date': self.to_date,
                    'branch_id': self.branch_id,
                    'service_department_id': self.service_department_id,
                    'customer_id': self.customer_id,
                    'item_id': self.item_id,
                },
            }
            from_date = data['form']['from_date']
            to_date = data['form']['to_date']
            branch_id = data['form']['branch_id']
            service_department_id = data['form']['service_department_id']
            customer_id = data['form']['customer_id']
            item_id = data['form']['item_id']

            where_branch_id = "1=1"
            where_service_department_id = "1=1"
            where_customer_id = "1=1"
            where_item_id = "1=1"

            if not from_date:
                from_date = '2023-01-25'
            if not to_date:
                to_date = datetime.now()

            if branch_id:
                where_branch_id = " am.branch_id = %s" % branch_id.id
            if service_department_id:
                where_service_department_id = " am.department = %s" % service_department_id.id
            if customer_id:
                where_customer_id = " am.partner_id = %s" % customer_id.id
            if item_id:
                where_item_id = " am.service_item = %s" % item_id.id

            query = """select rb.id,aml.move_name,fs.create_date,am.create_uid,aml.product_id, aml.quantity, 
            aml.price_unit, aml.price_subtotal,aml.price_total,iac.create_uid, iac.create_date from field_service fs 
            left join res_branch rb on( rb.id = fs.branch_name) left join res_users ru on ru.id = fs.user_id left 
            join res_partner rp on rp.id = ru.partner_id LEFT JOIN product_product pp ON ( pp.id =fs.product_id ) 
            LEFT JOIN product_template pt ON ( pt.id = pp.product_tmpl_id) left join iv1_approval_config iac on 
            iac.create_uid  = ru.id left join res_users iru on iru.id = iac.create_uid left join res_partner irp on 
            irp.id = iru.partner_id left join account_move am on  am.so_number = fs.id left join account_move_line 
            aml on (aml.move_id = am.id) where aml.product_id is not null and  not am.name = '/' and  
            am.move_type='out_invoice' and am.invoice_date between '{}' and '{}' and {} and {} and {} and {} """.format(
                from_date.strftime(DATETIME_FORMAT),
                to_date.strftime(DATETIME_FORMAT),
                where_branch_id,
                where_service_department_id,
                where_customer_id,
                where_item_id)
            self._cr.execute(query=query)
            result = self._cr.fetchall()
            invoice_list = [(5, 0, 0)]
            self.service_invoice_monitor_ids = [(5, 0, 0)]
            for aml in result:
                invoice_list.append((0, 0, {
                    'branch': aml[0],
                    'service_inv_number': aml[1],
                    'so_create_date': aml[2],
                    'created_by': aml[3],
                    'item_name': aml[4],
                    'qty': aml[5],
                    'unit_price': aml[6],
                    'sub_total': aml[7],
                    'total_bil_amount': aml[8],
                    'approved_by': aml[9],
                    'approved_date': aml[10],
                }))
            self.service_invoice_monitor_ids = invoice_list


class ServiceOrderInvoiceMonitoringLines(models.Model):
    _name = "service.order.invoice.monitoring.lines"
    _description = "Service Order Invoice Monitoring Lines"

    branch = fields.Many2one("res.branch", string="Branch")
    service_inv_number = fields.Char(string="Service Invoice Number")
    so_create_date = fields.Datetime(string="So Create Date")
    created_by = fields.Many2one('res.users', string="Created By")
    item_name = fields.Many2one("product.product", string="Item Name")
    qty = fields.Integer(string="Qty")
    unit_price = fields.Float(string="Unit Price")
    sub_total = fields.Float(string="Sub Total")
    total_bil_amount = fields.Float(string="Total Bill Amount")
    approved_date = fields.Datetime(string="Approved Date")
    approved_by = fields.Many2one("res.users", string="Approved By")
    service_invoice_monitor_id = fields.Many2one("service.order.invoice.monitoring",
                                                 string="Service Order Invoice Monitoring")
