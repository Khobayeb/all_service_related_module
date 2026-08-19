from odoo import api, fields, models, _
from datetime import date
from odoo.exceptions import ValidationError
from datetime import datetime
from odoo.exceptions import UserError


class NSP_Sales_Return(models.Model):
    _name = 'nsp.sales.return'
    _description = 'NSP Sales Return'
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _rec_name = "name"
    # contact = fields.Char(related="order_id.phone", string='Contact No', readonly=True)


    nsp_id = fields.Many2one('stock.picking', readonly=True)
    name = fields.Char(string="Name", readonly=True, copy=False,
                                  default=lambda self: self.env['ir.sequence'].next_by_code('nsp.sales.return'))
    receive_date = fields.Date(related="nsp_id.receive_date", string="Receive Date", tracking=True)
    branch_id = fields.Many2one(related="nsp_id.branch_id", string='Branch', tracking=True)
    currency = fields.Many2one(related="nsp_id.branch_id", string="Currency")
    delivery_count = fields.Integer(related="nsp_id.delivery_count",string='Delivery Count')
    reference_1 = fields.Char(related="nsp_id.reference_1",string="Reference")
    remark = fields.Text(related="nsp_id.remark",string="Remark")
    nspr_claim_tag = fields.Boolean(related="nsp_id.nspr_claim_tag")
    customer = fields.Many2one(related="nsp_id.partner_id", string='Customer')
    destination_location = fields.Many2one(related="nsp_id.location_dest_id")
    received_date = fields.Datetime(related="nsp_id.scheduled_date", string="Receive Date", tracking=True)
    effective_date = fields.Datetime(related="nsp_id.date_done", string="Receive Date", tracking=True)
    created = fields.Boolean(string="Created")
    nsp_sales_return_ids = fields.One2many('nsp.sales.return.lines', 'nsp_sales_return_id', string='NSP Sales Return Lines')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submit_for_approval', 'Submitted For Approval'),
        ('approved', 'Approved'),
        ('cancel', 'Canceled')], default='draft', string="Status", required=True)

    nsp_approve = fields.Boolean(compute='_nsp_approve', string='approve', default=False)

    @api.model
    def create(self, vals):
        # Check if 'name' is provided, if not generate one based on the last sequence
        vals['created'] =True
        if not vals.get('name'):
            # self.created = True
            last_record = self.search([], order='id desc', limit=1)
            if last_record:
                # Extract the last sequence number, assuming the prefix is NSP-SALES-RETURN-
                last_seq = last_record.name.split('NSP-SALES-RETURN-')[-1]
                new_seq = int(last_seq) + 1
                vals['name'] = 'NSP-SALES-RETURN-{:05d}'.format(new_seq)
            # else:
            #     # If no previous record exists, start the sequence at 1
            #     vals['name'] = 'NSP-SALES-RETURN-00001'

        return super(NSP_Sales_Return, self).create(vals)

    def _nsp_approve(self):
        for rec in self:
            x = self.env['nsp.approval.config'].search([('user_branch', '=', rec.branch_id.id)])
            if self.env.user.id in x.user_name.ids:
                rec.nsp_approve = True
            else:
                rec.nsp_approve = False


    def action_submit_for_approval(self):
        rec= self.env['stock.picking'].search([('id', '=', self.nsp_id.id)])
        if self.nsp_id.non_serial_custom:
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.nsp_id.name))])
            all_deliveries = self.env['stock.picking'].search([('origin', '=', self.nsp_id.name)])
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.nsp_id.id)])
            total_original_qty = sum(rec.move_ids_without_package.mapped('quantity'))
            for i in rec.move_ids_without_package:
                # Calculate remaining quantity for the current move line's product
                original_line_qty = i.quantity

                # total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('is_alternative_product', '=', True),
                     ('nspr_picking_state', '=', 'done'), ('request_picking_id', '=', rec.id)], limit=1)
                available_alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('available_alternative_product', '=', True),
                     ('request_picking_id', '=', rec.id)], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                    product = available_alternative_product.product_id
                else:
                    product = i.product_id

                # total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered( lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))

                total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == i.product_id).mapped('done'))

                total_qty = total_original_qty - (total_line_return_qty + total_line_deliveries_qty + total_line_sales_return_qty)
                # Find the corresponding demand from NSP Sales Return Lines
                demand_line = self.nsp_sales_return_ids.filtered(lambda x: x.product == product)
                demand = demand_line.demand if demand_line else 0.0

                if demand > total_qty:
                    raise UserError(_('You cannot sales return more than the received or remaining quantity for product: "%s".\n'
                        'Maximum returnable quantity: %s' % (product.display_name, total_qty)
                    ))
                elif demand == total_qty:
                    self.nsp_id.nspr_sales_return_tag = True
                elif demand < total_qty:
                    self.nsp_id.nspr_partially_tag = True
            self.state = 'submit_for_approval'
            return

    def action_approval(self):
        rec = self.env['stock.picking'].search([('id', '=', self.nsp_id.id)])
        if self.nsp_id.non_serial_custom:
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(self.nsp_id.name))])
            all_deliveries = self.env['stock.picking'].search([('origin', '=', self.nsp_id.name)])
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', self.nsp_id.id)])
            for i in rec.move_ids_without_package:
                original_line_qty = i.quantity
                alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('is_alternative_product', '=', True),
                     ('nspr_picking_state', '=', 'done'), ('request_picking_id', '=', rec.id)], limit=1)
                available_alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('available_alternative_product', '=', True),
                     ('request_picking_id', '=', rec.id)], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                    product = available_alternative_product.product_id
                else:
                    product = i.product_id
                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered( lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))

                total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == i.product_id).mapped('done'))

                total_qty = original_line_qty-(total_line_return_qty + total_line_deliveries_qty + total_line_sales_return_qty)
                # Find the corresponding demand from NSP Sales Return Lines
                demand_line = self.nsp_sales_return_ids.filtered(lambda x: x.product == product)
                demand = demand_line.demand if demand_line else 0.0

                if demand>total_qty:
                    raise UserError(_('You cannot sales return more than the received or remaining quantity for product: "%s".\n'
                        'Maximum returnable quantity: %s' % (product.display_name, total_qty)
                    ))
                # elif demand == total_qty:
                #     self.nsp_id.nspr_sales_return_tag = True
        rec.sale_returned = True
        self.state = 'approved'
        self.nsp_id.nsp_status = 'sales_returned'
        return
    def action_cancel(self):
        self.state = 'cancel'
        self.nsp_id.nspr_sales_return_tag = False
        return

    def action_draft(self):
        self.state = 'draft'
        return

    @api.onchange('nsp_id')
    def _onchange_nsp_id(self):
        for rec in self:
            all_returns = self.env['stock.picking'].search([('origin', 'ilike', 'Return of %{}'.format(rec.nsp_id.name))])
            # total_return_qty = sum(all_returns.mapped('move_ids_without_package.quantity'))
            all_deliveries = self.env['stock.picking'].search([('origin', '=', rec.nsp_id.name)])
            # total_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package.quantity'))
            all_sales_return = self.env['nsp.sales.return'].search([('nsp_id', '=', rec.nsp_id.id)])
            # total_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids.done'))
            # original_qty = sum(rec.nsp_id.move_ids_without_package.mapped('quantity'))
            # remaining_qty = original_qty-(total_sales_return_qty+total_deliveries_qty+total_return_qty)
            # service_orders = self.env['stock.picking'].search([ ('name', '=', self.nsp_id.name)])
            rec.nsp_sales_return_ids = [(5, 0, 0)]
            line = []
            for i in rec.nsp_id.move_ids_without_package:
                # Calculate remaining quantity for the current move line's product
                original_line_qty = i.quantity  # Original quantity done for this move line

                # Filter related returns and deliveries by product_id to get the relevant quantities
                # total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                alternative_product = self.env['stock.request.item'].search( [('main_product_id', '=', i.product_id.id), ('is_alternative_product', '=', True),('nspr_picking_state', '=', 'done'), ('request_picking_id', '=', rec.nsp_id.id)], limit=1)
                available_alternative_product = self.env['stock.request.item'].search([('main_product_id', '=', i.product_id.id), ('available_alternative_product', '=', True),('request_picking_id', '=', rec.nsp_id.id)], limit=1)

                if alternative_product:
                    product = alternative_product.product_id
                elif available_alternative_product:
                    product = available_alternative_product.product_id
                else:
                    product = i.product_id

               # total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                if alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered( lambda x: x.product_id == product).mapped('quantity'))
                elif available_alternative_product:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered( lambda x: x.product_id == product).mapped('quantity'))
                elif sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity')):
                    total_line_deliveries_qty = sum( all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.received_product_id == i.product_id and x.product_id != x.received_product_id).mapped('quantity'))
                else:
                    total_line_deliveries_qty = sum(all_deliveries.mapped('move_ids_without_package').filtered(lambda x: x.product_id == product).mapped('quantity'))

                total_line_return_qty = sum(all_returns.mapped('move_ids_without_package').filtered(lambda x: x.product_id == i.product_id).mapped('quantity'))
                total_line_sales_return_qty = sum(all_sales_return.mapped('nsp_sales_return_ids').filtered(lambda x: x.product == i.product_id).mapped('done'))

                # Calculate the remaining quantity for the specific move line's product
                remaining_line_qty = original_line_qty - (total_line_sales_return_qty + total_line_deliveries_qty + total_line_return_qty)
                if remaining_line_qty <= 0:
                    continue
            # for i in service_orders:
            #     for service in i.move_ids_without_package:
                line.append((0, 0, {
                    'product': i.product_id.id,
                    'demand': remaining_line_qty,
                    # 'done': remaining_line_qty,
                }))
            rec.nsp_sales_return_ids = line



class NSP_Sales_Return_Lines(models.Model):
    _name = 'nsp.sales.return.lines'
    _description = 'NSP Sales Return Lines'

    nsp_sales_return_id = fields.Many2one('nsp.sales.return')
    product = fields.Many2one('product.product', string='Product')
    demand = fields.Float(string='Demand')
    done = fields.Float(string='Done', compute='_compute_done_qty', store=True)
    nsp_state = fields.Selection(related='nsp_sales_return_id.state', string="NSP State")

    @api.depends('nsp_state', 'demand')
    def _compute_done_qty(self):
        for rec in self:
            if rec.nsp_sales_return_id and rec.nsp_state == 'approved':
                rec.done = rec.demand