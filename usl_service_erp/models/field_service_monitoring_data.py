from datetime import datetime

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _, tools
from odoo.exceptions import ValidationError, UserError


class FieldServiceMonitoringData(models.Model):
    _name = 'field.service.monitoring.data'
    _description = "Field Service Monitoring Data"
    _rec_name = 'so_number'

    so_number = fields.Many2one('field.service', string='So Number')
    pre_so_number=fields.Many2one('field.service', string='So Number')
    # monitoring_data_id = fields.Many2one('field.service.monitoring.data', string="Monitoring Data")
    imei_no = fields.Char(string="IMEI Number")
    new_imei_no = fields.Char(string="New IMEI Number")
    customer = fields.Many2one('res.partner', string="Customer")
    customer_email = fields.Many2one('res.partner', string="Customer Email")
    email = fields.Char(string="Customer Email")
    retailer = fields.Many2one('res.partner', string="Dealer")
    receive_from = fields.Many2one('res.partner', string="Receive From")
    mobile = fields.Char(string="Mobile")
    so_date = fields.Datetime(string='Create Date')
    # brand = fields.Many2one('field.service.department', string="Brand")
    brand = fields.Many2one('operating.unit', string="Brand")
    product = fields.Many2one('product.product', string="Product")
    cost_center = fields.Many2one('res.branch', string="CSC")
    warranty_status = fields.Many2one('warranty.status', string="Warranty Status")
    service_order_date = fields.Datetime(string="Service Order Date")
    so_created_by = fields.Many2one("res.users", string="Created By")
    service_type = fields.Many2one("service.type", string="Service Type")
    repair_status = fields.Many2one("repair.status", string="Repair Status")
    item_receive_branch = fields.Many2one("res.branch", string='Item Receive Branch')
    item_receive_status = fields.Char(string='Item Receive Status')
    product_receive_date = fields.Datetime(string='Product Receive Date')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('service_for_approval', 'Submitted For Approval'),
        ('approval', 'Approved'),
        ('confirm', 'Confirmed'),
        ('cancel', 'Canceled'),
    ], string="Status")

    # assign_for = fields.Many2one("res.users", string="Assign For")
    # assign_by = fields.Many2one('res.users', string="Assign By")
    assign_f = fields.Selection(
        [('diagnosis and repair', 'Diagnosis and Repair'),
         ('quality assurance', 'Quality Assurance'),
         ('over phone communication', 'Over Phone Communication')
         ], string="Assigned For")
    assign_date = fields.Datetime(string="Assign Date")
    assign_status = fields.Many2one("repair.status", string="Assign Status")

    qa_status = fields.Many2one("repair.status", string="Qa Status")
    remarks = fields.Char(string="Remark")
    qa_comment = fields.Char(string="Qa Comment")
    delivery_date = fields.Datetime(string="Delivery Date")
    # dpt_diff_days = fields.Integer(string='DptDiffDate')
    # dpt_diff_date = fields.Date(string='DptDiffDate', compute="difference_date",store=True)
    # dpt_diff_days = fields.Date(string='DptDiffDate')
    assign_by_dr = fields.Many2one('res.users', string='AssignByDR')
    assign_eng_dr = fields.Many2one('res.users', string='AssignEngineerDR')
    assign_date_dr = fields.Date(string='AssignDateDR')
    assign_by_dr_delay = fields.Integer(string='Assign Delays')
    eng_observation = fields.Many2one('engineer.observation', string='Engineer Observation')

    assign_by_qa = fields.Many2one('res.users', string='AssignByQA')
    assign_eng_qa = fields.Many2one('res.users', string='AssignEngineerQA')
    assign_date_qa = fields.Date(string='AssignDateQA')

    assign_by_opc = fields.Many2one('res.users', string='AssignByOPC')
    assign_eng_opc = fields.Many2one('res.users', string='AssignEngineerOPC')
    assign_date_opc = fields.Date(string='AssignDateOPC')

    # Consumption (Old/New Serial) comes from `so.item.consumption`:
    # - item: `product_id`
    # - old serial: `previous_serial`
    # - new serial: `new_serial`
    consumption_item = fields.Many2one(
        'product.product',
        string='Consumption Item',
        compute='_compute_consumption_details',
        store=False,
    )
    consumption_old_serial = fields.Char(
        string="Old Serial No",
        compute='_compute_consumption_details',
        store=False,
        search='_search_consumption_old_serial',
    )
    consumption_new_serial = fields.Char(
        string="New Serial No",
        compute='_compute_consumption_details',
        store=False,
        search='_search_consumption_new_serial',
    )
    consumption_lot = fields.Char(
        string="Consumption Lot",
        compute='_compute_consumption_details',
        store=False,
    )

    warranty_start = fields.Date(related='so_number.p_date', string='Warranty Start', store=True)
    warranty_end = fields.Date(related='so_number.warranty_expiry_date_p', string='Warranty End', store=True)

    transfer_no_date = fields.Char(
        string="Transfer No & Date",
        compute='_compute_transfer_no_date',
        store=True,
    )
    transfer_receive_no = fields.Char(
        string="Transfer Receive No",
        compute='_compute_transfer_receive_no',
    )
    eng_delivery_date = fields.Date(string='Engineer Delivery Date')
    repair_tat = fields.Integer(string='Repair TAT(In Days')
    eng_repair_time = fields.Integer(string='Eng RepairTime')
    repair_duration = fields.Float(string='Eng Repair Time(Minutes)')
    repair_time = fields.Integer(string='Engineer Repair Time(In Days)')
    pending_day = fields.Integer(string='SO Pending(In Days)')

    inv_name = fields.Char(string="Invoice No")
    invoice_date = fields.Date(string='Invoice Date')
    inv_remarks = fields.Text(string='INV Remarks')
    bill_amount = fields.Float(string='Bill Amount')

    rbt_no = fields.Char(string="Branch Transfer No")
    transfer_to_branch = fields.Many2one('res.branch', string="Transfer Branch")
    tbr_by = fields.Many2one('res.users', string="Branch Transfer By")
    rbt_date = fields.Date(string='Branch Transfer Date')
    branch_transfer_delay = fields.Integer(string='Branch Transfer Delay')
    dest_type = fields.Selection([
        ('branch', 'Branch'),
        ('department', 'Department')
    ], string="Destination Type")
    dept = fields.Many2one('field.service.department', string='Department')
    tin_transit_day = fields.Date(string='TInTransitDay')
    delivery_by = fields.Many2one('res.users', string='DeliveryBy')
    delivery_no = fields.Char(string='Service Order Delivery No')
    delivery_delay = fields.Integer(string='Delivery Delay')
    delivery_date = fields.Datetime(string='DeliveryDate')
    delivery_tat = fields.Integer(string='DeliveryTAT')

    warranty_expiry_date_p = fields.Date(string='WarrantyExpiryDate P')
    warranty_expiry_date_l = fields.Date(string='WarrantyExpiryDate L')
    expected_deliver_date = fields.Datetime(string='ExpectedDeliveryDate')
    claim_no = fields.Char(string='ClaimNO')
    principle = fields.Many2one('res.partner', string='Principle')
    principal_claim_no = fields.Char(string='PrincipalSONO')
    part_claim_no = fields.Char(string='PartsClaimNO')
    claim_create_no = fields.Char(string='ClaimCreateOn')
    claim_date = fields.Date(string='ClaimDate')
    claim_by = fields.Many2one('res.users', string='ClaimBy')
    receive_by = fields.Many2one('res.users', string='ReceiveBy')
    claim_receive_date = fields.Date(string='ClaimReceiveDate')
    claim_tat = fields.Integer(string='ClaimTAT')
    description = fields.Char(string='Description')
    claim_receive_create_date = fields.Date(string='ClaimReceiveCreateDate')
    brand_name = fields.Many2one('product.brand', string='BrandName')
    company_id=fields.Many2one('res.company',default=lambda self:self.env.company.id)
    department = fields.Many2one('operating.unit', string='Department', tracking=True, )

    @api.depends('so_number')
    def _compute_consumption_details(self):
        Consumption = self.env['so.item.consumption'].sudo()
        for rec in self:
            consumption_item = False
            old_serial = False
            new_serial = False
            consumption_lot = False

            if rec.so_number:
                latest = Consumption.search(
                    [('so_id', '=', rec.so_number.id)],
                    order='id desc',
                    limit=1,
                )
                if latest:
                    consumption_item = latest.product_id
                    old_serial = (latest.part_line_id.defective_sno if latest.part_line_id else False) or latest.previous_serial
                    new_serial = latest.new_serial
                    lots = (latest.allocated_lot or latest.manual_consume_lot or latest.lot_id)
                    if lots:
                        consumption_lot = ", ".join(lots.mapped('name'))

            rec.consumption_item = consumption_item
            rec.consumption_old_serial = old_serial
            rec.consumption_new_serial = new_serial
            rec.consumption_lot = consumption_lot

    def _search_consumption_old_serial(self, operator, value):
        Consumption = self.env['so.item.consumption'].sudo()
        so_ids = Consumption.search(
            ['|', ('part_line_id.defective_sno', operator, value), ('previous_serial', operator, value)]
        ).mapped('so_id').ids
        return [('so_number', 'in', so_ids)]

    def _search_consumption_new_serial(self, operator, value):
        Consumption = self.env['so.item.consumption'].sudo()
        so_ids = Consumption.search([('new_serial', operator, value)]).mapped('so_id').ids
        return [('so_number', 'in', so_ids)]

    @api.depends('rbt_no', 'rbt_date')
    def _compute_transfer_no_date(self):
        for rec in self:
            if rec.rbt_no and rec.rbt_date:
                rec.transfer_no_date = f"{rec.rbt_no} ({rec.rbt_date})"
            else:
                rec.transfer_no_date = rec.rbt_no or False

    def _compute_transfer_receive_no(self):
        Log = self.env['service.transaction.log'].sudo()
        for rec in self:
            if not rec.so_number:
                rec.transfer_receive_no = False
                continue

            last_received = Log.search(
                [
                    ('service_order_id', '=', rec.so_number.id),
                    '|',
                    ('csc_transfer_received_no', '!=', False),
                    ('ho_transfer_received_no', '!=', False),
                ],
                order='id desc',
                limit=1,
            )
            rec.transfer_receive_no = (
                last_received.csc_transfer_received_no
                or last_received.ho_transfer_received_no
                or False
            )

    def button_print_report(self):
        return self.env.ref('usl_service_erp.report_so_log_data_xlsxz').report_action(self)
    # def init(self):
    #     tools.drop_view_if_exists(self.env.cr, 'field_service_monitoring_data')
    #     self.env.cr.execute("""
    #                  CREATE OR REPLACE VIEW field_service_monitoring_data AS (
    #                      SELECT
    #                          row_number() OVER () AS id,
    #                          line.so_number,
    #                          line.imei_no,
    #                          line.customer,
    #                          line.product,
    #                          FROM (
    #                              SELECT sol.imei_no,sol,customer,sol.product so.so_number from
    #                              field_service_monitoring_data_lines sol
    #                              left join field_service_monitoring_data so ON (so.id=sol.monitoring_data_id)
    #
    #                           )line
    #                      )""")

    def action_print_service_order_history_pdf(self):
        """Print Service Order History (PDF) for matched service orders."""
        self.ensure_one()

        domain = []
        # if self.company_id:
        #     domain.append(('company_id', '=', self.company_id.id))

        # If user explicitly picked SO numbers, prioritize them.
        if self.so_number:
            domain.append(('id', 'in', self.so_number.ids))
        # else:
        #     if self.customer_ids:
        #         domain.append(('customer_id', 'in', self.customer_ids.ids))
        #
        #     # Date filtering depends on monitoring type.
        #     if self.monitor_type == 'so_date_wise':
        #         if self.date_start:
        #             domain.append(('order_date', '>=', self.date_start))
        #         if self.date_end:
        #             domain.append(('order_date', '<=', self.date_end))
        #     elif self.monitor_type == 'delivery_date_wise':
        #         if self.date_start:
        #             domain.append(('delivery_date', '>=', self.date_start))
        #         if self.date_end:
        #             domain.append(('delivery_date', '<=', self.date_end))

        service_orders = self.env['field.service'].sudo().search(domain, order='order_date asc')
        if not service_orders:
            raise UserError("No service order found for the selected filters.")

        return self.env.ref('usl_service_erp.action_report_service_order_history_pdf').report_action(service_orders)


