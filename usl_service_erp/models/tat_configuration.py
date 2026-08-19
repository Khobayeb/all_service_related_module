from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError


class DiagnosisRepair(models.Model):
    _name = 'tat.configuration'
    _rec_name = 'conf_type'

    conf_type = fields.Selection([
        ('diagnosis_repair', 'Diagnosis & Repair TAT'),
        ('qc', 'QC TAT'),
        ], string="Conf. Type")
    max_hours = fields.Float(string='Hours')
    days = fields.Float()
    text = fields.Text()
    department_id = fields.Many2many('operating.unit', 'tat_cong_department_rels', string='Departments')
    product_category_id = fields.Many2many('product.category', 'tat_cong_product_category_rels',string='Product Category')

    @api.onchange('max_hours')
    def _onchange_max_hours(self):
        if self.max_hours < 0:
            raise ValidationError("Hours cannot be negative.")
        if self.max_hours:
            self.days = self.max_hours // 8
            self.text = f" = {self.days} days"

