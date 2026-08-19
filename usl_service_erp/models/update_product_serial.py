from odoo import api, fields, models
from odoo.exceptions import ValidationError


class UntrackedProduct(models.Model):
    _name = 'untracked.product'
    _description = 'Untracked Product'

    product_id = fields.Many2one('product.product', string='Product', required=True)
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        domain="[('usage','=','internal')]",
        required=True
    )
    untracked_lots = fields.Many2many('stock.lot', string='Untracked Lots')
    quantity = fields.Integer(string='Quantity', compute='_compute_quantity')

    @api.depends('untracked_lots')
    def _compute_quantity(self):
        for record in self:
            record.quantity = len(record.untracked_lots)


class UpdateProductSerial(models.Model):
    _name = 'update.product.serial'
    _description = 'Update Product Serial'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    state = fields.Selection([
        ('draft', 'Draft'),
        ('applied', 'Applied'),
    ], string='Status', default='draft', tracking=True)

    product_id = fields.Many2one('product.product', string='Product', tracking=True)
    location_id = fields.Many2one(
        'stock.location',
        string='Location',
        domain="[('usage','=','internal')]",
        tracking=True
    )

    lot_ids = fields.Text(string='Current Serials', tracking=True) # Existing Serial
    new_serials = fields.Text(string='New Serials', tracking=True) # User Serial
    apply_on_untrack_lot = fields.Boolean(string='Apply on Untrack Lot', tracking=True)
    untracked_products = fields.Many2many(
        'untracked.product',
        string='Untracked Products',
        readonly=True
    )

    @api.model
    def default_get(self, fields_list):
        res = super(UpdateProductSerial, self).default_get(fields_list)
        # Get user's allowed warehouse IDs
        # For admin users (base.group_system), use all warehouses
        user = self.env.user
        is_admin = user.has_group('base.group_system')
        if is_admin:
            allowed_warehouses = self.env['stock.warehouse'].search([])
        else:
            allowed_warehouses = user.allowed_warehouse_ids
        
        if allowed_warehouses:
            # Get the stock locations for allowed warehouses
            warehouse_locations = allowed_warehouses.mapped('lot_stock_id')
            # Find quants with untracked lots in user's allowed warehouses
            quants = self.env['stock.quant'].search([
                ('location_id', 'in', warehouse_locations.ids),
                ('lot_id', '!=', False),
            ])
            # Filter quants with lots name ilike 'untracked%'
            untracked_quants = quants.filtered(
                lambda q: q.lot_id and q.lot_id.name.lower().startswith('untracked')
            )
            # Get unique product-location combinations
            untracked_products = []
            seen = set()
            for quant in untracked_quants:
                key = (quant.product_id.id, quant.location_id.id)
                if key not in seen and key[0] and key[1]:
                    seen.add(key)
                    # Create or get untracked.product record
                    untracked_product = self.env['untracked.product'].search([
                        ('product_id', '=', key[0]),
                        ('location_id', '=', key[1]),
                    ], limit=1)
                    if not untracked_product:
                        untracked_product = self.env['untracked.product'].create({
                            'product_id': key[0],
                            'location_id': key[1],
                        })
                    # Add all untracked lots for this product-location combination
                    lots_in_quant = untracked_quants.filtered(
                        lambda q: q.product_id.id == key[0] and q.location_id.id == key[1]
                    ).mapped('lot_id')
                    untracked_product.untracked_lots = [(6, 0, lots_in_quant.ids)]
                    untracked_products.append(untracked_product.id)
            if 'untracked_products' in fields_list:
                res['untracked_products'] = [(6, 0, untracked_products)]
        return res

    @api.onchange('product_id', 'location_id', 'apply_on_untrack_lot')
    def _onchange_serial(self):
        for rec in self:
            # If apply_on_untrack_lot is unchecked, clear lot_ids
            if not rec.apply_on_untrack_lot:
                rec.lot_ids = False
                return

            rec.lot_ids = False

            if rec.product_id and rec.location_id:
                quants = self.env['stock.quant'].search([
                    ('product_id', '=', rec.product_id.id),
                    ('location_id', '=', rec.location_id.id),
                    # ('quantity', '>', 0),
                    ('lot_id', '!=', False),
                ])

                # Get all lots with 'untracked' prefix (case-insensitive)
                lots = quants.mapped('lot_id').filtered(
                    lambda lot: lot.name.lower().startswith('untracked')
                ).mapped('name')

                # Convert list → newline text
                rec.lot_ids = '\n'.join(lots)

    # def action_apply_serial_update(self):
    #     for rec in self:
    #         if not rec.lot_ids or not rec.new_serials:
    #             raise ValidationError("Both current and new serials are required!")
    #
    #         old_list = rec.lot_ids.split('\n')
    #         new_list = rec.new_serials.split('\n')
    #
    #         if len(old_list) != len(new_list):
    #             raise ValidationError("Serial count mismatch!")
    #
    #         for old_serial, new_serial in zip(old_list, new_list):
    #             lot = self.env['stock.lot'].search([('name', '=', old_serial.strip())], limit=1)
    #
    #             if lot:
    #                 # Optional: check duplicate
    #                 existing = self.env['stock.lot'].search([('name', '=', new_serial.strip())], limit=1)
    #                 if existing:
    #                     raise ValidationError(f"Serial {new_serial} already exists!")
    #
    #                 lot.name = new_serial.strip()

    def action_apply_serial_update(self):
        for rec in self:
            if not rec.lot_ids or not rec.new_serials:
                raise ValidationError("Both current and new serials are required!")

            old_list = [s.strip() for s in rec.lot_ids.split('\n') if s.strip()]
            new_list = [s.strip() for s in rec.new_serials.split('\n') if s.strip()]

            if len(old_list) != len(new_list):
                raise ValidationError("Serial count mismatch!")

            # Check for duplicates inside new_serials
            seen = set()
            for new_serial in new_list:
                if new_serial in seen:
                    raise ValidationError(
                        f"Duplicate serial found: '{new_serial}'. Each serial number must be unique."
                    )
                seen.add(new_serial)

            # Process each pair
            for old_serial, new_serial in zip(old_list, new_list):
                lot = self.env['stock.lot'].search([('name', '=', old_serial)], limit=1)
                if not lot:
                    # Optional: skip or raise error if old serial not found
                    continue

                # Check if the new serial already exists in stock.lot
                existing = self.env['stock.lot'].search([('name', '=', new_serial),('product_id', '=', rec.product_id.id), ('company_id', '=', self.env.company.id)], limit=1)
                if existing:
                    raise ValidationError(f"Serial {new_serial} already exists in the system!")

                lot.name = new_serial

            rec.state = 'applied'