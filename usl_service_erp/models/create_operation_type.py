from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class OperatingUnitInherit(models.Model):
    _inherit = "operating.unit"

    branch_id = fields.Many2one('res.branch', string="Branch")
    is_fd_dept = fields.Boolean(string="Is Executive Department")

    # @api.model
    # def create(self, vals):
    #     # Prevent infinite recursion using context flag
    #     if self.env.context.get('prevent_recursion'):
    #         return super(OperatingUnitInherit, self).create(vals)
    #
    #     record = super(OperatingUnitInherit, self).create(vals)
    #
    #     all_branch = self.env['res.branch'].search([('company_id', '=', self.env.company.id)])
    #
    #     for branch in all_branch:
    #         if branch.id != record.branch_id.id:
    #             self.env['operating.unit'].with_context(prevent_recursion=True).create({
    #                 'name': record.name + branch.branch_code,
    #                 'parent_id': record.parent_id,
    #                 'code': record.code + branch.branch_code,
    #                 'branch_id': branch.id,
    #             })
    #
    #     return record

        # for rec in stock_type:
        #     warehouse_record = None
        #     if rec.name == "Warranty":
        #         warehouse_record = self.env['stock.warehouse'].create({
        #             'name':record.name +" "+ rec.name,
        #             'code': record.name +" "+ rec.name,
        #             'branch_id':self.env.user.branch_id.id,
        #             'is_warranty_warehouse': True,
        #             'operating_unit_id': record.id,
        #         })
        #     elif rec.name == "Non-Warranty":
        #         warehouse_record = self.env['stock.warehouse'].create({
        #             'name':record.name +" "+ rec.name,
        #             'code': record.name +" "+ rec.name,
        #             'branch_id':self.env.user.branch_id.id,
        #             'operating_unit_id': record.id,
        #         })
        #
        #     if warehouse_record:
        #         lot_stock_id = warehouse_record.lot_stock_id
        #
        #         location_id = self.env['stock.location'].search([('id','=',lot_stock_id.id)])
        #         location_id.write({
        #             'branch_id':warehouse_record.branch_id.id,
        #         })
        #
        #         self.env['stock.picking.type'].create({
        #             'name':'/Issue',
        #             'sequence_code': 'ISSUE',
        #             'warehouse_id':warehouse_record.id,
        #             'default_location_src_id':warehouse_record.lot_stock_id.id,
        #             'default_location_dest_id':warehouse_record.lot_stock_id.id,
        #             'code': 'internal',
        #         })
        #         self.env['stock.picking.type'].create({
        #             'name': '/IssueR',
        #             'sequence_code': 'ISSUER',
        #             'warehouse_id': warehouse_record.id,
        #             'default_location_src_id': warehouse_record.lot_stock_id.id,
        #             'default_location_dest_id': warehouse_record.lot_stock_id.id,
        #             'code':'internal',
        #             'is_warehouse_return': True,
        #         })
