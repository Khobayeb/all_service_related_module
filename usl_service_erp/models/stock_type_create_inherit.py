from odoo import api,models,fields
from odoo.exceptions import ValidationError


class InheritStockTypeConfig(models.Model):
    _inherit = 'stock.type.config'


    @api.model
    def create(self, vals):
        stock_type = self.env['stock.type.config'].search([('is_active', '=', True)])
        stock_type_names = stock_type.mapped('name')

        record_rtn = super(InheritStockTypeConfig, self).create(vals)

        if record_rtn.name in stock_type_names:
            raise ValidationError("Same Named Stock Type is Already Exist")
        else:
            all_branch = self.env['res.branch'].search([('company_id','=',self.env.company.id)])
            for branch in all_branch:
                warehouse_record = self.env['stock.warehouse'].create({
                    'name': record_rtn.name + " " + branch.branch_code,
                    'code': record_rtn.name + " " + branch.branch_code,
                    'branch_id': branch.id,
                })
                lot_stock_id = warehouse_record.lot_stock_id

                location_id = self.env['stock.location'].search([('id', '=', lot_stock_id.id)])
                location_id.write({
                    'branch_id': warehouse_record.branch_id.id,
                })

                self.env['stock.picking.type'].create({
                    'name': '/Issue',
                    'sequence_code': 'ISSUE',
                    'warehouse_id': warehouse_record.id,
                    'default_location_src_id': warehouse_record.lot_stock_id.id,
                    'default_location_dest_id': warehouse_record.lot_stock_id.id,
                    'code': 'internal',
                })
                self.env['stock.picking.type'].create({
                    'name': '/IssueR',
                    'sequence_code': 'ISSUER',
                    'warehouse_id': warehouse_record.id,
                    'default_location_src_id': warehouse_record.lot_stock_id.id,
                    'default_location_dest_id': warehouse_record.lot_stock_id.id,
                    'code': 'internal',
                    'is_warehouse_return': True,
                })

        return record_rtn

        # if record_rtn.name == 'Warranty' or record_rtn.name == 'Non-warranty':

        # operating_unit = self.env['operating.unit'].search([])
        # for record in operating_unit:
        #     warehouse_record = self.env['stock.warehouse'].create({
        #         'name': record.name + " " + record_rtn.name,
        #         'code': record.name + " " + record_rtn.name,
        #         'branch_id': self.env.user.branch_id.id,
        #         'operating_unit_id': record.id,
        #     })
        #     lot_stock_id = warehouse_record.lot_stock_id
        #
        #     location_id = self.env['stock.location'].search([('id', '=', lot_stock_id.id)])
        #     location_id.write({
        #         'branch_id': warehouse_record.branch_id.id,
        #     })
        #
        #     self.env['stock.picking.type'].create({
        #         'name': '/Issue',
        #         'sequence_code': 'ISSUE',
        #         'warehouse_id': warehouse_record.id,
        #         'default_location_src_id': warehouse_record.lot_stock_id.id,
        #         'default_location_dest_id': warehouse_record.lot_stock_id.id,
        #         'code': 'internal',
        #     })
        #     self.env['stock.picking.type'].create({
        #         'name': '/IssueR',
        #         'sequence_code': 'ISSUER',
        #         'warehouse_id': warehouse_record.id,
        #         'default_location_src_id': warehouse_record.lot_stock_id.id,
        #         'default_location_dest_id': warehouse_record.lot_stock_id.id,
        #         'code': 'internal',
        #         'is_warehouse_return': True,
        #     })

