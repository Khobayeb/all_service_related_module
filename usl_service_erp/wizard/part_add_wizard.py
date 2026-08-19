from collections import defaultdict
import logging
from odoo import api, fields, models,_
from odoo.exceptions import ValidationError, UserError
# from odoo.tools.populate import compute
from datetime import date
from datetime import datetime
_logger = logging.getLogger(__name__)

STATUS_SEQUENCE = {
    'pending': 1,
    'progress': 2,
    'diagnosis_complete': 3,
    'repair_progress': 4,
    'complete': 5,
    'forwarded': 6,
    'cancel': 7,
}
class AddPartWizard(models.Model):
    _name = "add.part"

    name = fields.Char()
    # symptom_id=fields.Many2one('symptoms.type',string="Symptom",related="diagnosis_line_id.symptoms")
    symptom_id = fields.Many2one('symptoms.type',string="Symptom",domain="[('id','in',default_symptoms_ids)]")
    default_symptoms_ids = fields.Many2many('symptoms.type', compute="_set_symptoms")
    part_id = fields.Many2one('product.product',string="Part")
    default_part_ids = fields.Many2many('product.product',string="Part")
    # compute = "_get_part_domain"

    stock_availability = fields.Integer(string="Available Stock", store=True)
    defective_sno = fields.Char(string="Defective CT/Serial")
    new_serial = fields.Char(string="New IMEI/Serial", store=True)
    quantity = fields.Integer(string="Required Requisition Qty")
    is_chat_created = fields.Boolean(string="Is Chat Created")
    unit_price = fields.Float(
        string="Unit Price",
        store=True
    )
    tax = fields.Many2many('account.tax','part_tax_rel','line_id', 'tax_id',string='Taxes',related='part_id.taxes_id',domain=[('type_tax_use', '=', 'sale')],store=True, readonly=False)
    total_price = fields.Monetary(string="Total Price",compute="_set_total_price")
    diagnosis_id = fields.Many2one('diagnosis.repair')
    diagnosis_line_id = fields.Many2one('diagnosis.repair.lines')
    company_id = fields.Many2one('res.company', default=lambda self:self.env.company.id)
    currency_id = fields.Many2one('res.currency')
    # , default = lambda self: self._get_default_stock_type()
    stock_type = fields.Selection([('warranty','Warranty'),('none','Non-Warranty')],string="Stock Type",required=1 )
    show_reset_stock = fields.Boolean(string='Show Reset Stock', compute='_compute_show_reset_stock')
    hide_reset_stock= fields.Boolean(string='Hide Reset Stock', compute='_compute_show_reset_stock')
    show_view_stock = fields.Boolean(compute="_compute_show_view_stock")
    show_purchase_query = fields.Boolean(compute="_compute_show_purchase_query")
    request_qty = fields.Float(string="Request Requisition Qty")
    total_consume_qty = fields.Float(string="Consumption Qty",default=1)
    lot_id = fields.Many2many('stock.lot',domain="[('id','in',default_lot)]" ,string="Consume Lot")
    default_lot = fields.Many2many('stock.lot', compute="set_lot", string="Default Lots")
    part_type = fields.Selection([('serial', 'By Unique Serial Number'), ('none', 'No Tracking')], related="part_id.tracking")
    show_add_to_consumption = fields.Boolean(compute="_compute_show_add_to_consumption")
    line_consume_qty = fields.Float()
    recent_stock_availability = fields.Float(compute="_set_recent_stock_availability",string="Recent Available Stock")

    actual_consumed_qty=fields.Float(compute="_set_actual_consume_qty")
    consume_qty = fields.Float(string='Consume Qty')
    is_equal_consume = fields.Boolean('is consumed', compute='_compute_is_equal_consume')
    is_agree_customer = fields.Boolean('Is Agree Customer', compute='_compute_is_agree_customer')

    is_show_action_button = fields.Boolean('Is Show All Button', compute='_compute_is_show_action_button', default=False)
    receive_picking_id = fields.Many2one('stock.picking', string='Receive Reference')
    is_receive_picking = fields.Boolean()
    pq_state = fields.Selection([('draft', 'Draft'), ('confirmed', 'Confirmed'), ('cancel', 'Canceled')], store=True, string="PQ State")
    st_state = fields.Selection([('draft', 'Draft'),('approval', 'Waiting For Approval'), ('approved', 'Approved'), ('cancel', 'Canceled')], default='draft', store=True, string="ST State")
    warehouse_location = fields.Many2one('stock.location','Location', domain="[('id','in',warehouse_location_ids)]")
    warehouse_location_ids = fields.Many2many('stock.location','location',compute='_compute_stock_location_dr', store=True)
    # show_claim_query = fields.Boolean(compute="_compute_show_purchase_query")
    own_branch_stock = fields.Float('Own CSC Stock', compute="_compute_own_branch_stock")
    all_branch_stock = fields.Float('All CSC Stock', compute="_compute_all_branch_stock")
    part_num = fields.Many2one('product.part_number', related='part_id.part_number_id', string='Part Number')
    pricelist_id = fields.Many2one(
        'product.pricelist', string='Pricelist', check_company=True, store=True,  # store=False is also fine, but compute needs to see it
        domain="['|', ('company_id', '=', False), ('company_id', '=', company_id)]",
    )
    diagnosis_complete = fields.Boolean(
        string="Diagnosis Complete",
        related='diagnosis_id.is_diagnosis_complete',
        readonly=True
    )

    @api.onchange('part_id', 'pricelist_id', 'total_consume_qty')
    def _onchange_set_unit_price_from_pricelist(self):
        for rec in self:
            if not rec.part_id:
                rec.unit_price = 0.0
                continue

            # 1. Use the selected pricelist if available
            if rec.pricelist_id:
                # Quantity in product's default UoM
                quantity = rec.total_consume_qty or 1.0
                # Use today's date for validity checks
                date = fields.Date.today()
                # Compute price – returns amount in pricelist's currency
                price = rec.pricelist_id._get_product_price(
                    rec.part_id,
                    quantity,
                    uom=rec.part_id.uom_id,
                    date=date,
                    # currency=rec.currency_id   # optional, but the method already handles conversion
                )
                rec.unit_price = price
            else:
                # Fallback to normal sale price
                price_dict = rec.part_id._price_compute(price_type='list_price')
                rec.unit_price = price_dict.get(rec.part_id.id, 0.0)

            # 2. You may also want to set the currency_id for monetary fields
            if rec.pricelist_id:
                rec.currency_id = rec.pricelist_id.currency_id
            else:
                rec.currency_id = rec.company_id.currency_id

    # @api.onchange('partner_id')
    # def select_price_list(self):
    #     price_list_id = self.env['product.pricelist'].search([('name', '=ilike', '%Default%')])
    #     self.pricelist_id = price_list_id.id

    @api.depends('part_id', 'stock_type', 'diagnosis_id.branch_location_id')
    def _compute_own_branch_stock(self):
        for rec in self:
            # Initialize with 0 as default
            rec.own_branch_stock = 0.0

            # Skip if no part or diagnosis
            if not rec.part_id or not rec.diagnosis_id or not rec.diagnosis_id.branch_location_id:
                continue

            warehouses = self.env['stock.warehouse']
            get_branch = rec.diagnosis_id.branch_location_id

            if rec.stock_type == 'warranty':
                warehouses = self.env['stock.warehouse'].sudo().search([
                    ('is_warranty_warehouse', '=', True),
                    ('is_returnable_warehouse', '=', False),
                    ('branch_id', '=', get_branch.id)
                ])
            elif rec.stock_type == 'none':
                warehouses = self.env['stock.warehouse'].sudo().search([('branch_id', '=', get_branch.id),('is_returnable_warehouse', '=', False),('is_warranty_warehouse', '=', False)])

            # Skip if no warehouses found
            if not warehouses:
                continue

            location_ids = warehouses.lot_stock_id.ids

            # Search for stock quant records only in these locations
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', rec.part_id.id),
                ('location_id', 'in', location_ids),
                # ('quantity', '>', 0)
            ])

            # Calculate available quantity
            total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
            rec.own_branch_stock = total_available_qty

    @api.depends('part_id', 'stock_type')
    def _compute_all_branch_stock(self):
        for rec in self:
            # Initialize with 0 as default
            rec.all_branch_stock = 0.0

            # Skip if no part
            if not rec.part_id:
                continue

            warehouses = self.env['stock.warehouse']
            get_branch = rec.diagnosis_id.branch_location_id if rec.diagnosis_id else False

            if rec.stock_type == 'warranty':
                warehouses = self.env['stock.warehouse'].sudo().search([
                    ('is_warranty_warehouse', '=', True),
                    ('is_returnable_warehouse', '=', False)
                ])
            elif rec.stock_type == 'none':
                warehouses = self.env['stock.warehouse'].sudo().search([
                    ('is_returnable_warehouse', '=', False),
                    ('is_warranty_warehouse', '=', False)
                ])

            # Skip if no warehouses found
            if not warehouses:
                continue

            location_ids = warehouses.lot_stock_id.ids

            # Search for stock quant records only in these locations
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', rec.part_id.id),
                ('location_id', 'in', location_ids),
                # ('quantity', '>', 0)
            ])

            # Calculate available quantity
            total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
            rec.all_branch_stock = total_available_qty

    # @api.depends('symptom_id','part_id','diagnosis_id.diagnosis_repair_lines_ids.is_replacement_service')
    # def _get_part_domain(self):
    #     # Check if we have a parent diagnosis line
    #     for rec in self:
    #         if rec.diagnosis_id and rec.diagnosis_id.diagnosis_repair_lines_ids.is_replacement_service:
    #             # When is_replacement_service is True, don't filter by is_spare_part
    #             rec.default_part_ids = rec.diagnosis_id.item.ids
    #         else:
    #             # When is_replacement_service is False or not set, filter by is_spare_part
    #             rec.default_part_ids = self.env['product.product'].search([('is_spare_part', '=', True)]).ids

    @api.depends('stock_type')
    def _compute_stock_location_dr(self):
        for rec in self:
            # ✅ Always fetch fresh user record
            user = self.env['res.users'].browse(self.env.uid)
            allowed_warehouses = user.allowed_warehouse_ids

            # if not allowed_warehouses:
            #     raise UserError(_("No allowed warehouses found for this user."))

            if rec.stock_type == 'warranty':
                warehouse_list_ids = allowed_warehouses.filtered(
                    lambda w: w.is_warranty_warehouse and w.is_engineering_warehouse and not w.is_returnable_warehouse and w.branch_id.id == rec.diagnosis_id.branch_location_id.id
                )
            elif rec.stock_type == 'none':
                warehouse_list_ids = allowed_warehouses.filtered(
                    lambda w: not w.is_warranty_warehouse
                              and not w.is_returnable_warehouse
                              and not w.is_non_saleable_warehouse
                              and w.is_engineering_warehouse
                              and w.branch_id.id == rec.diagnosis_id.branch_location_id.id
                )
            else:
                warehouse_list_ids = allowed_warehouses

            # if not warehouse_list_ids:
            #     raise UserError(_("This Department has no Engineer Warehouse. Please contact Administration."))

            # ✅ Assign all stock locations
            rec.warehouse_location_ids = [(6, 0, warehouse_list_ids.mapped('lot_stock_id').ids)]

    # @api.depends('stock_type')
    # def _compute_stock_location_dr(self):
    #     for rec in self:
    #         if rec.stock_type == 'warranty':
    #             warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True),('is_engineering_warehouse', '=', True), ('operating_unit_id', '=', rec.diagnosis_id.department_id.id),('branch_id', '=', rec.diagnosis_id.branch_location_id.id)])
    #
    #             if warehouses:
    #                 rec.warehouse_location = warehouses[0].lot_stock_id
    #             else:
    #                 raise UserError("This Department has no Engineer Warehouse. Please Setup for further operation or contact with Administration")
    #
    #
    #         elif rec.stock_type == 'none':
    #             warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', False),('is_engineering_warehouse', '=', True),('is_returnable_warehouse', '=', False),('branch_id', '=', rec.diagnosis_id.branch_location_id.id),
    #                 ('is_non_saleable_warehouse', '=', False),('operating_unit_id', '=', rec.diagnosis_id.department_id.id)])
    #             # Get first valid location if exists
    #             if warehouses:
    #                 rec.warehouse_location = warehouses[0].lot_stock_id
    #             else:
    #                 raise UserError("This Department has no Engineer Warehouse. Please Setup for further operation or contact with Administration")

    @api.onchange('stock_type')
    def onchange_stock_type(self):
        for rec in self:
            if rec.stock_type and rec.stock_type == 'warranty' and not rec.st_state and rec.diagnosis_id.warranty.is_warranty == False:
                rec.st_state = 'draft'
            if rec.stock_type and rec.stock_type == 'none' and not rec.st_state and rec.diagnosis_id.warranty.is_warranty == True:
                rec.st_state = 'draft'

    @api.model
    def _get_default_stock_type(self):
        diagnosis_id = self._context.get('default_diagnosis_id')
        if diagnosis_id:
            diagnosis = self.env['diagnosis.repair'].browse(diagnosis_id)
            if diagnosis.warranty and diagnosis.warranty.is_warranty == False:
                return 'none'
        return 'none'

    # @api.onchange('diagnosis_id')
    # def _onchange_diagnosis_id(self):
    #     if self.diagnosis_id and self.diagnosis_id.warranty and self.diagnosis_id.warranty.name == 'Non-Warranty':
    #         self.stock_type = 'none'
    #     else:
    #         self.stock_type = 'warranty'


    default_product_ids = fields.Many2many('product.product', string='Default Product',compute='_compute_allowed_products')

    @api.depends('symptom_id','stock_type')
    def _compute_allowed_products(self):
        self._cr.execute("""  SELECT DISTINCT product_template_id FROM product_tag_product_template_rel""")
        tagged_templates = {row[0] for row in self._cr.fetchall()}
        products = self.env['product.product'].search([('product_tmpl_id', 'in', list(tagged_templates))])
        for record in self:
            record.default_product_ids = products

    def _compute_is_show_action_button(self):
        for rec in self:
            # if self.env['warranty.status'].search([('name','=ilike', 'Warranty')],limit=1).id == rec.diagnosis_id.warranty.id:
            #     if not rec.diagnosis_id.is_st_action_approved_show and not rec.diagnosis_id.is_st_action_approval_show:
            #         rec.is_show_action_button = True
            # else:
            repair_status = self.env['repair.status'].search([ ('repair_status', '=ilike', 'Under Repair%'),
                ('transection_type', '=', self.env['transection.type'].search([('name', '=ilike', 'Under Repair%')]).id)])
            if rec.diagnosis_id.repair_status_id == repair_status and not rec.diagnosis_id.is_st_action_approved_show and not rec.diagnosis_id.is_st_action_approval_show:
                rec.is_show_action_button = True
            else:
                rec.is_show_action_button = False


    @api.depends('consume_qty')
    def _compute_is_equal_consume(self):
        for rec in self:
            if rec.consume_qty == rec.total_consume_qty:
                rec.is_equal_consume = True
            else:
                rec.is_equal_consume = False


    @api.depends('company_id')
    def _set_actual_consume_qty(self):
        for rec in self:
            rec.actual_consumed_qty=0
            get_consumed_lines=rec.diagnosis_id.consume_item_ids.filtered(lambda x:x.part_line_id==rec and x.consumed_status=='consumed')
            # get_unconsumed_lines=rec.diagnosis_id.unconsume_item_ids.filtered(lambda x:x.part_line_id==rec.part_line_id and x.consumed_status=='unconsumed')
            if get_consumed_lines:
                rec.actual_consumed_qty=sum(get_consumed_lines.mapped('consume_quantity'))


    @api.onchange('total_consume_qty','recent_stock_availability')
    def set_required_requisition_qty(self):
        for rec in self:
            if rec.recent_stock_availability>rec.total_consume_qty:
                rec.quantity=0
            else:
                rec.quantity=abs(rec.recent_stock_availability-rec.total_consume_qty)
            if rec.request_qty>rec.total_consume_qty:
                raise ValidationError("Total consumption quantity can't be less then requisition requested quantity")

    @api.depends('quantity','symptom_id','part_id','stock_type')
    def _compute_show_view_stock(self):
        for rec in self:
            if rec.stock_type and rec.stock_type == 'warranty' and not rec.st_state:
                rec.st_state = 'draft'
            rec.show_view_stock = False
            stock_lines, total_quantity = rec._compute_stock_lines_dr(rec.part_id, rec.diagnosis_id, rec.stock_type,rec.warehouse_location)
            if stock_lines and rec.recent_stock_availability < rec.total_consume_qty and rec.quantity-(rec.request_qty+rec.actual_consumed_qty)>0 and (total_quantity+rec.stock_availability)>=rec.total_consume_qty:
                rec.show_view_stock = True
                rec.show_add_to_consumption = False

    @api.depends('quantity', 'symptom_id', 'part_id', 'stock_type')
    def _compute_show_purchase_query(self):
        for rec in self:
            rec.show_purchase_query=False
            stock_lines,total_quantity=rec._compute_stock_lines_dr(rec.part_id,rec.diagnosis_id,rec.stock_type,rec.warehouse_location)
            if not rec.receive_picking_id:
                if not stock_lines and total_quantity<rec.total_consume_qty and rec.stock_availability!=rec.total_consume_qty and rec.request_qty<rec.total_consume_qty:
                    if rec.stock_availability<rec.total_consume_qty:
                        rec.show_purchase_query=True
                    else:
                        rec.show_purchase_query = False
                elif stock_lines and total_quantity<rec.total_consume_qty and rec.stock_availability!=rec.total_consume_qty and rec.request_qty<rec.total_consume_qty and not rec.show_view_stock:
                    rec.show_purchase_query = True
            else:
                rec.show_purchase_query = False
            # New Added
            if rec.diagnosis_id.is_st_action_approved_show or rec.diagnosis_id.is_st_action_approval_show and rec.diagnosis_id.warranty.is_warranty == False:
                if any(line.stock_type =='warranty' and line.st_state !='approved' for line in rec.diagnosis_id.add_part_line):
                    rec.show_purchase_query = False
            # if rec.diagnosis_id.warranty.is_warranty == True:
            #     if not stock_lines and total_quantity < rec.total_consume_qty and rec.stock_availability != rec.total_consume_qty and rec.request_qty < rec.total_consume_qty:
            #         if rec.stock_availability < rec.total_consume_qty:
            #             rec.show_claim_query = True
            #         else:
            #             rec.show_claim_query = False
            #     elif stock_lines and total_quantity < rec.total_consume_qty and rec.stock_availability != rec.total_consume_qty and rec.request_qty < rec.total_consume_qty and not rec.show_view_stock:
            #         rec.show_claim_query = True
            #     else:
            #         rec.show_claim_query = False


    @api.depends('quantity', 'symptom_id', 'part_id', 'stock_type')
    def _compute_show_add_to_consumption(self):
        for rec in self:
            rec.show_add_to_consumption = False
            # if rec.quantity == 0 and rec.actual_consumed_qty == 0:
            #     rec.show_add_to_consumption = True
            if rec.stock_availability>=(rec.quantity-rec.request_qty) and not rec.receive_picking_id:
                rec.show_add_to_consumption = True
                rec._set_recent_stock_availability()

            if not rec.stock_availability >= rec.total_consume_qty:
                rec.show_add_to_consumption = False

            if rec.receive_picking_id:
                if rec.receive_picking_id.state != 'done':
                    rec.show_add_to_consumption = False
                    rec.is_receive_picking = False
                else:
                    rec.show_add_to_consumption = True
                    rec.is_receive_picking = True

    def _compute_stock_lines_dr(self, product, diagnosis_id, stock_type,warehouse_location):
        stock_lines = []
        warehouses=self.env['stock.warehouse']
        if stock_type == 'warranty':
            # Find all warehouses
            warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', True),('id','!=',warehouse_location.id)])
            # warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.is_engineering_warehouse==True and x.branch_id.id == self.diagnosis_id.branch_location_id.id)
        if stock_type == 'none':
            # Find all warehouses with is_returnable_warehouse set to True
            warehouses = self.env['stock.warehouse'].search([('is_warranty_warehouse', '=', False), ('is_returnable_warehouse', '=', False),
                 ('is_non_saleable_warehouse', '=', False),('id','!=', warehouse_location.id)])
            # warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_engineering_warehouse==True and x.is_returnable_warehouse==False and x.is_non_saleable_warehouse==False and x.branch_id.id == self.diagnosis_id.branch_location_id.id)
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

        total_quantity = 0
        for loc_id, quantity in quantity_by_location.items():
            if quantity > 0:
                stock_lines.append({
                    'location_id': loc_id,
                    'quantity': quantity,
                    'product_id': product.id,
                })
                total_quantity+=quantity

        return stock_lines,total_quantity

    # @api.onchange('symptom_id','part_id')
    # def check_duplicate_line(self):
    #     for rec in self:
    #         data = rec.diagnosis_id.add_part_line[:-1].filtered(
    #             lambda x: x.symptom_id.id == rec.symptom_id.id and x.part_id.id==rec.part_id.id and x.symptom_id and x.part_id)
    #         if len(data) > 1:
    #             raise ValidationError(_("You can't add same part under same symptom"))
    # @api.onchange('symptom_id')
    # def check_customer_agree_or_not(self):
    #     for rec in self:
    #         data=rec.diagnosis_id.diagnosis_repair_lines_ids.filtered(lambda x:x.symptoms.id==rec.symptom_id.id and x.customer_confirmation=='confirmed' and x.diagnosis_status=='progress')
    #         if not data:
    #             raise ValidationError(_("For adding part need to agree by customer and diagnosis status need to be in progress state"))

    @api.depends('company_id')
    def _set_symptoms(self):
        for rec in self:
            if self.env.user.has_group('usl_service_erp.group_service_manager'):
                self.default_symptoms_ids=rec.diagnosis_id.diagnosis_repair_lines_ids.symptoms.ids
            elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
                self.default_symptoms_ids=rec.diagnosis_id.diagnosis_repair_lines_ids.filtered(lambda x:x.engineer==self.env.user.id).symptoms.ids
            else:
                self.default_symptoms_ids=[]

    @api.onchange('symptom_id')
    def set_symptoms_in_onchange(self):
        for rec in self:
            if rec.symptom_id:
                allowed_sequences = [
                    STATUS_SEQUENCE['progress'],
                    STATUS_SEQUENCE['diagnosis_complete'],
                    STATUS_SEQUENCE['repair_progress'],
                ]
                get_diagnosis_line = self.diagnosis_id.diagnosis_repair_lines_ids.filtered(
                    lambda x: x.symptoms.id == rec.symptom_id.id and STATUS_SEQUENCE[x.diagnosis_status]
                              in allowed_sequences)
                if not get_diagnosis_line:
                    raise ValidationError(_(f"Adding necessary part is not allowed while complete Diagnosis stage for symptom: {rec.symptom_id.symptom}"))
                else:
                    if get_diagnosis_line:
                        for line in get_diagnosis_line:
                            if not line.is_part_required:
                                raise ValidationError(_(f"Part is not required for symptom: {rec.symptom_id.symptom}"))
            if self.env.user.has_group('usl_service_erp.group_service_manager'):
                rec.default_symptoms_ids = rec.diagnosis_id.diagnosis_repair_lines_ids.symptoms.ids
            elif self.env.user.has_group('usl_service_erp.group_service_engineer'):
                rec.default_symptoms_ids = rec.diagnosis_id.diagnosis_repair_lines_ids.filtered(
                    lambda x: x.engineer.id == self.env.user.id).symptoms.ids
            else:
                rec.default_symptoms_ids = []

    @api.depends('diagnosis_id.stock_request_item_ids','part_id')
    def _compute_show_reset_stock(self):
        for record in self:
            record.hide_reset_stock=False
            record.show_reset_stock = False
            # if (record.diagnosis_id.stock_request_item_ids.filtered(lambda r: r.product_id.id == record.part_id.id  and r.part_line_id.id==record.id) or record.diagnosis_id.received_stock_request_item_ids.filtered(
            #             lambda r: r.product_id.id == record.part_id.id and r.part_line_id.id == record.id) )  and record.quantity-record.request_qty==0:
            #     record.show_reset_stock = True

            if record.quantity-record.request_qty==0 and record.diagnosis_id.stock_request_item_ids.filtered(
                         lambda r: r.product_id.id == record.part_id.id and r.part_line_id.id == record.id) and record.quantity==sum(record.diagnosis_id.stock_request_item_ids.filtered(
                         lambda r: r.product_id.id == record.part_id.id and r.part_line_id.id == record.id).mapped('demand_qty')):
                record.show_reset_stock = True


            # elif record.diagnosis_id.pending_stock_request_item_ids.filtered(
            #             lambda r: r.product_id.id == record.part_id.id and r.part_line_id.id == record.id) or record.diagnosis_id.received_stock_request_item_ids.filtered(
            #             lambda r: r.product_id.id == record.part_id.id and r.part_line_id.id == record.id):
            #         record.show_reset_stock = True
            #         record.hide_reset_stock = True

            # else:


    @api.depends('quantity','unit_price','total_consume_qty')
    def _set_total_price(self):
        for rec in self:
            base_amount = rec.total_consume_qty*rec.unit_price
            # Calculate tax amount
            tax_amount = 0.0
            for tax in rec.tax:
                if tax.amount_type == 'percent':
                    tax_amount += base_amount * (tax.amount / 100)
            rec.total_price = base_amount + tax_amount

    # @api.onchange('add_part_line')
    # def _onchange_add_part_line(self):
    #     for rec in self:
    #         log_data = self.env['service.transaction.log'].sudo().search(
    #             [('diagnosis_id', '=', rec.id)], limit=1
    #         )
    #         if log_data:
    #             # Get parts with consume_qty == 0
    #             pending_lines = rec.add_part_line.filtered(lambda l: l.consume_qty == 0)
    #             product_ids = pending_lines.mapped('part_id').ids
    #             product_names = ', '.join(pending_lines.mapped('part_id.product_tmpl_id.name'))
    #             log_data.pending_parts = product_ids
    #             log_data.pending_parts_name = product_names

    @api.model
    def create(self, vals_list):
        records = super(AddPartWizard, self).create(vals_list)

        for rec in records:
            if rec.diagnosis_id:
                log_data = self.env['service.transaction.log'].sudo().search(
                    [('diagnosis_id', '=', rec.diagnosis_id.id),('service_type','=',rec.diagnosis_id.order_id.service_type.id)], limit=1
                )
                if log_data:
                    pending_lines = rec.diagnosis_id.add_part_line.filtered(lambda l: l.consume_qty == 0)
                    product_ids = pending_lines.mapped('part_id').ids
                    product_names = ', '.join(pending_lines.mapped('part_id.product_tmpl_id.name'))

                    log_data.pending_parts = product_ids
                    log_data.pending_parts_name = product_names

        return records

    def unlink(self):
        # Store related diagnosis_ids before deletion
        diagnosis_ids = self.mapped('diagnosis_id')

        # Perform the actual deletion
        res = super(AddPartWizard, self).unlink()

        # After deleting, update each related log
        for diagnosis in diagnosis_ids:
            log_data = self.env['service.transaction.log'].sudo().search(
                [('diagnosis_id', '=', diagnosis.id),('service_type','=',diagnosis.order_id.service_type.id)], limit=1
            )
            if log_data:
                remaining_lines = diagnosis.add_part_line.filtered(lambda l: l.consume_qty == 0)

                product_ids = remaining_lines.mapped('part_id').ids
                product_names = ', '.join(remaining_lines.mapped('part_id.product_tmpl_id.name'))

                # Update the log
                log_data.pending_parts = product_ids
                log_data.pending_parts_name = product_names

        return res


    @api.onchange('part_id')
    def set_sale_price(self):
        for rec in self:
            diagnosis=rec.diagnosis_id
            if rec.diagnosis_id.ids:
                log_data = self.env['service.transaction.log'].sudo().search(
                    [('diagnosis_id', '=', diagnosis.ids[0]),('service_type','=',diagnosis.order_id.service_type.ids[0])], limit=1
                )
                if log_data:
                    other_lines = rec.diagnosis_id.add_part_line.filtered(
                        lambda l: l.id != rec.id and l.consume_qty == 0
                    )

                    product_ids = other_lines.mapped('part_id').ids
                    product_names = other_lines.mapped('part_id.product_tmpl_id.name')

                    if rec.part_id:
                        product_ids.append(rec.part_id.id)
                        product_names.append(rec.part_id.product_tmpl_id.name)

                    log_data.pending_parts = product_ids
                    log_data.pending_parts_name = ', '.join(product_names)
        for rec in self:
            # rec.diagnosis_id=rec.diagnosis_line_id.diagnosis_repair.id
            rec.unit_price=rec.part_id.with_context(force_company=rec.company_id.id).sudo().list_price


    @api.onchange('stock_type','part_id','warehouse_location','recent_stock_availability','diagnosis_id.consume_item_ids','diagnosis_id.unconsume_item_ids')
    def set_available_qty(self):
        for rec in self:
            warehouses=self.env['stock.warehouse']
            if rec.stock_type=='warranty':
                warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.is_engineering_warehouse==True and x.branch_id.id == self.diagnosis_id.branch_location_id.id)
            if rec.stock_type =='none':
                warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_engineering_warehouse==True and x.is_returnable_warehouse==False and x.is_non_saleable_warehouse==False and x.branch_id.id == self.diagnosis_id.branch_location_id.id)
            # location_ids = warehouses.lot_stock_id.ids
            location_ids = rec.warehouse_location.id
            # Search for stock quant records only in these locations
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', rec.part_id.id),
                ('location_id', '=', location_ids),
                ('quantity', '>', 0)
            ])

            # Calculate available quantity
            total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
            rec.stock_availability = total_available_qty

    def action_reset_product_stock(self):
        self.ensure_one()
        request_line = self.diagnosis_id.stock_request_item_ids.filtered(lambda r: r.product_id == self.part_id and r.part_line_id.id==self.id)
        if request_line:
            request_line.unlink()
            # self.show_reset_stock = False
            if not self.diagnosis_id.stock_request_item_ids:
                self.diagnosis_id.write({
                    'stock_request_item_ids': [(5, 0, 0)],
                })
                self.request_qty=0

    def action_view_product_stock(self):
        for rec in self:
            # if rec.stock_type == 'warranty':
            #     get_warranty_warehouses = self.env['stock.warehouse'].sudo().search(
            #         [('is_warranty_warehouse', '=', True),('is_engineering_warehouse','=',True),('branch_id', '=',rec.diagnosis_id.branch_location_id.id)])
            #     get_user_allowed_warehouse = []
            #
            #     for warranty_warehouse in get_warranty_warehouses:
            #         if warranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
            #             get_user_allowed_warehouse.append(warranty_warehouse.id)
            #
            # if rec.stock_type == 'none':
            #     get_non_warranty_warehouses = self.env['stock.warehouse'].sudo().search(
            #         [('is_warranty_warehouse', '=', False),('is_engineering_warehouse','=',True),('branch_id', '=',rec.diagnosis_id.branch_location_id.id),
            #          ('is_non_saleable_warehouse', '=', False), ('is_returnable_warehouse', '=', False)])
            #     get_user_allowed_warehouse = []
            #     for nonwarranty_warehouse in get_non_warranty_warehouses:
            #         if nonwarranty_warehouse.id in self.env.user.allowed_warehouse_ids.ids:
            #             get_user_allowed_warehouse.append(nonwarranty_warehouse.id)
            # get_location=[]
            # if get_user_allowed_warehouse:
            #     get_location=self.env['stock.warehouse'].sudo().search([('id','in',get_user_allowed_warehouse)]).lot_stock_id.ids
            get_location = [rec.warehouse_location.id]
        # self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Product Stock by Location',
            'view_mode': 'form',
            'res_model': 'product.stock.report.wizard',
            'target': 'new',
            'context': {
                'default_product_id': self.part_id.id,
                'default_required_qty': self.quantity-self.request_qty,
                'default_diagnosis_id': self.diagnosis_id.id,
                'default_stock_type':self.stock_type,
                'default_part_line_id': self.id,
                'default_delivery_location': None,
                'default_show_eng_warehouse_location': True,
                'default_engineer_location_domain': [(6, 0, get_location)],
            }
        }
    def action_price_query_chat(self):
        # Create a price.query.chat for this purchase requisition
        for rec in self:
            if self.is_chat_created:
                raise ValidationError(_("Already Exist"))
            self.is_chat_created = True
            get_purchase_requisition = self.env['usl.purchase.requisition'].sudo().search(
                [('part_line_id', '=', rec.id)], limit=1)
            chat_vals = {
                'pq_no': get_purchase_requisition.id if get_purchase_requisition else 0,
                'created_by': self.env.uid,
                'date_time': fields.Datetime.now(),
                'state': 'open',
                'diagnosis_repair_id': rec.diagnosis_id.id,
                'product_id': rec.part_id.id,
            }
            price_query_chat = self.env['price.query.chat'].create(chat_vals)
            chat_line_vals = {
                'chat_id': price_query_chat.id,
                'sender_id': self.env.uid,
                'create_date': fields.Datetime.now(),
                'content': f"I need the product {self.part_id.name}, Quantity: {self.total_consume_qty}",
            }
            price_query_chat_lines = self.env['price.query.chat.message'].create(chat_line_vals)
            log_data = self.env['service.transaction.log'].sudo().search([
                ('service_order_id', '=', self.diagnosis_id.order_id.id),('service_type','=',self.diagnosis_id.order_id.service_type.id)
            ])
            for log in log_data:
                # log.parts_query_no = ", ".join(self.)
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if log.parts_query_date_time:
                    log.parts_query_date_time += f" | {current_time}"
                else:
                    log.parts_query_date_time = current_time

    def action_view_purchase_query(self):
        for rec in self:
            get_purchase_requisition = self.env['usl.purchase.requisition'].sudo().search(
                [('part_line_id', '=', rec.id)], limit=1)
            stock_line, total_quantity = rec._compute_stock_lines_dr(rec.part_id, rec.diagnosis_id, rec.stock_type,rec.warehouse_location)
            prepare_purchase_line = {
                'product_id': rec.part_id.id,
                'product_qty': rec.quantity,
                'part_no_id': rec.part_id.part_number_id.id,
                'brand_id': rec.part_id.brand_id.id,
                'model_id': rec.part_id.product_model_id.id,
                # 'image':rec.part_id.image_1920
            }
            view = self.env.ref('usl_service_erp.view_purchase_requisition_operations')
            self.pq_state = 'draft'
            return {
                'type': 'ir.actions.act_window',
                'name': 'Product Price Query',
                'view_mode': 'form',
                'res_model': 'usl.purchase.requisition',
                'views': [(view.id, 'form')],
                'view_id': view.id,
                'res_id': get_purchase_requisition.id,
                'target': 'new',
                'context': {
                    'default_part_line_id': rec.id,
                    'default_service_order_id': rec.diagnosis_id.order_id.id,
                    'default_operating_unit_id': rec.diagnosis_id.department_id.id,
                    'default_purchase_line_ids': [(0, 0, prepare_purchase_line)],
                    'default_stock_type': rec.stock_type,
                }
            }

    # def action_view_claim_query(self):
    #     for rec in self:
    #         get_claim = self.env['parts.claim.order'].sudo().search([('part_line_id', '=', rec.id)], limit=1)
    #         prepare_claim_order_line = {
    #             'product_id': rec.part_id.id,
    #             'brand_id': rec.part_id.brand_id.id,
    #             'origin': rec.diagnosis_id.order_id.order_no,
    #             'quantity': rec.quantity,
    #             'branch_id': rec.diagnosis_id.branch_location_id.id,
    #             'serial_no': rec.defective_sno,
    #             'unit_price': rec.unit_price,
    #             'purchase_taxes': rec.tax.id,
    #         }
    #         view = self.env.ref('usl_service_erp.view_parts_claim_order_wizard_form')
    #         self.pq_state = 'draft'
    #         return {
    #             'type': 'ir.actions.act_window',
    #             'name': 'Claim Order',
    #             'view_mode': 'form',
    #             'res_model': 'parts.claim.order',
    #             'views': [(view.id, 'form')],
    #             'view_id': view.id,
    #             'res_id': get_claim.id,
    #             'target': 'new',
    #             'context': {
    #                 'default_part_line_id': rec.id,
    #                 'default_is_parts_claim': True,
    #                 'default_service_order_id': rec.diagnosis_id.order_id.id,
    #                 'default_branch_id': rec.diagnosis_id.branch_location_id.id,
    #                 'default_brand_id': [(6, 0, [rec.part_id.brand_id.id])],
    #                 'default_departments': rec.diagnosis_id.department_id.id,
    #                 'default_claim_order_line_ids': [(0, 0, prepare_claim_order_line)],
    #             }
    #         }

    # def action_view_purchase_query(self):
    #     for rec in self:
    #         get_purchase_requisition=self.env['usl.purchase.requisition'].sudo().search([('part_line_id','=',rec.id)],limit=1)
    #         stock_line,total_quantity=rec._compute_stock_lines_dr(rec.part_id,rec.diagnosis_id,rec.stock_type)
    #         prepare_purchase_line={
    #             'product_id':rec.part_id.id,
    #             'product_qty':rec.quantity,
    #             'part_no_id': rec.part_id.part_number_id.id,
    #             'brand_id': rec.part_id.brand_id.id,
    #             'model_id':rec.part_id.product_model_id.id,
    #             # 'image':rec
    #         }
    #         view = self.env.ref('usl_service_erp.view_purchase_requisition_operations')
    #         return {
    #             'type': 'ir.actions.act_window',
    #             'name': 'Product Price Query',
    #             'view_mode': 'form',
    #             'res_model': 'usl.purchase.requisition',
    #             'views': [(view.id, 'form')],
    #             'view_id': view.id,
    #             'res_id':get_purchase_requisition.id,
    #             'target': 'new',
    #             'context': {
    #                 'default_part_line_id': rec.id,
    #                 'default_service_order_id': rec.diagnosis_id.order_id.id,
    #                 'default_operating_unit_id':rec.diagnosis_id.department_id.id,
    #                 'default_purchase_line_ids':[(0,0,prepare_purchase_line)],
    #                 'default_stock_type': rec.stock_type,
    #             }
    #         }

    def create_price_query_chat(self):
        # Create the price query chat record
        chat_vals = {
            'name': 'Chat-' + fields.Datetime.now().strftime("%Y%m%d%H%M%S"),
            'add_part_ids': self.id,
        }
        chat_record = self.env['price.query.chat'].create(chat_vals)

        # Return an action to open the created chat record in a popup
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'price.query.chat',
            'view_mode': 'form',
            'res_id': chat_record.id,
            'target': 'new',  # This opens the form in a popup (modal)
        }

    @api.onchange('lot_id')
    def _check_quantity_satisfied(self):
        for rec in self:
            if rec.part_type == 'serial' and len(rec.lot_id) > rec.total_consume_qty :
                raise ValidationError(_("Consumption quantity and lot quantity not matched"))



    @api.depends('part_id', 'stock_type','warehouse_location','diagnosis_id.unconsume_item_ids','diagnosis_id.consume_item_ids')
    def _set_recent_stock_availability(self):
        for rec in self:
            warehouses=self.env['stock.warehouse']
            get_branch=rec.diagnosis_id.branch_location_id
            if rec.stock_type=='warranty':
                warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==True and x.branch_id.id ==get_branch.id)
            if rec.stock_type =='none':
                warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x:x.is_warranty_warehouse==False and x.is_returnable_warehouse==False)
            location_ids = rec.warehouse_location.id #warehouses.lot_stock_id.ids
            # Search for stock quant records only in these locations
            quants = self.env['stock.quant'].sudo().search([
                ('product_id', '=', rec.part_id.id),
                ('location_id', '=', location_ids),
                ('quantity', '>', 0)
            ])

            # Calculate available quantity
            total_available_qty = sum(quant.quantity - quant.reserved_quantity for quant in quants)
            rec.stock_availability = total_available_qty
            rec.recent_stock_availability = total_available_qty
            if rec.recent_stock_availability>rec.total_consume_qty:
                rec.quantity=0
            if rec.recent_stock_availability<rec.total_consume_qty:
                rec.quantity=rec.total_consume_qty-rec.recent_stock_availability


    @api.depends('part_id','warehouse_location','stock_type')
    def set_lot(self):
        for rec in self:
            # rec.default_allocated_lot = None
            if rec.part_id.tracking == 'serial':
                warehouses = self.env['stock.warehouse']
                get_branch = rec.diagnosis_id.branch_location_id
                if rec.stock_type == 'warranty':
                    warehouses = self.env.user.allowed_warehouse_ids.filtered(
                        lambda x: x.is_warranty_warehouse == True and x.branch_id.id == get_branch.id and x.is_engineering_warehouse==True)
                if rec.stock_type == 'none':
                    warehouses = self.env.user.allowed_warehouse_ids.filtered(
                        lambda x: x.is_warranty_warehouse == False and x.is_returnable_warehouse == False and x.is_engineering_warehouse ==True
                                  and x.is_non_saleable_warehouse == False and x.branch_id.id == get_branch.id)
                location_id = rec.warehouse_location.id
                # if len(warehouses) > 1:
                #     location_id = warehouses[0].lot_stock_id.id
                # else:
                #     location_id = warehouses.lot_stock_id.id

                already_added_in_line = rec.diagnosis_id.consume_item_ids.manual_consume_lot.ids
                get_stock_lot = self.env['stock.quant'].sudo().search(
                    [('location_id', '=', location_id), ('product_id', '=', rec.part_id.id),
                     ('reserved_quantity', '=', 0)]).lot_id
                rec.default_lot = get_stock_lot.ids
            else:
                rec.default_lot = None

    def action_direct_consumption(self):
        for rec in self:
            exist_unconsumed_id = self.env['so.item.consumption'].search([('part_line_id', '=', rec.id), ('consumed_status', '=', 'unconsumed')])
            exist_unconsumed_id.consumed_status = 'reconsumed'
            rec.action_create_consumption()
            rec.line_consume_qty=rec.total_consume_qty
            rec.consume_qty = rec.total_consume_qty
            exist_item_consumption_id = self.env['so.item.consumption'].search([('part_line_id', '=', rec.id)])
            if exist_item_consumption_id:
                rec.stock_availability = (rec.stock_availability - rec.consume_qty)
        return True

    def action_create_consumption(self):
        for rec in self:
            location_groups = defaultdict(list)
            requisition_model = self.env['stock.picking']
            get_branch = rec.diagnosis_id.branch_location_id
            # =========================================================
            # 1️⃣ Determine Warehouse Based on Stock Type
            # =========================================================
            if rec.stock_type == 'warranty':
                # warehouses = self.env.user.allowed_warehouse_ids.filtered(
                #     lambda x: (x.is_warranty_warehouse == True and x.is_engineering_warehouse == True) and x.branch_id.id == get_branch.id
                # )
                warehouses = rec.warehouse_location
            elif rec.stock_type == 'none':
                # warehouses = self.env.user.allowed_warehouse_ids.filtered(
                #     lambda x: x.is_warranty_warehouse == False and x.is_returnable_warehouse == False and x.is_non_saleable_warehouse == False and x.is_engineering_warehouse==True and x.branch_id.id ==get_branch.id
                # )
                warehouses = rec.warehouse_location
            else:
                raise ValidationError(_("No valid warehouse found for the selected stock type and Branch."))

            # =========================================================
            # 2️⃣ Validate warehouse and get location
            # =========================================================
            # if not warehouses:
            #     raise ValidationError(_("No valid warehouse found for the selected stock type and Branch."))

            # location = warehouses.id
            # if not location:
            #     raise ValidationError(_("The selected warehouse has no stock location assigned."))

            location_id = warehouses.id

            # =========================================================
            # 3️⃣ Check total available stock
            # =========================================================
            total_stock = sum(self.env['stock.quant'].search([
                ('product_id', '=', rec.part_id.id),
                ('location_id', '=', location_id)
            ]).mapped('quantity'))
            _logger.info(f"Available stock for {rec.part_id.display_name}: {total_stock}")

            # =========================================================
            # 4️⃣ Validate stock and prepare consumption items
            # =========================================================
            if rec.recent_stock_availability < rec.total_consume_qty:
                raise ValidationError(_("Currently part is not available to consume."))

            # location_dest_id = 5  # You may make this dynamic later
            location_key = (location_id, 5)
            location_groups[location_key].append(rec)

            # =========================================================
            # 5️⃣ Process each location group
            # =========================================================
            for (location_id, location_dest_id), items in location_groups.items():
                move_lines = []
                consumption_records = self.env['so.item.consumption']

                for item in items:
                    transferred_serial_lot = ""
                    allocated_lots = self.env['stock.lot']
                    unit_price = 0.0

                    # Determine stock type name for searching
                    stock_type_name = 'Warranty' if item.stock_type == 'warranty' else 'Non-Warranty'
                    # Search for cost price line
                    cost_price_line = self.env['stock.type.cost.price'].sudo().search([
                        ('product_product_id', '=', item.part_id.id),
                        ('stock_type_id.name', '=', stock_type_name),], limit=1)

                    if cost_price_line:
                        unit_price = cost_price_line.cost_price
                    else:
                        # Fallback to product's standard price if no cost price line found
                        unit_price = 0

                    # ========== SERIAL TRACKING ==========
                    if item.part_id.tracking == 'serial':
                        for lot in item.lot_id:
                            transferred_serial_lot += f"\n{lot.name}" if transferred_serial_lot else lot.name
                            allocated_lots += lot
                        is_replacement = rec.diagnosis_id.diagnosis_repair_lines_ids.filtered(
                            lambda l: l.is_replacement_service
                        )
                        consumption = self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.diagnosis_id.order_id.id,
                            'diagnosis_id': rec.diagnosis_id.id,
                            'location_id': location_id,
                            'branch_id': self.env.user.branch_id.id,
                            'part_line_id': item.id,
                            'product_id': item.part_id.id,
                            'new_serial': item.lot_id.name if is_replacement else False,
                            'previous_serial': rec.diagnosis_id.imei_no,
                            'consume_quantity': item.total_consume_qty,
                            'consumed_status': 'consumed',
                            'allocated_lot': allocated_lots.ids,
                            'stock_type': item.stock_type,
                            'unit_price': unit_price,
                        })

                    # ========== NON-SERIAL ==========
                    else:
                        consumption = self.env['so.item.consumption'].sudo().create({
                            'so_id': rec.diagnosis_id.order_id.id,
                            'diagnosis_id': rec.diagnosis_id.id,
                            'location_id': location_id,
                            'branch_id': self.env.user.branch_id.id,
                            'part_line_id': item.id,
                            'product_id': item.part_id.id,
                            'consume_quantity': item.total_consume_qty,
                            'consumed_status': 'consumed',
                            'stock_type': item.stock_type,
                            'unit_price': unit_price,
                        })

                    consumption_records += consumption

                    # ========== STOCK MOVE LINE ==========
                    move_lines.append((0, 0, {
                        'product_id': item.part_id.id,
                        'description_picking': item.part_id.product_tmpl_id.name,
                        'name': item.part_id.product_tmpl_id.name,
                        'product_uom': item.part_id.product_tmpl_id.uom_id.id,
                        'product_uom_qty': item.total_consume_qty,
                        'location_id': location_id,
                        'location_dest_id': location_dest_id,
                        'partner_id': self.env.user.partner_id.id,
                        'ref': item.part_id.name,
                        'operating_unit_id': rec.diagnosis_id.department_id.id,
                        'transferred_serial_field_for_delivery': transferred_serial_lot,
                    }))

                # =========================================================
                # 6️⃣ Create Stock Picking (Consumption)
                # =========================================================
                picking_type = self.env['stock.picking.type'].sudo().search([
                    ('warehouse_id', '=',
                     self.env['stock.warehouse'].sudo().search([('lot_stock_id', '=', location_id)], limit=1).id),
                    ('code', '=', 'outgoing')
                ], limit=1)

                consumption_picking = requisition_model.create({
                    'partner_id': self.env.user.partner_id.id,
                    'branch_id': self.env.user.branch_id.id,
                    'location_id': location_id,
                    'location_dest_id': location_dest_id,
                    'picking_type_id': picking_type.id,
                    'move_ids_without_package': move_lines,
                    'is_so_consumption_delivery': True,
                    'stock_type_id': self.env['stock.type.config'].sudo().search([
                        ('name', '=', 'Warranty' if rec.stock_type == 'warranty' else 'Non-Warranty')
                    ], limit=1).id,
                    'operating_unit_id': rec.diagnosis_id.department_id.id,
                    'origin': rec.diagnosis_id.name,
                    'is_nonwarranty_so_to_warranty_part': True if (
                            rec.diagnosis_id.warranty.id in self.env['warranty.status'].sudo().search(
                        [('name', '=ilike', 'Non-Warranty%')]).ids
                            and rec.stock_type == 'warranty'
                    ) else False,
                })

                # Link consumption record to picking
                for line in consumption_records:
                    line.consumed_picking_id = consumption_picking.id

                # =========================================================
                # 7️⃣ Confirm and Assign Picking
                # =========================================================
                consumption_picking.action_confirm()
                consumption_picking.action_assign()

                for stock_move in consumption_picking.move_ids_without_package:
                    if stock_move.product_id.tracking == 'serial':
                        stock_move.clear_all_line()
                        stock_move.onchange_transferred_serial_field_for_delivery()

                for move_line in consumption_picking.move_ids_without_package.move_line_ids:
                    move_line.picking_id = consumption_picking.id

                # =========================================================
                # 8️⃣ Update States Based on Warranty Logic
                # =========================================================
                if consumption_picking.is_nonwarranty_so_to_warranty_part:
                    # consumption_records.consumed_status = 'in_approval'
                    # consumption_picking.state = 'submitted_for_approval'
                    consumption_records.consumed_status = 'consumed'
                    consumption_picking.state = 'assigned'
                else:
                    consumption_records.consumed_status = 'consumed'
                    consumption_picking.state = 'assigned'

        return True

    # def action_create_consumption(self):
    #     for rec in self:
    #         location_groups = defaultdict(list)
    #         requisition_model = self.env['stock.picking']
    #         warehouses = self.env['stock.warehouse']
    #         get_ou = rec.diagnosis_id.department_id
    #         get_branch = rec.diagnosis_id.department_id
    #         if rec.stock_type == 'warranty':
    #             warehouses = self.env.user.allowed_warehouse_ids.filtered(
    #                 lambda x: x.is_warranty_warehouse == True and x.operating_unit_id == get_ou and x.is_engineering_warehouse==True and x.branch_id ==get_branch)
    #         if rec.stock_type == 'none':
    #             warehouses = self.env.user.allowed_warehouse_ids.filtered(lambda x: x.is_warranty_warehouse == False and x.is_returnable_warehouse == False and x.is_non_saleable_warehouse == False and x.operating_unit_id == get_ou and x.is_engineering_warehouse==True and x.branch_id ==get_branch)
    #         # location_id = warehouses.lot_stock_id.id
    #         for lot in warehouses.lot_stock_id:
    #             location_id = lot.id
    #         total_stock = sum(self.env['stock.quant'].search([
    #             ('product_id', '=', rec.part_id.id),
    #             ('location_id', '=', location_id)
    #         ]).mapped('quantity'))
    #
    #         for item in rec:
    #             # if item.demand_qty - item.return_qty > 0:
    #             if rec.recent_stock_availability>=rec.total_consume_qty:
    #                 location_key = (location_id, 5)
    #                 location_groups[location_key].append(item)
    #             else:
    #                 raise ValidationError(_("Currently part is not available to consume"))
    #         for (location_id, location_dest_id), items in location_groups.items():
    #             move_lines = []
    #             for item in items:
    #                 stock_move_lines = []
    #                 consumption_data = self.env['so.item.consumption']
    #                 transferred_serial_lot = ""
    #                 if item.part_id.tracking == 'serial':
    #                     for lot in item.lot_id:
    #                         if transferred_serial_lot != '':
    #                             transferred_serial_lot += '\n' + lot.name
    #                         else:
    #                             transferred_serial_lot = lot.name
    #
    #
    #
    #                 if item.part_id.tracking == 'none':
    #                     consumption_data += self.env['so.item.consumption'].sudo().create({
    #                         'so_id': rec.diagnosis_id.order_id.id,
    #                         'diagnosis_id': rec.diagnosis_id.id,
    #                         'location_id': location_id,
    #                         'branch_id': self.env.user.branch_id.id,
    #                         'part_line_id': item.id,
    #                         'product_id': item.part_id.id,
    #                         'consume_quantity': item.total_consume_qty,
    #                         'consumed_status': 'consumed',
    #                         'stock_type': item.stock_type
    #
    #                     })
    #
    #                 if item.part_id.tracking == 'serial':
    #                     allocated_lots = self.env['stock.lot']
    #                     for lot in item.lot_id:
    #                         # stock_move_lines.append((0, 0, {
    #                         #     'product_id': item.product_id.id,
    #                         #     'product_uom_id': item.product_id.product_tmpl_id.uom_id.id,
    #                         #     'qty_done': 1,
    #                         #     'location_id': item.location_dest_id,
    #                         #     'location_dest_id': 5,
    #                         #     'lot_id': lot.id,
    #                         #     'lot_name': lot.name
    #                         # }))
    #                         allocated_lots += lot
    #                     consumption_data += self.env['so.item.consumption'].sudo().create({
    #                         'so_id': rec.diagnosis_id.order_id.id,
    #                         'diagnosis_id': rec.diagnosis_id.id,
    #                         'location_id': location_id,
    #                         'branch_id': self.env.user.branch_id.id,
    #                         'part_line_id': item.id,
    #                         'product_id': item.part_id.id,
    #                         'consume_quantity': item.total_consume_qty,
    #                         'consumed_status': 'consumed',
    #                         'allocated_lot': allocated_lots.ids,
    #                         'stock_type': item.stock_type
    #                     })
    #
    #                 move_lines.append((0, 0, {
    #                     'product_id': item.part_id.id,
    #                     'description_picking': item.part_id.product_tmpl_id.name,
    #                     'name': item.part_id.product_tmpl_id.name,
    #                     'product_uom': item.part_id.product_tmpl_id.uom_id.id,
    #                     'product_uom_qty': item.total_consume_qty,
    #                     'location_id': location_id,
    #                     'location_dest_id': location_dest_id,
    #                     'partner_id': self.env.user.partner_id.id,
    #                     'ref': item.part_id.name,
    #                     'operating_unit_id': rec.diagnosis_id.department_id.id,
    #                     'transferred_serial_field_for_delivery': transferred_serial_lot,
    #                 }))
    #             consumption = requisition_model.create({
    #                 'partner_id': self.env.user.partner_id.id,
    #                 'branch_id': self.env.user.branch_id.id,
    #                 'location_id': location_id,
    #                 'location_dest_id': location_dest_id,
    #                 'picking_type_id': self.env['stock.picking.type'].sudo().search([('warehouse_id','=',self.env['stock.warehouse'].sudo().search([('lot_stock_id','=',location_id)],limit=1).id),('code','=','outgoing')],limit=1).id,
    #                 'move_ids_without_package': move_lines,
    #                 'is_so_consumption_delivery': True,
    #                 'stock_type_id': self.env['stock.type.config'].sudo().search([('name', '=', 'Warranty')],
    #                                                                              limit=1).id if item.stock_type == 'warranty' else
    #                 self.env['stock.type.config'].sudo().search([('name', '=', 'Non-Warranty')], limit=1).id,
    #                 'operating_unit_id': rec.diagnosis_id.department_id.id,
    #                 'origin': rec.diagnosis_id.name,
    #                 'is_nonwarranty_so_to_warranty_part': True if (
    #                         rec.diagnosis_id.warranty.id in self.env['warranty.status'].sudo().search(
    #                     [('name', '=ilike', 'Non-Warranty%')]).ids and rec.stock_type == 'warranty') else False,
    #
    #             })
    #
    #
    #             for line in consumption_data:
    #                 line.consumed_picking_id = consumption.id
    #
    #             consumption.action_assign()
    #             consumption.action_confirm()
    #             # consumption.state='assigned'
    #             # consumption.action_set_quantities_to_reservation()
    #
    #             for stock_move in consumption.move_ids_without_package:
    #                 if stock_move.product_id.tracking == 'serial':
    #                     stock_move.clear_all_line()
    #                     stock_move.onchange_transferred_serial_field_for_delivery()
    #             for line in consumption.move_ids_without_package.move_line_ids:
    #                 line.picking_id = consumption.id
    #
    #             if consumption.is_nonwarranty_so_to_warranty_part:
    #                 consumption_data.consumed_status = 'in_approval'
    #                 consumption.state = 'submitted_for_approval'
    #             else:
    #                 consumption_data.consumed_status = 'consumed'
    #                 consumption.state = 'assigned'
    #
    #     return True

    def action_receive_product(self):
        for rec in self:
            if rec.receive_picking_id.partner_id.id == self.env.user.partner_id.id:
                if rec.receive_picking_id.state != 'done':
                    rec.receive_picking_id.button_validate()
                qty = rec.receive_picking_id.move_ids.quantity
                lot_ids = rec.receive_picking_id.move_ids.lot_ids.ids
                # order_id = self.env['purchase.order'].search([('part_line_id', '=', rec.id)])
                order_id = self.env['competitive.statement.line'].search([('diagnosis_repair_id', '=', rec.diagnosis_id.id),('product_id','=',rec.part_id.id),('approve_button','=',True)])
                total_price = order_id.sales_price
                tax_ids = order_id.total_tax_sales
                if rec.part_id.tracking != 'serial':
                    rec.write({
                        'stock_availability': qty,
                        'unit_price': total_price,
                        'tax': [(6, 0, tax_ids.ids)],
                    })
                else:
                    is_replacement = rec.diagnosis_id.diagnosis_repair_lines_ids.filtered(
                        lambda l: l.is_replacement_service
                    )

                    rec.write({
                        'lot_id': lot_ids,
                        'new_serial': rec.receive_picking_id.move_ids.lot_ids.name if is_replacement else False,
                        'stock_availability': len(lot_ids),
                        'unit_price': total_price,
                        'tax': [(6, 0, tax_ids.ids)],
                    })
                repair_status = self.env['repair.status'].search([('repair_status', '=ilike', 'Under Repair%'),
                                                                  ('transection_type', '=',
                                                                   self.env['transection.type'].search(
                                                                       [('name', '=ilike', 'Under Repair%')]).id)])
                rec.diagnosis_id.repair_status_id = repair_status.id
            else:
                raise ValidationError(f"Only {rec.receive_picking_id.partner_id.name} can receive his own item.")
            # log_data = self.env['service.transaction.log'].sudo().search(
            #     [('diagnosis_id', '=', rec.diagnosis_id.id),
            #      ('service_type', '=', rec.diagnosis_id.order_id.service_type.id)], limit=1
            # )
            # for log in log_data:
            #     # log.parts_query_no = ", ".join(self.)
            #     current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            #     if log.parts_query_date_time:
            #         log.parts_query_date_time += f" | {current_time}"
            #     else:
            #         log.parts_query_date_time = current_time

    def unlink(self):
        for rec in self:
            if any(line.diagnosis_status == 'complete'
                   for line in rec.diagnosis_id.diagnosis_repair_lines_ids):
                raise UserError(_("You cannot delete a necessary part item after the repair is complete."))
        return super().unlink()
