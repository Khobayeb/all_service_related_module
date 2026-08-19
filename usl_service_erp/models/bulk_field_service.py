import re
import xmlrpc.client
import logging
from odoo import api, fields, models, _, tools
from datetime import date, datetime
from .diagnosis_repair import DiagnosisRepair, DiagnosisRepairLines
from odoo.exceptions import ValidationError, UserError
from dateutil.relativedelta import relativedelta

_logger = logging.getLogger(__name__)


class BulkFieldService(models.Model):
    _name = 'bulk.field.service'
    _description = 'Bulk Field Service Model'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    _order = 'name DESC'




    name = fields.Char(string='Name', copy=False, readonly=True, default=lambda self: _('New'))
    remarks = fields.Char('Remarks')
    retailer_id = fields.Many2one('res.partner',string='Dealer/Retail', required=True, tracking=True, check_company=True)

    imei_no = fields.Text(string='IMEI/Serial Numbers', tracking=True)
    order_date = fields.Date(string='Order Date', default=date.today(),tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Cancelled'),
    ], default='draft', string="Status", readonly=True, tracking=True)
    service_order_ids = fields.One2many('field.service', 'bulk_order_id', string='Service Order')
    service_order_remarks_ids = fields.One2many('field.service', 'bulk_order_id', string='Order Remarks')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company.id)
    is_advance_payment = fields.Boolean(string='Is Advance Payment', default=False)
    branch_id = fields.Many2one(
        'res.branch',
        string='Branch',
        default=lambda self: self.env.user.branch_id.id
    )
    pay_count = fields.Integer(string='Pay Count', readonly=True, compute='_get_pay_count')

    def _update_advance_payment_status(self):
        """Update the advance payment status based on IMEI warranty status"""
        self.ensure_one()
        self.is_advance_payment = False
        if self.imei_no and isinstance(self.imei_no, str):
            pattern = r'[`=~!@#$%^&*()+\[\]{};\'\\:"|<,./<>?\n ]'
            imei_data = [data.strip() for data in re.split(pattern, str(self.imei_no)) if data.strip()]
            # Remove duplicates while preserving order
            seen = set()
            imei_data = [x for x in imei_data if not (x in seen or seen.add(x))]
            
            if imei_data:
                imei_ids = self.env['field.service.data'].search([('serial_no', 'in', imei_data)])
                for imei in imei_ids:
                    if imei.warranty_status and imei.warranty_status.is_warranty == True:
                        self.is_advance_payment = True
                        break

    @api.onchange('imei_no')
    def _onchange_advance_payment(self):
        self.is_advance_payment = False
        if self.imei_no and isinstance(self.imei_no, str):
            pattern = r'[`=~!@#$%^&*()+\[\]{};\'\\:"|<,./<>?\n ]'
            imei_data = [data.strip() for data in re.split(pattern, str(self.imei_no)) if data.strip()]
            # Remove duplicates while preserving order
            seen = set()
            imei_data = [x for x in imei_data if not (x in seen or seen.add(x))]
            
            if imei_data:
                imei_ids = self.env['field.service.data'].search([('serial_no', 'in', imei_data)])
                for imei in imei_ids:
                    if imei.warranty_status and imei.warranty_status.is_warranty == True:
                        self.is_advance_payment = True
                        break


    @api.depends('service_order_ids')
    def _get_pay_count(self):
        self.pay_count = self.env['batch.payment'].search_count([('bulk_service_order_id', '=', self.id)])

    """Ensure product & dependencies exist in current Odoo"""
    def _get_or_create_product(self, pdata):
        """Ensure product & dependencies exist in current Odoo"""
        Product = self.env['product.product']

        # Try finding product by name
        product = Product.search([('external_id', '=', pdata['id']), ('name', '=', pdata['name'])], limit=1)
        if product:
            return product

        """Handle [id, name] or None from XML-RPC"""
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

    """Fetch IMEI data from external Odoo via XML-RPC"""
    def _fetch_imei_data_from_external(self, imei):
        """Fetch IMEI data from external Odoo via XML-RPC"""
        result = {
            'product_id': False,
            'p_date': False,
            'invoice': False,
            'warranty_status': False,
            'customer_id': False,
            'product_category': False,
            'warranty_status': False,
        }

        lot = self.env['stock.lot'].search([('name', '=', imei)], limit=1)
        config = self.env['xmlrpc.config'].search([], limit=1)
        if not config:
            _logger.error("No XML-RPC config found for Odoo 13 connection.")
            return result
        uid, models = config._get_client()
        if not uid or not models:
            return result

        # Search serial in external Odoo
        lot_ids = models.execute_kw(
            config.db_name, uid, config.password,
            'stock.production.lot', 'search',
            [[('name', '=', imei)]],
            {'limit': 1}
        )
        if lot:
            result['product_id'] = lot.product_id.id
            result['product_category'] = lot.product_id.categ_id.id
            result['product_model_id'] = lot.product_id.product_model_id.id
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
                        result['p_date'] = selling_date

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
                            result['invoice'] = account_move_data.get('name')
                    else:
                        raise ValidationError(('POP date not found'))


            except Exception as e:
                _logger.error("Error fetching selling date from external picking: %s", str(e))
            if result['p_date'] and result['product_id']:
                purchase_date = result['p_date']
                warranty_months = lot.product_id.warranty

                # warranty expiry date
                expiry_date = purchase_date + relativedelta(months=warranty_months)

                # today
                today = fields.Date.today()

                # check if warranty is valid
                if today <= expiry_date:
                    warranty = self.env['warranty.status'].search([('is_warranty', '=', True)], limit=1)
                    result['warranty_status'] = warranty.id
                else:
                    no_warranty = self.env['warranty.status'].search([('is_warranty', '=', False)], limit=1)
                    result['warranty_status'] = no_warranty.id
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

                result['product_id'] = product.id
                result['product_category'] = product.categ_id.id
                result['product_model_id'] = product.product_model_id.id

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
                            result['p_date'] = selling_date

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
                                result['invoice'] = account_move_data.get('name')
                        else:
                            raise ValidationError(('POP date not found'))


                except Exception as e:
                    _logger.error("Error fetching selling date from external picking: %s", str(e))

                if result['p_date'] and result['product_id']:
                    purchase_date = result['p_date']
                    warranty_months = product.warranty

                    # warranty expiry date
                    expiry_date = purchase_date + relativedelta(months=warranty_months)

                    # today
                    today = fields.Date.today()

                    # check if warranty is valid
                    if today <= expiry_date:
                        warranty = self.env['warranty.status'].search([('is_warranty', '=', True)], limit=1)
                        result['warranty_status'] = warranty.id
                    else:
                        no_warranty = self.env['warranty.status'].search([('is_warranty', '=', False)], limit=1)
                        result['warranty_status'] = no_warranty.id
        return result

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
                
                # exist_so = self.env['field.service'].search([('imei_no','=', data.serial_no)])
                # if exist_so:
                #     raise ValidationError("The given '{}' IMEI number already used".format(data.serial_no))
                else:
                    vals.append((0,0,{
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
                        'service_type_is_courier': False,
                        'is_sms': True
                    }))
            
            # Process missing IMEI records - fetch from external or create with IMEI only
            for missing_imei in missing_imei_ids:
                if missing_imei in existing_imeis:
                    continue  # Skip if already exists in current bulk
                # exist_so = self.env['field.service'].search([('imei_no','=', missing_imei)])
                # if exist_so:
                #     raise ValidationError("The given '{}' IMEI number already used".format(missing_imei))
                else:
                    data = self._fetch_imei_data_from_external(missing_imei)
                    vals.append((0,0,{
                        'retail': self.retailer_id.id,
                        'imei_no': missing_imei,
                        'product_id': data['product_id'],
                        # 'product_category': data['product_category'],
                        # 'product_model_id': data['product_model_id'],
                        'p_date': data['p_date'],
                        'invoice': data['invoice'],
                        'warranty_status': data['warranty_status'],
                        'customer_id': data['customer_id'],
                        'service_type_is_courier': False,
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


    # @api.model
    # def create(self, vals):
    #     if vals.get('name', ('New')) == ('New'):
    #         x = datetime.now()
    #         s = str(x.year)[2:] + str(x.month) + str(x.day)
    #         s1 = str(self.env['ir.sequence'].next_by_code('bulk.service.order') or _('New'))
    #         s2 = s1[:3] + s + s1[2:]
    #         vals['name'] = s2
    #
    #     return super(BulkFieldService, self).create(vals)
        # for res in results:
        #     pass

    @api.model
    def create(self, vals):
        if vals.get('name', ('New')) == ('New'):
            x = datetime.now()
            s = str(x.year)[2:] + str(x.month) + str(x.day)
            s1 = str(self.env['ir.sequence'].next_by_code('bulk.service.order') or _('New'))
            s2 = s1[:3] + s + s1[3:]
            vals['name'] = s2
        symptom_ids = []
        reason_ids = []
        imei_ids = False
        if 'service_order_ids' in vals and 'imei_no' in vals:
            pattern = r'[`=~!@#$%^&*()+\[\]{};\'\\:"|<,./<>?\n ]'
            imei_data = [data.strip() for data in re.split(pattern, str(vals['imei_no'])) if data.strip()]
            # Remove duplicates while preserving order
            seen = set()
            imei_data = [x for x in imei_data if not (x in seen or seen.add(x))]
            if imei_data:
                imei_ids = self.env['field.service.data'].search([('serial_no', 'in', imei_data)])
            # Create a mapping of IMEI to service order data
            imei_mapping = {}
            processed_imeis = set()
            for imei in imei_ids or []:
                if imei.serial_no not in processed_imeis:
                    imei_mapping[imei.serial_no] = imei
                    processed_imeis.add(imei.serial_no)
            
            for res in vals['service_order_ids']:
                if res[0] == 0:  # New record
                    service_order_data = res[2]
                    imei_no = service_order_data.get('imei_no')
                    imei = imei_mapping.get(imei_no)
                    if not imei:
                        continue
                    if 'retail' not in service_order_data:
                        service_order_data['retail'] = vals.get('retailer_id')
                    if 'imei_no' not in service_order_data:
                        service_order_data['imei_no'] = imei.serial_no
                    if 'product_id' not in service_order_data:
                        service_order_data['product_id'] = imei.product_id.id
                    if 'warranty_status' not in service_order_data:
                        service_order_data['warranty_status'] = imei.warranty_status.id
                    if 'customer_id' not in service_order_data:
                        service_order_data['customer_id'] = imei.customer_id.id
                    if 'invoice' not in service_order_data:
                        service_order_data['invoice'] = imei.invoice
                    if 'p_date' not in service_order_data:
                        service_order_data['p_date'] = imei.p_date
                    service_order_data['warranty_expiry_date_p'] = imei.warranty_expiry_date_p
                    service_order_data['warranty_expiry_date_l'] = imei.warranty_expiry_date_l
                    service_order_data['is_bulk_service_order'] = True
                    if 'remarks_b' in service_order_data and service_order_data.get('remarks_b'):
                        service_order_data['remark'] = tools.plaintext2html(service_order_data.get('remarks_b'))
                    if 'customer_remarks_b' in service_order_data and service_order_data.get('customer_remarks_b'):
                        service_order_data['customer_remark'] = tools.plaintext2html(service_order_data.get('customer_remarks_b'))
                    if 'symptoms' in service_order_data and service_order_data.get('symptoms'):
                        symptoms_data = service_order_data.get('symptoms')
                        if isinstance(symptoms_data, list) and len(symptoms_data) > 0 and len(symptoms_data[0]) > 2:
                            symptom_ids = self.env['symptoms.type'].search([('id', 'in', symptoms_data[0][2])])
                        else:
                            symptom_ids = []
                    if 'reason' in service_order_data and service_order_data.get('reason'):
                        reason_data = service_order_data.get('reason')
                        if isinstance(reason_data, list) and len(reason_data) > 0 and len(reason_data[0]) > 2:
                            reason_ids = self.env['reasons.type'].search([('id', 'in', reason_data[0][2])])
                        else:
                            reason_ids = []

        record = super(BulkFieldService, self).create(vals)
        line_ids = []
        for rec in record.service_order_ids:
            if not rec.symptoms_lines_ids and symptom_ids and reason_ids and len(symptom_ids) == len(reason_ids):
                for sym, rsn in zip(symptom_ids, reason_ids):
                    symptoms_line_id = self.env['symptoms.lines'].create({
                        'symptoms': sym.id,
                        'reason': rsn.id,
                        'order_id': rec.id
                    })
                    line_ids.append(symptoms_line_id.id)
            if line_ids:
                for id in line_ids:
                    rec.write({'symptoms_lines_ids': [(4, id)]})
            line_ids = []
        
        # Update advance payment status
        if record.imei_no:
            record._update_advance_payment_status()
        
        return record

    def write(self, vals):
        print('***')
        symptom_ids = []
        reason_ids = []
        line_ids = []
        imei_ids = False
        
        # Let Odoo handle the One2many creation naturally
        res = super(BulkFieldService, self).write(vals)


        if 'service_order_ids' in vals:
            processed_records = set()
            for rec in vals['service_order_ids']:
                remarks = False
                customer_remarks = False
                if rec[0] == 1:
                    # Prevent processing the same record multiple times
                    if rec[1] in processed_records:
                        continue
                    processed_records.add(rec[1])
                    for line in self.service_order_ids.browse(rec[1]):
                        if 'remarks_b' in rec[2]:
                            remarks = rec[2].get('remarks_b')
                        if 'customer_remarks_b' in rec[2]:
                            customer_remarks = rec[2].get('customer_remarks_b')
                        if remarks or customer_remarks:
                            update_vals = {}
                            if remarks:
                                update_vals['remark'] = tools.plaintext2html(remarks)
                            if customer_remarks:
                                update_vals['customer_remark'] = tools.plaintext2html(customer_remarks)
                            line.write(update_vals)
                        if not line.symptoms_lines_ids:

                            if 'symptoms' in rec[2] and rec[2].get('symptoms'):
                                symptoms_data = rec[2].get('symptoms')
                                if isinstance(symptoms_data, list) and len(symptoms_data) > 0 and len(symptoms_data[0]) > 2:
                                    symptom_ids = self.env['symptoms.type'].search(
                                        [('id', 'in', symptoms_data[0][2])])
                                else:
                                    symptom_ids = []
                            if 'reason' in rec[2] and rec[2].get('reason'):
                                reason_data = rec[2].get('reason')
                                if isinstance(reason_data, list) and len(reason_data) > 0 and len(reason_data[0]) > 2:
                                    reason_ids = self.env['reasons.type'].search(
                                        [('id', 'in', reason_data[0][2])])
                                else:
                                    reason_ids = []
                            if symptom_ids and reason_ids and len(symptom_ids) == len(reason_ids):
                                for sym, rsn in zip(symptom_ids, reason_ids):
                                    symptoms_line_id = self.env['symptoms.lines'].create({
                                        'symptoms': sym.id,
                                        'reason': rsn.id,
                                        'order_id': line.id
                                    })
                                    line_ids.append(symptoms_line_id.id)
                        if line_ids:
                            for id in line_ids:
                                line.write({'symptoms_lines_ids': [(4, id)]})
                        line_ids = []

        # Update advance payment status if imei_no changed
        if 'imei_no' in vals and self.imei_no:
            self._update_advance_payment_status()
        
        return res


    def action_confirm(self):
        if self.service_order_ids:
            line_ids = []
            for line in self.service_order_ids:
                if not line.departments:
                    raise ValidationError(f"Please select department for '{line.order_no}'")
                if not line.service_type:
                    raise ValidationError(f"Please select service type for '{line.order_no}'")
                if not line.symptoms:
                    raise ValidationError(f"Please add symptoms for '{line.order_no}'")
                if not line.reason:
                    raise ValidationError(f"Please add reason for '{line.order_no}'")
                if not line.remarks_b:
                    raise ValidationError('Before confirming, please add a Remark.')
                # if not line.customer_remarks_b:
                #     raise ValidationError('Before confirming, please add a Customer Remark.')
                if not line.symptoms_lines_ids and line.symptoms and line.reason and len(line.symptoms) == len(line.reason):

                    for symptom, reason in zip(line.symptoms, line.reason):
                        symptoms_line_id = self.env['symptoms.lines'].create({
                            'symptoms': symptom.id,
                            'reason': reason.id,
                            'order_id': line.id
                        })
                        line_ids.append(symptoms_line_id.id)
                    if line_ids:
                        for id in line_ids:
                            line.write({'symptoms_lines_ids': [(4, id)]})
                    line_ids = []

                if line.symptoms_lines_ids:
                    line.action_confirm()
        self.state = 'confirm'


    def action_reset_to_draft(self):
        if self.state != 'draft':
            self.state = 'draft'
            for line in self.service_order_ids:
                if line.state == 'confirm':
                    line.reset_to_draft()


    def action_advance_payment(self):
        context = {
            'default_bulk_so_id': self.id,
            'default_service_order_ids': self.service_order_ids.ids,
            'default_partner_id': self.retailer_id.id,
            'default_branch_id': self.branch_id.id,
            'default_is_bulk_so': True
        }
        return {
            'name': 'Advance Payment',
            'type': 'ir.actions.act_window',
            'res_model': 'advance.payment.wizard',
            'view_mode': 'form',
            'context': context,
            'target': 'new',
            'domain': [],
        }

    def show_payment_history(self):
        payment_id = self.env['batch.payment'].search([('bulk_service_order_id', '=', self.id)])

        return {
            'name': 'Payment History',
            'type': 'ir.actions.act_window',
            'res_model': 'batch.payment',
            'view_mode': 'list,form',
            'context': {
                'create': False,
                'default_payment_type': 'inbound'
            },
            'target': 'current',
            'domain': [('id', 'in', payment_id.ids)],
        }


class InheritFieldService(models.Model):
    _inherit = 'field.service'

    bulk_order_id = fields.Many2one('bulk.field.service', string='Bulk Service Order', ondelete='cascade')
    symptoms = fields.Many2many('symptoms.type', string="Symptoms")
    reason = fields.Many2many("reasons.type", string="Reason")
    bulk_origin_department = fields.Many2one('operating.unit', default=lambda self: self.env.user.default_operating_unit_id.id,required=True, string='bulk Origin Department', tracking=True, )
    remarks_b = fields.Text('Remarks')
    customer_remarks_b = fields.Text('Customer Remarks')
    is_bulk_service_order = fields.Boolean('Is Bulk Service Order', default=False)
    is_void_warranty = fields.Boolean(default=False, string='Is Void Warranty')
    item_id = fields.Many2many('product.product', string='Item', domain="[('is_addons_part', '=', True)]")
    qty = fields.Float(default=1, string='Quantity')
    remarks = fields.Text(string='Remarks')


    @api.onchange('warranty_status')
    def _onchange_warranty_status(self):
        for rec in self:
            if rec.warranty_status.name == 'Void Warranty':
                rec.is_void_warranty = True
            else:
                rec.is_void_warranty = False
