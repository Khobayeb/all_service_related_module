from odoo import fields, models


class LineTransactionLog(models.Model):
    _name = "line.transaction.log"


    st_log_id = fields.Many2one(comodel_name='service.transaction.log', string='Service Transaction')
    transaction_id = fields.Integer(string='Transaction ID')
    add_part_id = fields.Many2one(comodel_name='add.part', string='Add Part ID')
    consumption_id = fields.Many2one(comodel_name='so.item.consumption', string='Consumption ID')
    transaction_type = fields.Char(string='Transaction Type')
    part_id = fields.Many2one(comodel_name='product.product', string='Product')
    service_order_id = fields.Many2one(comodel_name='field.service', string='Service Order')
    pq_create_by = fields.Many2one(comodel_name='res.users', string='Create By')
    pq_create_by_name = fields.Char(string='Create ID Name')
    pq_create_date = fields.Datetime(string='Create Date')
    pq_approve_by = fields.Many2one(comodel_name='res.users', string='Approve By')
    pq_approve_by_name = fields.Char()
    pq_approve_date = fields.Datetime(string='Approve Date')
    picking_id = fields.Many2one(comodel_name='stock.picking', string='Picking')
    account_move_id = fields.Many2one(comodel_name='account.move', string='Account Move')


