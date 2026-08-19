from odoo import models,fields,api

class InheritHrEmployee(models.Model):
    _inherit = "hr.employee"

    product_category_id = fields.Many2many('product.category', string="Product Category")

