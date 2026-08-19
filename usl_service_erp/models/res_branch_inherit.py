# from custom_module.usl_hrm_restful.common import default
from odoo import api,models,fields

class InheritResBranch(models.Model):
    _inherit = 'res.branch'

    qms_information =  fields.Boolean("QMS Information Active", default = False)