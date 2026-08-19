import re
import xmlrpc.client
import logging
from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class BulkFieldServiceInherit(models.Model):
    _inherit = 'bulk.field.service'

    def _get_or_create_product(self, pdata):
        """Ensure product & dependencies exist in current Odoo"""
        Product = self.env['product.product']

        # Try finding product by name
        product = Product.search([('external_id', '=', pdata['id']), ('name', '=', pdata['name'])], limit=1)
        if product:
            return product

        def get_or_create(model, field_value):
            """Handle [id, name] or None from XML-RPC"""
            if not field_value:
                return False
            name = field_value[1] if isinstance(field_value, (list, tuple)) else field_value
            lower_name = name.lower()
            upper_name = name.upper()
            rec = self.env[model].search([('name', 'in', [name, lower_name, upper_name])], limit=1)
            if rec:
                return rec
            return self.env[model].create({'name': name})

        # categ_id = get_or_create('product.category', pdata['categ_id'])
        uom_id = get_or_create('uom.uom', pdata['uom_id'])
        uom_po_id = get_or_create('uom.uom', pdata['uom_po_id'])
        model_id = get_or_create('product.model', pdata['product_model_id'])
        part_number_id = get_or_create('product.part_number', pdata['part_number_id'])
        group_id = get_or_create('product.group', pdata['group_id'])
        brand_id = get_or_create('product.brand', pdata['brand_id'])
        # hs_code_id = get_or_create('product.hs.code', pdata['product_hs_code_id'])

        # Create product
        return Product.create({
            'name': pdata['name'],
            'list_price': pdata.get('list_price', 0.0),
            'standard_price': pdata.get('standard_price', 0.0),
            'type': 'consu',
            'uom_id': uom_id.id if uom_id else False,
            'uom_po_id': uom_po_id.id if uom_po_id else False,
            'categ_id': 1,
            # categ_id.id if categ_id else False,
            'product_model_id': model_id.id if model_id else False,
            'part_number_id': part_number_id.id if part_number_id else False,
            'group_id': group_id.id if group_id else False,
            'brand_id': brand_id.id if brand_id else False,
            'is_storable': True if pdata['tracking'] else True,
            'tracking': pdata['tracking'],
            'external_id': pdata['id'],
            'warranty': pdata['warranty']
            # 'product_hs_code_id': hs_code_id.id if hs_code_id else False,
            # 'property_valuation': 'manual_periodic',
        })

    @api.onchange('imei_no')
    def _onchange_imei_no(self):
        if not self.imei_no:
            return
        # if not self.retailer_id:
        #     raise ValidationError("Please select a Dealer/Retail before adding IMEI numbers.")
        pattern = r'[`=~!@#$%^&*()+\[\]{};\'\\:"|<,./<>?\n ]'
        imei_data = [data.strip() for data in re.split(pattern, str(self.imei_no)) if data.strip()]
        # Remove duplicates while preserving order
        seen = set()
        imei_data = [x for x in imei_data if not (x in seen or seen.add(x))]
        vals = []
        if imei_data:
            existing_imeis = set(self.service_order_ids.mapped('imei_no'))
            imei_ids = self.env['field.service.data'].search([('serial_no', 'in', imei_data)])
            exist_imei_ids = imei_ids.mapped('serial_no')
            missing_imei_ids = list(set(imei_data) - set(exist_imei_ids))
            # if missing_imei_ids:
            #     raise ValidationError(f"The following IMEI numbers are missing from the provided data: {', '.join(missing_imei_ids)}")
            processed_imeis = set()
            for data in imei_ids:
                if data.serial_no in processed_imeis:
                    continue
                processed_imeis.add(data.serial_no)

                if data.serial_no in existing_imeis:
                    continue  # Skip if already exists in current bulk

                exist_so = self.env['field.service'].search([('imei_no', '=', data.serial_no)])
                if exist_so:
                    raise ValidationError("The given '{}' IMEI number already used".format(data.serial_no))
                else:
                    vals.append((0, 0, {
                        'retail': self.retailer_id.id,
                        'imei_no': data.serial_no,
                        # 'product_id': data.product_id.id,
                        # 'warranty_status': data.warranty_status.id,
                        # 'customer_id': data.customer_id.id,
                        # 'invoice': data.invoice,
                        # 'p_date': data.p_date,
                        # 'warranty_expiry_date_p': data.warranty_expiry_date_p,
                        # 'warranty_expiry_date_l': data.warranty_expiry_date_l,

                        'product_id': data.product_id.id if data.product_id else False,
                        'warranty_status': data.warranty_status.id if data.warranty_status else False,
                        'customer_id': data.customer_id.id if data.customer_id else False,
                        'invoice': data.invoice if data.invoice else False,
                        'p_date': data.p_date if data.p_date else False,
                        'warranty_expiry_date_p': data.warranty_expiry_date_p if data.warranty_expiry_date_p else False,
                        'warranty_expiry_date_l': data.warranty_expiry_date_l if data.warranty_expiry_date_l else False,
                        'is_sms': True
                    }))

            # Process missing IMEI records - fetch from external or create with IMEI only
            for missing_imei in missing_imei_ids:
                if missing_imei in existing_imeis:
                    continue  # Skip if already exists in current bulk
                exist_so = self.env['field.service'].search([('imei_no', '=', missing_imei)])
                if exist_so:
                    raise ValidationError("The given '{}' IMEI number already used".format(missing_imei))
                else:
                    # Fetch data from external Odoo
                    product_id = False
                    p_date = False
                    invoice = False
                    warranty_status = False
                    customer_id = False

                    lot = self.env['stock.lot'].search([('name', '=', missing_imei)], limit=1)
                    config = self.env['xmlrpc.config'].search([], limit=1)
                    if not config:
                        _logger.error("No XML-RPC config found for Odoo 13 connection.")
                    else:
                        uid, models = config._get_client()
                        if uid and models:
                            # Search serial in external Odoo
                            lot_ids = models.execute_kw(
                                config.db_name, uid, config.password,
                                'stock.production.lot', 'search',
                                [[('name', '=', missing_imei)]],
                                {'limit': 1}
                            )
                            if lot:
                                product_id = lot.product_id.id
                                # Fetch selling date from external
                                try:
                                    picking_ids = models.execute_kw(
                                        config.db_name, uid, config.password,
                                        'stock.picking', 'search',
                                        [[
                                            ('move_line_ids.lot_id', 'in', lot_ids),
                                            ('state', '=', 'done'),
                                            ('picking_type_code', '=', 'outgoing')
                                        ]],
                                        {'order': 'date_done desc', 'limit': 1}
                                    )

                                    if picking_ids:
                                        picking_data = models.execute_kw(
                                            config.db_name, uid, config.password,
                                            'stock.picking', 'read',
                                            [picking_ids],
                                            {'fields': ['date_done']}
                                        )[0]

                                        if picking_data.get('date_done'):
                                            selling_date = fields.Datetime.from_string(picking_data['date_done']).date()
                                            p_date = selling_date

                                            # Search account.move
                                            account_move_ids = models.execute_kw(
                                                config.db_name, uid, config.password,
                                                'account.move', 'search',
                                                [[
                                                    ('stock_move_id', '=', picking_ids[0]),
                                                    ('state', '=', 'posted'),
                                                    ('move_type', '=', 'out_invoice')
                                                ]],
                                                {'order': 'invoice_date desc', 'limit': 1}
                                            )
                                            if account_move_ids:
                                                account_move_data = models.execute_kw(
                                                    config.db_name, uid, config.password,
                                                    'account.move', 'read',
                                                    [account_move_ids[0]],
                                                    {'fields': ['name']}
                                                )[0]
                                                invoice = account_move_data.get('name')

                                except Exception as e:
                                    _logger.error("Error fetching selling date from external picking: %s", str(e))
                            else:
                                if lot_ids:
                                    lot_data = models.execute_kw(
                                        config.db_name, uid, config.password,
                                        'stock.production.lot', 'read',
                                        [lot_ids],
                                        {'fields': ['name', 'product_id']}
                                    )[0]

                                    product_id_13 = lot_data['product_id'][0]

                                    # Fetch product details from external
                                    product_data = models.execute_kw(
                                        config.db_name, uid, config.password,
                                        'product.product', 'read',
                                        [[product_id_13]],
                                        {'fields': [
                                            'id', 'name', 'list_price', 'standard_price', 'type',
                                            'uom_id', 'uom_po_id', 'categ_id',
                                            'product_model_id',
                                            'part_number_id',
                                            'group_id',
                                            'brand_id', 'product_hs_code_id', 'tracking',
                                            'warranty'
                                        ]}
                                    )[0]

                                    # Ensure product exists in current Odoo
                                    existing_product = self.env['product.product'].search([('external_id', '=', product_data['id']), ('name', '=', product_data['name'])], limit=1)

                                    if existing_product:
                                        product = existing_product
                                    else:
                                        product = self._get_or_create_product(product_data)

                                    # Create the serial in current Odoo
                                    self.env['stock.lot'].create({
                                        'name': lot_data['name'],
                                        'product_id': product.id,
                                    })

                                    product_id = product.id

                    vals.append((0, 0, {
                        'retail': self.retailer_id.id,
                        'imei_no': missing_imei,
                        'product_id': product_id,
                        'p_date': p_date,
                        'invoice': invoice,
                        'warranty_status': warranty_status,
                        'customer_id': customer_id,
                        'is_sms': True
                    }))

        # Clear existing service orders and set new ones
        # self.service_order_ids = [(5, 0, 0)]  # Clear all
        # Append new service orders to existing ones
        if vals:
            existing_commands = [(4, rec.id) for rec in self.service_order_ids]
            self.service_order_ids = existing_commands + vals

        # Clear the IMEI input field after processing
        self.imei_no = ''

        # Update advance payment status
        self._update_advance_payment_status()