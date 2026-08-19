from email.policy import default

from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
# from odoo.tools.populate import compute


class NormalInternalTransfer(models.Model):
    _inherit = "stock.picking"

    normal_transfer = fields.Boolean(default=False)

    get_normal_opration_type=fields.Many2many('stock.picking.type',compute="compute_default_normal_transfer_picking_type")

    is_normal_transfer_approver = fields.Boolean(compute='_compute_is_normal_transfer_approver')
    
    def _compute_is_normal_transfer_approver(self):
        for rec in self:
            rec.is_normal_transfer_approver = False
            # branch_wise_users = self.env['res.users']
            # users = self.env['res.users'].sudo().search([])
            # if rec.operating_unit_dest_id:
            #     branch_wise_users = users.filtered(
            #         lambda user: (
            #                              rec.transfer_to_branch.id in user.branch_ids.ids
            #                              or rec.transfer_to_branch.id == user.branch_id.id
            #                      )
            #                      and (
            #                              rec.operating_unit_dest_id.id in user.operating_unit_ids.ids
            #                              or rec.operating_unit_dest_id.id == user.default_operating_unit_id.id
            #                      )
            #     )
            # if self.env.user.id in branch_wise_users.ids:
            #     rec.is_normal_transfer_approver=True
            #
            # from_branch_users = users.filtered(
            #     lambda user: (
            #                          rec.branch_id.id in user.branch_ids.ids
            #                          or rec.branch_id.id == user.branch_id.id
            #                  )
            # )
            # if self.env.user.id in from_branch_users.ids:
            #     rec.is_normal_transfer_approver=False
            result = rec.env['res.users'].search([('partner_id', '=', rec.partner_id.id)])
            user = self.env.user
            allowed_warehouses = user.allowed_warehouse_ids
            destination_warehouse = self.env['stock.warehouse'].search([('lot_stock_id', 'child_of', rec.location_dest_id.id)], limit=1)
            if result and result.id == rec.env.user.id:
                if destination_warehouse and destination_warehouse in allowed_warehouses:
                    rec.is_normal_transfer_approver = True
                else:
                    rec.is_normal_transfer_approver = True
            else:
                rec.is_normal_transfer_approver = False

    def action_confirm(self):
        return super(NormalInternalTransfer, self).action_confirm()

    def write(self,vals):
        for rec in self:
            if vals.get('picking_type_id')==False:
                vals.pop('picking_type_id')
            if rec.normal_transfer == True and rec.location_id.id==rec.location_dest_id.id:
                raise ValidationError(_("Source and destination location should not be same"))
        return super(NormalInternalTransfer, self).write(vals)

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        if self.env.context.get('normal_transfer'):
            res['branch_id']=self.env.user.branch_id.id

        return res

    @api.depends('normal_transfer')
    def compute_default_normal_transfer_picking_type(self):
        for rec in self:
            get_type=self.env['stock.picking.type'].sudo().search([('code','=','internal')])
            rec.get_normal_opration_type=get_type.ids
            if rec.normal_transfer:
                rec.picking_type_id=None

    @api.onchange('stock_type_id','branch_id','is_non_saleable_warehouse_transfer')
    def set_operation_type(self):
        for rec in self:
            if rec.normal_transfer:
                rec.picking_type_id = None
                rec.location_id = None
                rec.location_dest_id = None

                if rec.get_normal_opration_type and (rec.branch_id or rec.picking_type_id):
                    warehouse = self.env['stock.warehouse'].sudo().search(
                        [('branch_id', '=', rec.branch_id.id), ('stock_type', '=', rec.stock_type_id.id)])
                    if rec.is_non_saleable_warehouse_transfer:
                        warehouse = self.env['stock.warehouse'].sudo().search(
                            [('branch_id', '=', rec.branch_id.id), ('stock_type', '=', rec.stock_type_id.id),('is_non_saleable_warehouse','=',True)])
                        rec.transfer_to_branch = None
                    else:
                        rec.transfer_to_branch=None
                    get_picking_type=rec.get_normal_opration_type.filtered(lambda x:x.warehouse_id.id in warehouse.ids)
                    rec.picking_type_id = get_picking_type[0] if get_picking_type else None
                    rec.dest_branch_id = None

                    if rec.transfer_to_branch and rec.stock_type_id:
                        warehouse = self.env['stock.warehouse'].sudo().search(
                            [('branch_id', '=', rec.transfer_to_branch.id), ('stock_type', '=', rec.stock_type_id.id)])

                        destination_loc = warehouse.lot_stock_id[0] if warehouse else None
                        rec.location_dest_id = destination_loc.id

                else:
                    rec.picking_type_id= None
                    rec.dest_branch_id = None

    @api.onchange('stock_type_id', 'transfer_to_branch')
    def set_dest_location(self):
        for rec in self:
            if rec.normal_transfer:
                if rec.transfer_to_branch and rec.stock_type_id:

                    warehouse = self.env['stock.warehouse'].sudo().search(
                        [('branch_id', '=', rec.transfer_to_branch.id), ('stock_type', '=', rec.stock_type_id.id)])

                    destination_loc = warehouse.lot_stock_id[0] if warehouse else None
                    rec.location_dest_id = destination_loc.id
                else:
                    rec.location_dest_id = None

    def _compute_location_id(self):
        for picking in self:
            if picking.normal_transfer:
                if picking.state in ('cancel', 'done') or picking.return_id:
                    continue
                picking = picking.with_company(picking.company_id)
                if picking.picking_type_id:
                    location_src = picking.picking_type_id.default_location_src_id
                    if location_src.usage == 'supplier' and picking.partner_id:
                        location_src = picking.partner_id.property_stock_supplier
                    location_dest = picking.picking_type_id.default_location_dest_id
                    if location_dest.usage == 'customer' and picking.partner_id:
                        location_dest = picking.partner_id.property_stock_customer
                    picking.location_id = location_src.id
                    picking.set_dest_location()
            else:
                return super(NormalInternalTransfer, self)._compute_location_id()


    allowed_partner_ids = fields.Many2many('res.partner',compute='_compute_allowed_partner_ids',)
    @api.depends('normal_transfer', 'transfer_to_branch')
    def _compute_allowed_partner_ids(self):
        for rec in self:
            rec.allowed_partner_ids = []
            if rec.normal_transfer:
                if rec.normal_transfer:
                    if rec.transfer_to_branch:
                        rec.allowed_partner_ids = self.env['res.users'].search([('branch_id', '=', rec.transfer_to_branch.id),('active','=',True)]).mapped('partner_id')




