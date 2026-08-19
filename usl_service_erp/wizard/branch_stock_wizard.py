from itertools import product
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
# from odoo.fields import Default

class ProductStockReportWizard(models.TransientModel):
    _name = 'product.stock.report.wizard'
    _description = 'Product Stock Report Wizard'

    product_id = fields.Many2one('product.product', string='Product', required=True)
    stock_lines = fields.One2many('product.stock.report.line', 'wizard_id', string='Stock Lines')
    required_qty = fields.Float('Required Quantity')
    picking_id = fields.Many2one('stock.picking', string='Picking')
    diagnosis_id = fields.Many2one('diagnosis.repair')
    stock_type = fields.Selection([('warranty', 'Warranty'), ('none', 'Non-Warranty')], string="Stock Type")
    part_line_id = fields.Many2one('add.part')
    delivery_location = fields.Many2one('stock.location', string='Destination Location')
    alternative_product = fields.Boolean(string='Alternative Product', default=False)
    product_ids = fields.Many2one('product.product', string='Alternative Products')
    alternative_product_ids = fields.Many2many('product.product', string='Alternative Products')
    is_alternative =  fields.Boolean(string='Is Alternative', default=False)
    alternative_qty = fields.Float('Required Quantity')
    required_alternative_qty = fields.Float('Required Quantity')

    @api.onchange('alternative_product', 'product_id')
    def _onchange_alternative_product(self):
        if self.alternative_product and self.product_id:
            product_template = self.product_id.product_tmpl_id
            if product_template.alternative_product_ids:
                alternative_ids = product_template.alternative_product_ids.filtered(lambda p: p.active).mapped('product_variant_ids').ids
                self.alternative_product_ids = alternative_ids
            else:
                self.alternative_product_ids = [(5, 0, 0)]
        else:
            self.alternative_product_ids = [(5, 0, 0)]
    @api.onchange('product_ids')
    def _onchange_product_ids(self):
        if self.product_ids:
            product = self.product_ids[0]
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', self.product_ids.id),
                ('location_id', '=', self.delivery_location.id)
            ])

            total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
            available_alter_product = self.picking_id.available_alternative_item_ids.filtered(lambda r: r.main_product_id == self.product_id and r.available_alternative_product == True)
            total_delivered_qty = 0
            total_line_return_qty = 0
            total_line_sales_return_qty = 0
            if self.picking_id.name != False:
                all_deliveries = self.env['stock.picking'].search([('origin', '=', self.picking_id.name)])
                all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.picking_id.id)])
                all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.picking_id.id))])
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == self.product_id).mapped('done'))
                total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == self.product_id).mapped('quantity'))
                total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == self.product_id).mapped('quantity'))
            if total_available_qty >= self.required_alternative_qty - (total_delivered_qty+total_line_sales_return_qty+total_line_return_qty):
                # available_alter_product =self.picking_id.available_alternative_item_ids.filtered(lambda r: r.main_product_id == self.product_id and r.available_alternative_product == True)
                if available_alter_product:
                    raise ValidationError( _('This Available Alternative item Added.If you change item please Remove First'))
                else:
                    request = self.env['stock.request.item'].create({
                        'request_picking_id': self.picking_id.id,
                        'main_product_id': self.product_id.id,
                        'product_id': self.product_ids.id,
                        'reference': self.picking_id.name,
                        'available_alternative_product': self.alternative_product,
                    })
                    self.picking_id.write({
                        'available_alternative_item_ids': [(4, request.id)]
                    })
                    self.env.cr.commit()
                    error_message = "The following product has sufficient stock. No need for an alternative request:\n"
                    error_message += f"- {product.display_name}: Available = {total_available_qty}\n"
                    raise UserError(_(error_message))
            elif available_alter_product:
                raise ValidationError(_('This Available Alternative item Added.If you change item please Remove First'))
            else:
                alternative_request_items = self.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == self.product_id and r.requisition_status == 'pending' and (r.nspr_picking_state is None or r.nspr_picking_state == False) and r.is_alternative_product == True)
                alternative_items = self.picking_id.alternative_request_item_ids.filtered(lambda r: r.product_id.id and r.main_product_id == self.product_id and r.nspr_picking_state in ['confirmed', 'assigned', 'done'] and r.is_alternative_product == True)
                total_request_qty = sum(alternative_request_items.mapped('demand_qty'))
                total_items_qty = sum(alternative_items.mapped('demand_qty'))
                total_delivered_qty = 0
                total_line_return_qty = 0
                total_line_sales_return_qty = 0
                if self.picking_id.name != False:
                    all_deliveries = self.env['stock.picking'].search([('origin', '=', self.picking_id.name)])
                    all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.picking_id.id)])
                    all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.picking_id.id))])
                    total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == self.product_id).mapped('done'))
                    total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == self.product_id).mapped('quantity'))
                    total_delivered_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == self.product_id).mapped('quantity'))
                unique_alt_products = self.env['product.product'].browse([item.product_id.id for item in alternative_request_items])
                uni_alt_products =  self.env['product.product'].browse([item.product_id.id for item in alternative_items])
                unique_product_names = ", ".join(product.display_name for product in unique_alt_products)
                confirmed_product_names = ", ".join(product.display_name for product in uni_alt_products)
                if total_delivered_qty:
                    if unique_alt_products:
                        if unique_alt_products != product:
                            raise ValidationError(_( f'The following alternative items are already added.If you need, please add responding items:\n -{unique_product_names}.'))
                    if uni_alt_products:
                        if uni_alt_products != product:
                            raise ValidationError( _(f'The following alternative items are already added.If you need, please add responding items:\n -{confirmed_product_names}. '))
                    self.alternative_qty = self.required_alternative_qty - (total_available_qty+total_delivered_qty+total_request_qty+total_items_qty+total_line_sales_return_qty+total_line_return_qty)
                    total_demand_qty = sum(item.demand_qty for item in alternative_request_items) + sum(item.demand_qty for item in alternative_items)
                    if total_demand_qty != self.alternative_qty:
                        # self._compute_and_update_stock_lines(product)
                        # self.alternative_qty = self.required_qty - total_available_qty
                        self.alternative_qty = self.required_alternative_qty - (total_available_qty+total_delivered_qty+total_line_sales_return_qty+total_line_return_qty)
                        self._compute_and_update_stock_lines(product)
                    else:
                        raise ValidationError(_('This Alternative item Added.If you change, please Remove or Cancel corresponding item'))
                        # self.alternative_qty = self.required_qty - total_available_qty
                        # self._compute_and_update_stock_lines(product)
                else:
                    self.alternative_qty = self.required_alternative_qty-(total_available_qty+total_request_qty+total_items_qty++total_line_sales_return_qty+total_line_return_qty)
                    self._compute_and_update_stock_lines(product)

    def _compute_and_update_stock_lines(self, product):
        if self.delivery_location:
            stock_lines = self._compute_stock_lines(product, self.delivery_location)
            self.stock_lines = [(6, 0, stock_lines.ids)]
        else:
            self.stock_lines = [(5, 0, 0)]
    show_eng_warehouse_location=fields.Boolean()
    eng_warehouse_location=fields.Many2one('stock.location', string="Destination Location" , domain="[('id','in',engineer_location_domain)]")
    engineer_location_domain=fields.Many2many('stock.location')

    @api.model
    def default_get(self, fields):
        res = super(ProductStockReportWizard, self).default_get(fields)
        if self._context.get('default_product_id'):
            diagnosis_id = self._context.get('default_diagnosis_id')
            stock_type = self._context.get('default_stock_type')
            product = self.env['product.product'].browse(self._context['default_product_id'])
            delivery_location = self.env['stock.location'].browse(self._context['default_delivery_location'])
            if diagnosis_id:
                stock_lines = self._compute_stock_lines_dr(product, diagnosis_id, stock_type)
            else:
                stock_lines = self._compute_stock_lines(product, delivery_location)
            res.update({
                'product_id': product.id,
                'delivery_location': delivery_location.id,
                'stock_lines': [(6, 0, stock_lines.ids)],
            })
        return res

    def _compute_stock_lines_dr(self, product, diagnosis_id, stock_type):
        stock_lines = []
        get_diagnosis_data = self.env['diagnosis.repair'].sudo().search([('id', '=', diagnosis_id)], limit=1)
        if stock_type == 'warranty':
            # Find all warehouses with is_returnable_warehouse set to True
            # warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True),('id','not in',self.env.user.allowed_warehouse_ids.ids)])
            warehouses = self.env['stock.warehouse'].search(
                [('is_warranty_warehouse', '=', True),('is_returnable_warehouse', '=', False)])
        if stock_type == 'none':
            # Find all warehouses with is_returnable_warehouse set to True
            # warehouses = self.env['stock.warehouse'].search(
            #     [('is_warranty_warehouse', '=', False), ('is_returnable_warehouse', '=', False),
            #      ('is_non_saleable_warehouse', '=', False),('id','not in',self.env.user.allowed_warehouse_ids.ids)])
            warehouses = self.env['stock.warehouse'].search(
                [('is_warranty_warehouse', '=', False), ('is_returnable_warehouse', '=', False),
                 ('is_non_saleable_warehouse', '=', False)])
        # Get all locations associated with these warehouses
        location_ids = warehouses.mapped('lot_stock_id.id')
        # Search for stock quant records only in these locations
        quants = self.env['stock.quant'].sudo().search([
            ('product_id', '=', product.id),
            ('location_id', 'in', location_ids),
            ('quantity', '>', 0)  # Ensure we only consider positive quantities
        ])
        # Aggregate quantities by location
        quantity_by_location = {}
        for quant in quants:
            loc_id = quant.location_id.id
            # Assuming available_qty or similar field represents the available quantity
            available_qty = quant.quantity - quant.reserved_quantity
            quantity_by_location[loc_id] = quantity_by_location.get(loc_id, 0) + available_qty

        for loc_id, quantity in quantity_by_location.items():
            if quantity > 0:
                stock_lines.append({
                    'location_id': loc_id,
                    'quantity': quantity,
                    'product_id': product.id,
                })

        return self.env['product.stock.report.line'].create(stock_lines)

    def _compute_stock_lines(self, product, delivery_location, diagnosis_id=False):
        stock_lines = []
        # Find all warehouses with is_returnable_warehouse set to True
        warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True)])
        # Get all locations associated with these warehouses
        location_ids = warehouses.mapped('lot_stock_id.id')
        # warranty_warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True), (
        # 'operating_unit_id', 'not in', self.env.user.operating_unit_ids.ids)])
        # get_location_ids = warranty_warehouses.mapped('lot_stock_id')
        delivery_location_ids = delivery_location.id
        # delivery_location_ids = self.env['stock.location'].search(
        #     [('usage', '=', 'internal'), ('active', '=', True), ('branch_id', '=', self.env.user.branch_id.id),
        #      ('id', 'in', get_location_ids.ids)]).ids
        # if self.picking_id:
        #     pick_id = self.env['stock.picking'].search([('id', '=', self.picking_id)])
        #     delivery_location_ids = pick_id.delivery_location.id
        #     print('delivery_location_ids------',delivery_location_ids)
        if delivery_location_ids:
            location_ids = [loc_id for loc_id in location_ids if loc_id != delivery_location_ids]

        # Search for stock quant records only in these locations
        quants = self.env['stock.quant'].sudo().search([
            ('product_id', '=', product.id),
            ('location_id', 'in', location_ids),
            ('quantity', '>', 0)  # Ensure we only consider positive quantities
        ])
        # Aggregate quantities by location
        quantity_by_location = {}
        for quant in quants:
            loc_id = quant.location_id.id
            # Assuming available_qty or similar field represents the available quantity
            available_qty = quant.quantity - quant.reserved_quantity
            quantity_by_location[loc_id] = quantity_by_location.get(loc_id, 0) + available_qty

        for loc_id, quantity in quantity_by_location.items():
            if quantity > 0:
                stock_lines.append({
                    'location_id': loc_id,
                    'quantity': quantity,
                    'product_id': product.id,
                })

        return self.env['product.stock.report.line'].create(stock_lines)

    def action_confirm(self):
        total_demand_qty = sum(line.demand_qty for line in self.stock_lines)
        if self.alternative_product:
            if total_demand_qty != self.alternative_qty:
                raise ValidationError(
                    _('The total demand quantity must equal the required quantity (%s). Total entered: %s') % (
                        self.alternative_qty, total_demand_qty))
        else:
            if total_demand_qty > self.required_qty:
                raise ValidationError(
                    _('The total demand quantity must equal the required quantity (%s). Total entered: %s') % (
                        self.required_qty, total_demand_qty))
        for line in self.stock_lines:
            # Check if location_id belongs to user's branch
            if line.demand_qty > 0:
                user_branch = self.env.user.branch_id
                if line.location_id and user_branch:
                    if line.location_id and user_branch and line.location_id.branch_id.id != user_branch.id:
                        raise UserError(_('You can select your branch (%s) location 0nly!') % user_branch.name)
            line.action_create_request_item_confirm()

    def action_confirm_dr(self):
        total_demand_qty = sum(line.demand_qty for line in self.stock_lines)
        # if total_demand_qty != self.required_qty:
        #     raise ValidationError(
        #         _('The total demand quantity must equal the required quantity (%s). Total entered: %s') % (
        #             self.required_qty, total_demand_qty))
        if total_demand_qty > self.required_qty:
            raise ValidationError(
                _('The total demand quantity can not greater then required quantity (%s). Total entered: %s') % (
                    self.required_qty, total_demand_qty))
        for line in self.stock_lines:
            if line.demand_qty > 0:
                user_branch = self.env.user.branch_id
                if line.location_id and user_branch:
                    if line.location_id and user_branch and line.location_id.branch_id.id != user_branch.id:
                        raise UserError(_('You can select your branch (%s) location 0nly!') % user_branch.name)
            line.action_create_request_item_dr()
        self.part_line_id.request_qty += total_demand_qty

    # @api.model
    # def create(self, vals):
    #     if 'stock_lines' in vals:
    #         for line in vals['stock_lines']:
    #             if line[0] == 0:
    #                 demand_qty = line[2].get('demand_qty', 0)
    #                 quantity = line[2].get('quantity', 0)
    #
    #                 if quantity == 0:
    #                     quantity = line.quantity
    #
    #                 if demand_qty > quantity:
    #                     raise UserError(
    #                         _('Demand quantity (%s) must be less than or equal to available quantity (%s)!') % (
    #                         demand_qty, quantity))
    #
    #     res = super(ProductStockReportWizard, self).create(vals)
    #     return res
    #
    # def write(self, vals):
    #     if 'stock_lines' in vals:
    #         for line in vals['stock_lines']:
    #             if line[0] == 1:
    #                 demand_qty = line[2].get('demand_qty', 0)
    #                 quantity = line[2].get('quantity', 0)
    #
    #                 if quantity == 0:
    #                     quantity =line.quantity
    #
    #                 if demand_qty > quantity:
    #                     raise UserError(
    #                         _('Demand quantity (%s) must be less than or equal to available quantity (%s)!') % (
    #                         demand_qty, quantity))
    #
    #             elif line[0] == 0:
    #                 demand_qty = line[2].get('demand_qty', 0)
    #                 quantity = line[2].get('quantity', 0)
    #                 if quantity == 0:
    #                     quantity = line.quantity
    #
    #                 if demand_qty > quantity:
    #                     raise UserError(
    #                         _('Demand quantity (%s) must be less than or equal to available quantity (%s)!') % (
    #                         demand_qty, quantity))
    #
    #     res = super(ProductStockReportWizard, self).write(vals)
    #     return res


