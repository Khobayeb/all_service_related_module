from odoo import api,models,fields,_


class QMSData(models.Model):
    _name = 'queue.management.system'
    _description = 'QMS Data Management System'

    name = fields.Char(string='QMS No',required=True )
    visitor_name = fields.Char(string='Visitor Name')
    visitor_num = fields.Char(string='Visitor Phone', required=True)
    qms_create_date = fields.Datetime(string='QMS Create Date',default=fields.Datetime.now)
    customer_type = fields.Many2one('res.partner.category', string="Customer Type")
    product_ctg=fields.Many2one('product.category', string='Product Category')
    visitor_email=fields.Char(string='Email')

    @api.model
    def create(self, vals):
        # First create the QMS record
        record = super(QMSData, self).create(vals)

        # Then create the partner
        partner_vals = {
            'name': record.visitor_name,
            'mobile': record.visitor_num,
            'email': record.visitor_email,
        }

        # Add category if exists
        if record.customer_type:
            partner_vals['category_id'] = [(6, 0, record.customer_type.ids)]

        partner = self.env['res.partner'].create(partner_vals)

        return record


    # @api.model
    # def create(self, vals):
    #     res = super(QMSData, self).create(vals)
    #     if vals.get('name', ('New')) == ('New'):
    #         val = self.env['ir.sequence'].next_by_code('qms.data') or _('New')
    #         res.name = val
    #     return res