# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from datetime import datetime, date
from odoo.exceptions import ValidationError, UserError


class SolutionType(models.Model):
    _name = "solution.type"
    _description = 'Solution Type'

    name = fields.Char(string='Name')
    description = fields.Text(string='Description')