class FieldServiceMonitoringDataLine(models.Model):
    _name = 'field.service.monitoring.data.lines'
    _description = "Field Service Monitoring Data Lines"

    so_number = fields.Many2one('field.service', string='So Number')
    monitoring_data_id = fields.Many2one('field.service.monitoring.data', string="Monitoring Data")
    imei_no = fields.Char(string="IMEI Number")
    customer = fields.Many2one('res.partner', string="Customer")
    retailer = fields.Many2one('res.partner', string="Retailer")
    receive_from = fields.Many2one('res.partner', string="Receive From")
    mobile = fields.Char(string="Mobile")
    brand = fields.Many2one('field.service.department', string="Brand")
    product = fields.Many2one('product.product', string="Product")
    cost_center = fields.Many2one('res.branch', string="CSC")
    warranty_status = fields.Many2one('warranty.status', string="Warranty Status")
    service_order_date = fields.Datetime(string="Service Order Date")
    so_created_by = fields.Many2one("res.users", string="Created By")
    service_type = fields.Many2one("service.type", string="Service Type")
    repair_status = fields.Many2one("repair.status", string="Repair Status")
    item_receive_branch = fields.Many2one("res.branch", string='Item Receive Branch')
    item_receive_status = fields.Char(string='Item Receive Status')
    product_receive_date = fields.Datetime(string='Product Receive Date')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('service_for_approval', 'Submitted For Approval'),
        ('approval', 'Approved'),
        ('cancel', 'Canceled'),
    ], string="Status")

    model_state = fields.Selection([
        ('fs_create', 'Field Service Created'),
        ('fs_submit_for_approval', 'Field Service Submit For Approved'),
        ('fs_approval', 'Field Service Approved'),
        ('receive', 'Received'),
        ('assign_eng', 'Assigned Engineer'),
        ('order_transfer', 'Ordered Transfer'),
    ], string="Model Status")

    assign_for = fields.Many2one("res.users", string="Assigned TO")
    assign_by = fields.Many2one('res.users', string="Assign By")
    assign_f = fields.Selection(
        [('diagnosis_and_repair', 'Diagnosis and Repair'),
         ('quality_assurance', 'Quality Assurance'),
         ('over_phone_communication', 'Over Phone Communication')
         ], string="Assigned For")
    assign_date = fields.Date(string="Assign Date")
    assign_status = fields.Many2one("repair.status", string="Assign Status")
    qa_status = fields.Many2one("repair.status", string="Qa Status")
    remarks = fields.Char(string="Remark")
    qa_comment = fields.Char(string="Qa Comment")
    delivery_date = fields.Date(string="Delivery Date")

    @api.model
    def create(self, vals):
        res = super(FieldServiceMonitoringDataLine, self).create(vals)

        # monitoring_line = self.env['field.service.monitoring.data.line'].search(
        #             [('so_number', '=', vals['s'])])

        # c_res = self.env['another.submodel'].create({'field_name': value, ...})
        #
        # # creating B record
        #
        # b_res = self.env['sub.model'].create({'field_name': value, ...})
        #
        # # Adding C to B
        #
        # b_res.xx_ids += c_res
        #
        # res.x_ids += b_res
        #
        # return res