from odoo import api,models,fields

class InheritStockWarehouse(models.Model):
    _inherit = 'stock.warehouse'

    is_engineering_warehouse = fields.Boolean('IS Engineering Warehouse')