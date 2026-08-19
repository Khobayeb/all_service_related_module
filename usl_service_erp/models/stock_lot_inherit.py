# -*- coding: utf-8 -*-
from odoo import models, api,_

class StockLot(models.Model):
    _inherit = 'stock.lot'

    @api.model
    def create(self, vals):
        # If company_id is not provided, set current user's company
        if not vals.get('company_id'):
            vals['company_id'] = self.env.company.id
        return super(StockLot, self).create(vals)
