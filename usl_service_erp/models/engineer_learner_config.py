# -*- coding: utf-8 -*-
from xlsxwriter import workbook

# from custom_module.usl_hrm_restful.common import default
from odoo import models, fields, api
from odoo.tools import DEFAULT_SERVER_DATE_FORMAT as DATE_FORMAT
from odoo.tools import DEFAULT_SERVER_DATETIME_FORMAT as DATETIME_FORMAT
import xlsxwriter
import base64
from io import BytesIO
from dateutil import relativedelta
from datetime import datetime
from odoo.exceptions import UserError,ValidationError
from odoo.tools import html2plaintext


class EngineerLearnerConfigure(models.Model):
    _name = "engineer.learner.config"
    _description = "Engineer learner config"
    _rec_name = "learner_id"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    engineer_id = fields.Many2one('res.users', string='Engineer', tracking=True)
    department_id = fields.Many2one('operating.unit', string='Department', tracking=True)
    company_id = fields.Many2one('res.company',string='Company')
    learner_id = fields.Char(string='Learner ID', tracking=True)
    status = fields.Boolean(string='Active', default=True, tracking=True)




