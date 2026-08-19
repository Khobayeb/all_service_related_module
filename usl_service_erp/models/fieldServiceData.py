from odoo import api, fields, models, _
from datetime import date


class FieldServiceData(models.Model):
    _name = 'field.service.data'
    _description = 'Field Service Data'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = "serial_no"

    serial_no = fields.Char(string='IMEI/Serial No.', required=True, readonly=True, tracking=True,
                            default=lambda self: _('New'))
    invoice = fields.Char(string="Invoice No")
    product_id = fields.Many2one('product.product', required=True, domain="[('id', 'in', default_product_ids)]")
    customer_id = fields.Many2one('res.partner', required=True)
    p_date = fields.Date(string="POP Date")
    warranty_status = fields.Many2one("warranty.status", string="Warranty Status")
    warranty_expiry_date_l = fields.Date(string="Warranty Expiry Date(L)")
    warranty_expiry_date_p = fields.Date(string="Warranty Expiry Date(p)")
    guaranty_expiry_date = fields.Date(string="Guarantee Expiry Date")
    default_product_ids = fields.Many2many('product.product',string='Default Product', compute='_compute_allowed_products')


    @api.model
    def create(self, vals):
        if vals.get('serial_no', _('New')) == _('New'):
            vals['serial_no'] = self.env['ir.sequence'].next_by_code('field.service.data') or _('New')
        res = super(FieldServiceData, self).create(vals)
        return res
    def copy(self, default=None):
        default = dict(default or {})
        default['serial_no'] = _('New')  # Reset the serial_no field
        return super(FieldServiceData, self).copy(default)

    @api.depends('invoice','customer_id', 'p_date', 'warranty_expiry_date_l', 'warranty_expiry_date_p', 'guaranty_expiry_date', 'warranty_status')
    def _compute_allowed_products(self):
        self._cr.execute("""SELECT id FROM product_template where type='consu' and is_spare_part ='false'""")
        tagged_templates = {row[0] for row in self._cr.fetchall()}
        products = self.env['product.product'].search([('product_tmpl_id', 'in', list(tagged_templates))])
        for record in self:
            record.default_product_ids = products