
from odoo import _, api, fields, models, Command
from odoo.exceptions import UserError


class ReturnPickingInherit(models.TransientModel):
    _inherit = 'stock.return.picking'

    @api.depends('picking_id')
    def _compute_moves_locations(self):
        for wizard in self:
            product_return_moves = [Command.clear()]
            if not wizard.picking_id._can_return():
                raise UserError(_("You may only return Done pickings."))

            # Fetch the default template for the product return lines
            line_fields = list(self.env['stock.return.picking.line']._fields)
            product_return_moves_data_tmpl = self.env['stock.return.picking.line'].default_get(line_fields)

            # Compute already returned, delivered, and sales return quantities
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.picking_id.name))])
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.picking_id.id)])
            all_deliveries = self.env['stock.picking'].search([('origin', '=', self.picking_id.name)])

            for i in self.picking_id.move_ids:
                original_line_qty = sum(self.picking_id.move_ids_without_package.mapped('quantity'))
                alternative_product = self.env['stock.request.item'].search([
                    ('main_product_id', '=', i.product_id.id),
                    ('is_alternative_product', '=', True),
                    ('nspr_picking_state', '=', 'done'),
                    ('request_picking_id', '=', self.picking_id.id)
                ], limit=1)
                available_alternative_product = self.env['stock.request.item'].search([
                    ('main_product_id', '=', i.product_id.id),
                    ('available_alternative_product', '=', True),
                    ('request_picking_id', '=', self.picking_id.id)
                ], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                    product = available_alternative_product.product_id
                else:
                    product = i.product_id

                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))

                total_line_return_qty = sum(all_returns.mapped('move_ids').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == i.product_id).mapped('done'))
                remaining_qty = original_line_qty - (total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty)

                if i.state == 'cancel':
                    continue
                if i.scrapped:
                    continue

                product_return_moves_data = dict(product_return_moves_data_tmpl)
                # Prepare the stock return picking line values from move
                product_return_moves_data.update(wizard._prepare_stock_return_picking_line_vals_from_move(i))
                # Here, update the quantity with the remaining quantity logic
                product_return_moves_data['quantity'] = min(product_return_moves_data['quantity'], remaining_qty)

                # if product_return_moves_data['quantity'] > 0:
                product_return_moves.append(Command.create(product_return_moves_data))

            if wizard.picking_id and not product_return_moves:
                raise UserError(
                    _("No products to return (only lines in Done state and not fully returned yet can be returned)."))

            if wizard.picking_id:
                wizard.product_return_moves = product_return_moves

    def _create_return(self):
        """Override to add custom logic for non-serial products"""
        new_picking = super(ReturnPickingInherit, self)._create_return()

        # Custom logic for non-serial products
        if self.picking_id.non_serial_custom:
            new_picking.nspr_return_from_parent = True
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.picking_id.name))])
            all_deliveries = self.env['stock.picking'].search([('origin', '=', self.picking_id.name)])
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.picking_id.id)])

            remaining_qty_dict = {}
            for i in self.picking_id.move_ids:
                re_product = i.product_id
                original_line_qty = sum(self.picking_id.move_ids_without_package.mapped('quantity'))
                alternative_product = self.env['stock.request.item'].search([
                    ('main_product_id', '=', i.product_id.id),
                    ('is_alternative_product', '=', True),
                    ('nspr_picking_state', '=', 'done'),
                    ('request_picking_id', '=', self.picking_id.id)
                ], limit=1)
                available_alternative_product = self.env['stock.request.item'].search([
                    ('main_product_id', '=', i.product_id.id),
                    ('available_alternative_product', '=', True),
                    ('request_picking_id', '=', self.picking_id.id)
                ], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                    product = available_alternative_product.product_id
                else:
                    product = i.product_id

                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids').filtered(lambda x: x.product_id == product).mapped('quantity'))

                present_return_picking_line_quantity = sum(self.product_return_moves.filtered(lambda x:x.product_id == i.product_id).mapped('quantity'))


                total_line_return_qty = sum(all_returns.mapped('move_ids').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == i.product_id).mapped('done'))
                remaining_qty = original_line_qty - (total_line_sales_return_qty + total_line_deliveries_qty + (total_line_return_qty - present_return_picking_line_quantity))
                remaining_qty_dict[re_product.id] = remaining_qty

            for return_move in self.product_return_moves:
                product = return_move.product_id
                remaining_qty = remaining_qty_dict.get(product.id, 0)

                if return_move.quantity > remaining_qty:
                    raise UserError(_('You cannot return more than the received or remaining quantity for product:\n "%s".\n'
                        'Maximum returnable quantity: %s') % (product.display_name, remaining_qty))
                elif return_move.quantity == remaining_qty:
                    self.picking_id.nspr_return_tag = True
                elif return_move.quantity < remaining_qty:
                    self.picking_id.nspr_partially_tag = True

        # Update picking type if warehouse return type exists
        picking_val = self.env['stock.picking.type'].search([
            ('default_location_dest_id', '=', self.picking_id.location_id.id),
            ('is_warehouse_return', '=', True)
        ])
        if picking_val:
            new_picking.write({'picking_type_id': picking_val.id})

        return new_picking

    # def action_create_returns(self):
    #     """Override to add custom context and return action"""
    #     self.ensure_one()
    #     new_picking = self._create_return()
    #
    #     ctx = dict(self.env.context)
    #     ctx.update({
    #         'search_default_draft': False,
    #         'search_default_assigned': False,
    #         'search_default_confirmed': False,
    #         'search_default_ready': False,
    #         'search_default_late': False,
    #         'search_default_available': False,
    #     })
    #
    #     return {
    #         'name': _('Returned Picking'),
    #         'view_mode': 'form,list,calendar',
    #         'res_model': 'stock.picking',
    #         'res_id': new_picking.id,
    #         'type': 'ir.actions.act_window',
    #         'context': ctx,
    #     }