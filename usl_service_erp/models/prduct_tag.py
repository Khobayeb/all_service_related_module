from odoo import models, fields, api, _

class EngineerQaDashboard(models.Model):
    _name = 'product.tag'
    _rec_name = 'name'

    name = fields.Char('Name')