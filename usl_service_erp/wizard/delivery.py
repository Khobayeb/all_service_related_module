# -*- coding: utf-8 -*-
from xlsxwriter import workbook

# from custom_module.usl_hrm_restful.common import default
from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
from io import BytesIO
from dateutil import relativedelta
import xlsxwriter
import base64
from datetime import datetime
from odoo.exceptions import UserError,ValidationError
from odoo.tools import html2plaintext


class ServiceOrderReceiveReportWizard(models.TransientModel):
    _name = "employee.wise.service.order.receive.report"
    _description = "Service Order Receive Report Wizard"


class ServiceOrderDeliveryReportWizard(models.TransientModel):
    _name = "employee.wise.service.order.delivery.report"
    _description = "Service Order Delivery Report Wizard"