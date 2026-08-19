from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools import float_is_zero
from bs4 import BeautifulSoup


class PreviousSOLogData(models.Model):
    _name = "previous.so.log.data"

    so_number = fields.Many2one('field.service', string='So Number')
    pre_so_number = fields.Many2one('field.service', string='So Number')
    imei_no = fields.Char(string="IMEI Number")
    repair_status = fields.Many2one("repair.status", string="Repair Status")
    item_receive_branch = fields.Many2one("res.branch", string='Item Receive Branch')
    service_order_date = fields.Datetime(string="Service Order Date")
    receive_by = fields.Many2one('res.users', string='ReceiveBy')
    delivery_no = fields.Char(string='Service Order Delivery No')
    delivery_date = fields.Datetime(string='DeliveryDate')
    delivery_by = fields.Many2one('res.users', string='DeliveryBy')
    monitoring_data_id=fields.Many2one('field.service.monitoring.data')