from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError


class EngineerItemReturnInherit(models.Model):
    _inherit = "stock.picking"
    _order = 'name desc'

    item_return_custom = fields.Boolean(default=False)
    # return_no = fields.Char(readonly=True, default=lambda self: _('New'), string="Item Return No")
    # return_date = fields.Date(default=fields.Datetime.now, string="Return Date", tracking=True)
    # branch_id = fields.Many2one('res.branch', string='Branch', tracking=True)
    # currency = fields.Many2one('res.currency', string="Currency")
    # remark = fields.Text(string="Remark")

    @api.model
    def create(self, vals):
        res = super(EngineerItemReturnInherit, self).create(vals)
        if vals.get('return_no', _('New')) == _('New'):
            if res.picking_type_id.code == 'internal' \
                    and res.item_return_custom == True:
                val = self.env['ir.sequence'].next_by_code('engineer.item.return') or _('New')
                res.name = val
        return res

    @api.onchange('stock_type_id')
    def _onchange_stock_type_id(self):
        stock_rec = super(EngineerItemReturnInherit, self)._onchange_stock_type_id()
        domain = {}
        if self.item_return_custom and self.stock_type_id:
            picking_type = self.env['stock.picking.type'].search([
                ('warehouse_id', 'in', self.env.user.allowed_warehouse_ids.ids), ('code', '=', 'internal'),
                ('sequence_code', 'not in', ['ISSUE', 'ISSUER'])
            ])
            if picking_type:
                domain['picking_type_id'] = [('id', 'in', picking_type.ids)]
            return {'domain': domain}

        elif not self.stock_type_id:
            domain = {'picking_type_id': [('id', 'in', [])]}
            return {'domain': domain}
        return stock_rec


    @api.onchange('item_return_custom')
    def _onchange_item_return_custom(self):
        domain = {}
        # warehouse_id = self.env.user.context_default_warehouse_id
        # locations = self.env['stock.location'].search([('id', '=', warehouse_id.lot_stock_id.id)]).id
        # self.location_dest_id = locations
        allowed_warehouse_ids = self.env.user.allowed_warehouse_ids
        if allowed_warehouse_ids and self.item_return_custom:
            locations = self.env['stock.location'].search(
                [('id', 'in', allowed_warehouse_ids.mapped('lot_stock_id').ids), ('usage', '=', 'internal')]
            )
            domain['location_id'] = [('id', 'in', locations.ids)]
            domain['stock_type_id'] = [('name', 'in', ['Warranty', 'Non-Warranty'])]
            domain['location_dest_id'] = [('id', 'in', locations.ids)]
        return {'domain': domain}