class ProductStockReportLine(models.TransientModel):
    _name = 'product.stock.report.line'
    _description = 'Product Stock Report Line'

    wizard_id = fields.Many2one('product.stock.report.wizard', string='Wizard Reference')
    location_id = fields.Many2one('stock.location', string='Location')
    quantity = fields.Float(string='Quantity', digits='Product Unit of Measure')
    product_id = fields.Many2one('product.product', string='Product')
    demand_qty = fields.Float(string='Demand Quantity', digits='Product Unit of Measure')
    delivery_location = fields.Many2one('stock.location', string='Location', related='wizard_id.delivery_location')
    main_product = fields.Many2one('product.product', string='Main Product', related='wizard_id.product_id')

    def action_create_request_item_dr(self):
        for line in self:
            dest_locations = self.env['stock.location'].search([('usage', '=', 'internal'), ('active', '=', True),
                                                                ('branch_id', 'in', self.env.user.branch_ids.ids)])
            # if not dest_locations:
            #     raise UserError(_('No destination locations found in other branches!'))
            # picking = line.wizard_id.picking_id
            # diagnosis_id = line.wizard_id.diagnosis_id
            # if not picking:
            #     raise UserError(_('No corresponding picking found!'))
            if line.demand_qty> line.quantity:
                raise UserError(_('Your Demand quantity must be equal or less than required quantity!'))
            if line.demand_qty <= 0:
                continue
            # if not line.delivery_location:
            #     raise UserError(_('No Delivery location found,Please select Delivery location first!'))
            picking = line.wizard_id.picking_id
            diagnosis_id = line.wizard_id.diagnosis_id
            # if not picking:
            #     raise UserError(_('No corresponding picking found!'))
            wizard = self.wizard_id
            total_demand_qty = sum(line.demand_qty for line in wizard.stock_lines)
            # if total_demand_qty != wizard.required_qty:
            #     raise ValidationError(_('The total demand quantity must be equal to the required quantity!'))
            if total_demand_qty > wizard.required_qty:
                raise ValidationError(_('The total demand quantity can not be greater then required quantity!'))

            get_existing_part_line=line.wizard_id.diagnosis_id.stock_request_item_ids.filtered(lambda x:x.part_line_id.id==line.wizard_id.part_line_id.id)
            if get_existing_part_line:
                for request_line in get_existing_part_line:
                    request_line.demand_qty+=line.demand_qty
                    request_line.receive_qty+=line.demand_qty
            else:
                request = self.env['stock.request.item'].create({
                    'request_picking_id': picking.id,
                    'request_diagnosis_id': diagnosis_id.id,
                    'product_id': line.product_id.id,
                    'demand_qty': line.demand_qty,
                    'receive_qty': line.demand_qty,
                    'location_id': line.location_id.id,
                    'location_dest_id': None,
                    'reference': picking.name or diagnosis_id.name,
                    'part_line_id': line.wizard_id.part_line_id.id,
                    'location_dest_id':line.wizard_id.eng_warehouse_location.id,
                    'state': 'new',
                    'receive_status':'pending',
                    'stock_type':line.wizard_id.part_line_id.stock_type
                })
                picking.write({
                    'stock_request_item_ids': [(4, request.id)]
                })
            # picking.move_ids_without_package.show_reset_stock =True

    # def action_create_request_item(self):

    def action_create_request_item_confirm(self):
        for line in self:
            if line.demand_qty > line.quantity:
                raise UserError(_('Your Demand quantity must be equal or less than required quantity!'))
            if line.demand_qty <= 0:
                continue
            # if not line.delivery_location:
            #     raise UserError(_('No Delivery location found,Please select Delivery location first!'))
            picking = line.wizard_id.picking_id
            if not picking:
                raise UserError(_('No corresponding picking found!'))
            if picking:
                picking.nsp_transit = True
            wizard = self.wizard_id
            total_demand_qty = sum(line.demand_qty for line in wizard.stock_lines)
            if wizard.alternative_product:
                if total_demand_qty != wizard.alternative_qty:
                    raise ValidationError(_('The total demand quantity must be equal or less than the required quantity!'))
                product_id = wizard.product_ids.id
                if not product_id:
                    raise UserError(_('No product selected! Please select a valid product.'))
                request = self.env['stock.request.item'].create({
                    'request_picking_id': picking.id,
                    'main_product_id': line.main_product.id,
                    'product_id': line.product_id.id,
                    'demand_qty': line.demand_qty,
                    'location_id': line.location_id.id,
                    'location_dest_id': line.delivery_location.id,
                    'reference': picking.name,
                    'requisition_status': 'pending',
                    'is_alternative_product': wizard.alternative_product,
                })
                picking.write({
                    'alternative_request_item_ids': [(4, request.id)]
                })
            else:
                if total_demand_qty > wizard.required_qty:
                    raise ValidationError(_('The total demand quantity must be equal or less than the required quantity!'))
                request = self.env['stock.request.item'].create({
                    'request_picking_id': picking.id,
                    'product_id': line.product_id.id,
                    'demand_qty': line.demand_qty,
                    'location_id': line.location_id.id,
                    'location_dest_id': line.delivery_location.id,
                    'reference': picking.name,
                    'requisition_status': 'pending'
                })
                picking.write({
                    'stock_request_item_ids': [(4, request.id)]
                })

