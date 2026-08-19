from odoo import api, fields, models, _
from odoo.exceptions import UserError
import requests, re
import secrets
import uuid
import hmac
import hashlib



class ServiceTransactionLog(models.Model):
    _name = "so.sms.log"
    _description = 'Service Order SMS Log'

    service_order_id = fields.Many2one('field.service')
    source = fields.Selection([
        ('receive', 'Item Receive'),
        ('ready_for_delivery', 'Ready for Delivery'),
        ('service_invoice', 'Service Invoice'),
        ('sales_invoice', 'Sales Invoice'),
        ('collection', 'Collection'),
        ('delivery', 'Item Delivery'),
        ('item_pickup', 'Pickup (Logistic)'),
        ('pickup_delivery', 'Delivery (Logistic)'),
        ('onsite', 'Onsite (Logistic)'),
        ('price_query', 'Price Query Quotation'),
    ])
    transaction = fields.Char()
    customer_id = fields.Many2one('res.partner')
    mobile = fields.Char()
    message_body = fields.Text()
    erp_sent_status = fields.Char()
    response_api = fields.Char()
    error_log = fields.Text()
    sms_sent_datetime = fields.Datetime()
    created_by = fields.Many2one('res.users')


class AccountMove(models.Model):
    _inherit = "account.move"


    def generate_token(self, invoice_id):
        SECRET_KEY = secrets.token_hex(32)

        full_token = hmac.new(
            SECRET_KEY.encode(),
            str(invoice_id).encode(),
            hashlib.sha256
        ).hexdigest()

        short_code = uuid.uuid4().hex[:10]

        return full_token, short_code

    def send_token_to_django(self, token, short_code):
        try:
            django_base_url = self.env['ir.config_parameter'].sudo().get_param('django.base.url')
            response = requests.post(
                f"{django_base_url}/api/token/store/",
                json={
                    "token": token,
                    "short_code": short_code,
                    "invoice_id": self.id
                },
                timeout=10
            )
            response.raise_for_status()
        except requests.RequestException as e:
            print(e)


    def action_post(self):
        res = super(AccountMove, self).action_post()
        if self.move_type == 'out_invoice' and self.service_invoice_flag:
            self._send_sms('service_invoice')
        if self.move_type == 'out_invoice' and self.service_invoice_flag == False:
            self._send_sms('sales_invoice')
        return res

    def _send_sms(self, source):
        sms_config = self.env['sms.conf'].search(
                [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
                 ('company_id', '=', self.env.company.id)])
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = self.partner_id.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "

            django_base_url = self.env['ir.config_parameter'].sudo().get_param('django.base.url')

            if django_base_url:
                token, short_code = self.generate_token(self.id)
                self.send_token_to_django(token, short_code)  # Django handles storage
                invoice_link = f"{django_base_url}/DI/{short_code}/"
            else:
                invoice_link = "Link unavailable"


            message = sms_config.message_box_sms.format(
                amount = "{:,.2f}".format(self.amount_total),
                invoice = self.name,
                so_number = self.so_number.order_no if self.so_number else False,
                inv_link = invoice_link if invoice_link else '',
            )
            formatted_url = api_url.format(mobile_number, message)
            try:
                response = requests.get(formatted_url)
                erp_send_status = 'ok'
                response_data = response.json()
                api_response = ''
                if response.status_code == 200:
                    api_response = response_data.get('success_message')
                elif response.status_code != 200:
                    api_response = response_data.get('error_message')
            except requests.RequestException as e:
                error_log = e

            self.env['so.sms.log'].create({
                'service_order_id': self.so_number.id if self.service_invoice_flag else False,
                'source': source,
                'transaction': self.name,
                'customer_id': self.partner_id.id,
                'mobile': self.partner_id.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

        else:
            return

class BatchPaymentInherit(models.Model):
    _inherit = "batch.payment"

    def btn_approve(self):
        res = super(BatchPaymentInherit, self).btn_approve()
        if self.payment_type == 'inbound':
            for line in self.batch_payment_line:
                self._send_sms(line, 'collection')
        return res

    def _send_sms(self, payment_line, source):
        sms_config = self.env['sms.conf'].search(
                [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
                 ('company_id', '=', self.env.company.id)])
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = payment_line.partner_id.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "
            message = sms_config.message_box_sms.format(
                amount = "{:,.2f}".format(payment_line.amount),
                invoice = self.name,
            )
            formatted_url = api_url.format(mobile_number, message)
            try:
                response = requests.get(formatted_url)
                erp_send_status = 'ok'
                response_data = response.json()
                api_response = ''
                if response.status_code == 200:
                    api_response = response_data.get('success_message')
                elif response.status_code != 200:
                    api_response = response_data.get('error_message')
            except requests.RequestException as e:
                error_log = e

            self.env['so.sms.log'].create({
                'source': source,
                'transaction': self.name,
                'customer_id': payment_line.partner_id.id,
                'mobile': payment_line.partner_id.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

class StockPickingInherit(models.Model):
    _inherit = "stock.picking"

    def button_validate(self):
        res = super(StockPickingInherit, self).button_validate()
        if self.picking_delivery:
            self._send_sms('delivery')
        return res

    def _send_sms(self, source):
        sms_config = self.env['sms.conf'].search(
            [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
             ('company_id', '=', self.env.company.id)])
        if sms_config:
            api_url = sms_config.sms_api_url
            mobile_number = self.partner_id.mobile
            pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
            error_log = ''
            if not mobile_number:
                error_log += "The Customer does not have a valid mobile number saved in the ERP "
            if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                error_log += "The Customer number is invalid "
            so = self.env['field.service'].sudo().search([('order_no', '=', self.barcode)])
            message = sms_config.message_box_sms.format(
                so_number = so.order_no if so else False
            )
            formatted_url = api_url.format(mobile_number, message)
            try:
                response = requests.get(formatted_url)
                erp_send_status = 'ok'
                response_data = response.json()
                api_response = ''
                if response.status_code == 200:
                    api_response = response_data.get('success_message')
                elif response.status_code != 200:
                    api_response = response_data.get('error_message')
            except requests.RequestException as e:
                error_log = e

            self.env['so.sms.log'].create({
                'service_order_id': so.id if so else False,
                'source': source,
                'transaction': self.name,
                'customer_id': self.partner_id.id,
                'mobile': self.partner_id.mobile,
                'message_body': message,
                'erp_sent_status': erp_send_status,
                'response_api': api_response,
                'error_log': error_log,
                'sms_sent_datetime': fields.Datetime.now(),
                'created_by': self.env.user.id,
            })

        else:
            return