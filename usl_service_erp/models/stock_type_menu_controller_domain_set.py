from odoo import api, models, fields


class InheritStockPicking(models.Model):
    _inherit = 'stock.picking'

    menu_controller = fields.Char(string="Menu Controller")


    @api.onchange('stock_type_id')
    def _onchange_stock_type_id(self):
        stock_type = super(InheritStockPicking, self)._onchange_stock_type_id()
        allowed_warehouses = self.env['stock.warehouse'].browse(self.env.user.allowed_warehouse_ids.ids)
        if self.stock_type_id and self.menu_controller:
            if self.stock_type_id.name == 'Warranty':
                warehouses = allowed_warehouses.filtered(lambda w: w.is_warranty_warehouse)
            else:
                warehouses = allowed_warehouses.filtered(lambda w: not w.is_warranty_warehouse and not w.is_non_saleable_warehouse and not w.is_returnable_warehouse)

            domain = [('warehouse_id', 'in', warehouses.ids),('sequence_code', 'not in', ['ISSUE', 'ISSUER'])]

            if self.menu_controller == 'incoming':
                domain += [('code','=','incoming')]
            elif self.menu_controller == 'outgoing':
                domain += [('code', '=', 'outgoing')]
            elif self.menu_controller == 'internal':
                domain += [('code', '=', 'internal')]
            picking_type = self.env['stock.picking.type'].search(domain)
            if picking_type:
                domain = {'picking_type_id': [('id', 'in', picking_type.ids)]}
                return {'domain': domain}
        elif not self.stock_type_id:
            domain = {'picking_type_id': [('id', 'in', [])]}
            return {'domain': domain}

        return stock_type