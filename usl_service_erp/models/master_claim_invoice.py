from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError
from datetime import date, datetime
import logging

_logger = logging.getLogger(__name__)


class MasterClaimInvoice(models.Model):
    _name = "master.claim.invoice"
    _inherit = ['mail.thread']

    name = fields.Char(
        string="Master Invoice Reference",
        required=True, copy=False, readonly=True, default="New"
    )
    is_parts_invoice = fields.Boolean(default=False)
    is_labour_invoice = fields.Boolean(default=False)
    partner_id = fields.Many2one('res.partner', string="Supplier", required=True)
    from_date = fields.Date(string="From Date", required=True)
    to_date = fields.Date(string="To Date", required=True)
    brand_id = fields.Many2many('product.brand', string="Brand", required=True)
    branch_id = fields.Many2one(
        'res.branch',
        string="Branch",
        default=lambda self: self.env.user.branch_id.id if self.env.user.branch_id else False
    )
    print_date = fields.Datetime(string="Date", default=fields.Datetime.now)

    claim_order_ids = fields.Many2many(
        'parts.claim.order',
        string="Claim Order",
        store=True,
        domain="""[
            ('partner_id', '=', partner_id),
            ('branch_id', '=', branch_id),
            ('brand_id', 'in', brand_id),
            ('date', '>=', from_date),
            ('date', '<=', to_date),
            ('state', '=', 'posted')
        ]"""
    )

    invoice_ids = fields.Many2many(
        'account.move',
        string='Claim Invoices',
        compute='_compute_invoice_ids',
        store=True
    )

    invoice_line_ids = fields.One2many(
        'master.claim.invoice.line',
        'master_claim_invoice_id',
        string="Invoice Lines",
    )

    remarks = fields.Html(string="Remarks")

    state = fields.Selection([
        ('draft', 'Draft'),
        ('invoiced', 'Invoiced'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft', tracking=True)

    created_invoice_id = fields.Many2one('account.move', string='Created Invoice', readonly=True, copy=False)

    total_amount = fields.Float(
        string='Total Amount',
        compute='_compute_total_amount',
        store=True
    )

    # -------------------------------------------------------------------------
    # COMPUTES
    # -------------------------------------------------------------------------
    @api.depends('invoice_line_ids.total_price')
    def _compute_total_amount(self):
        """Compute total amount of all invoice lines"""
        for record in self:
            record.total_amount = sum(line.total_price for line in record.invoice_line_ids)

    @api.depends('claim_order_ids')
    def _compute_invoice_ids(self):
        """Auto-fill invoice_ids with all invoices from selected claim orders"""
        for record in self:
            invoices = self.env['account.move']
            for claim in record.claim_order_ids:
                invoices |= claim.invoice_ids
                if claim.invoice_id:
                    invoices |= claim.invoice_id
            record.invoice_ids = invoices

    # -------------------------------------------------------------------------
    # ONCHANGE METHODS
    # -------------------------------------------------------------------------
    @api.onchange('invoice_ids')
    def _onchange_invoice_ids(self):
        """Auto-populate master.claim.invoice.line from all selected invoices"""
        self.invoice_line_ids = [(5, 0, 0)]
        if not self.invoice_ids:
            return

        line_vals = []
        for inv in self.invoice_ids:
            for line in inv.invoice_line_ids:
                line_vals.append((0, 0, {
                    'invoice_id': inv.id,
                    'move_line_id': line.id,
                    'product_id': line.product_id.id,
                    'quantity': line.quantity,
                    'price_unit': line.price_unit,
                    'tax_ids': [(6, 0, line.tax_ids.ids)],
                    'subtotal': line.price_subtotal,
                    'total_price': line.price_total,
                    'warranty_status': getattr(line, 'warranty_status', False) or line.product_id.warranty_status if hasattr(line.product_id, 'warranty_status') else 'N/A',
                }))

        self.invoice_line_ids = line_vals

    # -------------------------------------------------------------------------
    # CREATE OVERRIDE
    # -------------------------------------------------------------------------
    @api.model
    def create(self, vals):
        """Generate sequence and handle invoice lines"""
        if vals.get('name', 'New') == 'New':
            prefix = 'MPCI' if vals.get('is_parts_invoice') else 'MLCI'
            last = self.search(
                [('is_parts_invoice' if vals.get('is_parts_invoice') else 'is_labour_invoice', '=', True)],
                order='id desc', limit=1
            )
            seq = int(last.name.split('-')[-1]) + 1 if last and '-' in last.name else 1
            vals['name'] = f"{prefix}-{str(seq).zfill(5)}"

        record = super(MasterClaimInvoice, self).create(vals)

        # After create: auto-populate invoice lines
        record._generate_invoice_lines_from_invoices()
        return record

    def write(self, vals):
        res = super(MasterClaimInvoice, self).write(vals)
        if 'invoice_ids' in vals:
            for rec in self:
                rec._generate_invoice_lines_from_invoices()
        return res

    # -------------------------------------------------------------------------
    # CUSTOM HELPERS
    # -------------------------------------------------------------------------
    def _generate_invoice_lines_from_invoices(self):
        """Rebuild invoice lines from invoice_ids without recursion"""
        for record in self:
            line_vals = []
            for inv in record.invoice_ids:
                for line in inv.invoice_line_ids:
                    line_vals.append((0, 0, {
                        'invoice_id': inv.id,
                        'move_line_id': line.id,
                        'product_id': line.product_id.id,
                        'quantity': line.quantity,
                        'price_unit': line.price_unit,
                        'tax_ids': [(6, 0, line.tax_ids.ids)],
                        'subtotal': line.price_subtotal,
                        'total_price': line.price_total,
                        'warranty_status': getattr(line, 'warranty_status', False)
                                           or (line.product_id.warranty_status if hasattr(line.product_id,
                                                                                          'warranty_status') else 'N/A'),
                    }))

            # 👇 Do NOT call write() — just assign directly
            record.invoice_line_ids = [(5, 0, 0)] + line_vals

    # -------------------------------------------------------------------------
    # PRINT ACTION
    # -------------------------------------------------------------------------
    def action_print_master_invoice(self):
        self.ensure_one()
        return self.env.ref('usl_service_erp.action_report_master_claim_invoice').report_action(self)

    def get_untaxed_amount(self):
        """Calculate total untaxed amount"""
        return sum(line.subtotal for line in self.invoice_line_ids)

    def get_tax_amount_for_rate(self, tax_rate):
        """Calculate total tax amount for a specific tax rate"""
        try:
            rate = float(tax_rate)
            total_tax = 0.0
            for line in self.invoice_line_ids:
                for tax in line.tax_ids:
                    if tax.amount == rate:
                        total_tax += line.subtotal * rate / 100
            return total_tax
        except (ValueError, TypeError):
            return 0.0

    def get_tax_breakdown(self):
        """Get tax breakdown by tax rate for the template"""
        tax_breakdown = {}

        # Group taxes by rate and calculate base amounts
        for line in self.invoice_line_ids:
            for tax in line.tax_ids:
                tax_rate = tax.amount
                if tax_rate not in tax_breakdown:
                    tax_breakdown[tax_rate] = {
                        'rate': tax_rate,
                        'base_amount': 0.0,
                        'tax_amount': 0.0
                    }
                tax_breakdown[tax_rate]['base_amount'] += line.subtotal
                tax_breakdown[tax_rate]['tax_amount'] += line.subtotal * tax_rate / 100

        # Convert to list for template iteration
        result = list(tax_breakdown.values())

        # Sort by tax rate for consistent display
        result.sort(key=lambda x: x['rate'])

        return result
# -------------------------------------------------------------------------
# CHILD MODEL
# -------------------------------------------------------------------------
class MasterClaimInvoiceLine(models.Model):
    _name = "master.claim.invoice.line"
    _description = "Master Claim Invoice Line"

    master_claim_invoice_id = fields.Many2one('master.claim.invoice', string="Master Claim Invoice", ondelete='cascade')
    invoice_id = fields.Many2one('account.move', string="Invoice")
    move_line_id = fields.Many2one('account.move.line', string="Move Line")

    # Regular stored fields
    product_id = fields.Many2one('product.product', string="Product")
    quantity = fields.Float(string="Quantity")
    price_unit = fields.Float(string="Unit Price")
    tax_ids = fields.Many2many('account.tax', string="Taxes")

    # Computed but stored fields
    subtotal = fields.Float(string="Subtotal", compute='_compute_amounts', store=True)
    total_price = fields.Float(string="Total Price", compute='_compute_amounts', store=True)
    warranty_status = fields.Char(string="Warranty", compute='_compute_warranty', store=True)

    @api.depends('quantity', 'price_unit', 'tax_ids')
    def _compute_amounts(self):
        for record in self:
            # Calculate subtotal (without tax)
            record.subtotal = record.quantity * record.price_unit

            # Calculate total (with tax)
            tax_amount = record.subtotal * sum(tax.amount / 100 for tax in record.tax_ids)
            record.total_price = record.subtotal + tax_amount

    @api.depends('product_id')
    def _compute_warranty(self):
        for record in self:
            warranty = "0"  # Default to 0 months
            if record.product_id:
                # Try different possible warranty fields
                if hasattr(record.product_id, 'warranty') and record.product_id.warranty:
                    warranty = str(int(record.product_id.warranty))
                elif hasattr(record.product_id, 'warranty_time') and record.product_id.warranty_time:
                    warranty = str(int(record.product_id.warranty_time))
                elif hasattr(record.product_id, 'warranty_type') and record.product_id.warranty_type:
                    # Extract numbers from warranty_type if it contains months
                    import re
                    numbers = re.findall(r'\d+', record.product_id.warranty_type)
                    if numbers:
                        warranty = numbers[0]
                    else:
                        warranty = "0"
            record.warranty_status = warranty
