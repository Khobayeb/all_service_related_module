# -*- coding: utf-8 -*-
from collections import defaultdict
from lxml import etree

from odoo import models, fields, api, _
from odoo.exceptions import UserError
from odoo.tools import float_compare, frozendict


class AccountPaymentInherit(models.Model):
    _inherit = 'account.payment'


    is_from_service_advance_payment = fields.Boolean(default=False)
    service_order_id = fields.Many2one('field.service', string='Service Order')
