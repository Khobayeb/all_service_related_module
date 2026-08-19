from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class DistanceLabourConfig(models.Model):
    _name = "distance.labour.config"
    _rec_name = "name"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Configuration Name", store=True, readonly=False, tracking=True)
    start_distance = fields.Integer(string="Starting Distance(Kilometer)")
    end_distance = fields.Integer(string="End Distance(Kilometer)")
    amount = fields.Integer(string="Amount(Taka)", tracking=True)
    service_item = fields.Many2many('product.product',
                                    domain="[('type', '=', 'service')]",
                                    string="Service Item", tracking=True)
    company_id=fields.Many2one('res.company',string="Company", default=lambda self: self.env.company,)

    @api.constrains('start_distance', 'end_distance')
    def _check_unique_start_end_distance(self):
        for record in self:
            if record.end_distance <= record.start_distance:
                raise ValidationError("End distance must be greater than starting distance.")

            overlapping_records = self.search([
                ('id', '!=', record.id),
                '|',
                '&', ('start_distance', '<=', record.start_distance), ('end_distance', '>=', record.start_distance),
                '&', ('start_distance', '<=', record.end_distance), ('end_distance', '>=', record.end_distance)
            ])

            if overlapping_records:
                raise ValidationError("A configuration with overlapping distance range already exists.")

    @api.model
    def create(self, vals):
        record = super(DistanceLabourConfig, self).create(vals)
        record.name = f"{record.start_distance}-{record.end_distance}"
        return record

    def write(self, vals):
        # Check if start_distance or end_distance are being updated
        if 'start_distance' in vals or 'end_distance' in vals:
            result = super(DistanceLabourConfig, self).write(vals)
            # Compute the name for the affected records
            for record in self:
                record.name = f"{record.start_distance}-{record.end_distance}"
            return result
        else:
            return super(DistanceLabourConfig, self).write(vals)