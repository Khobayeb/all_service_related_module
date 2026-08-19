from odoo import api, fields, models, _
from datetime import date


class RepairStatusLog(models.Model):
    _name = 'repair.status.log'

    service_id=fields.Many2one('field.service')
    repair_status_id=fields.Many2one('repair.status')
    department_id=fields.Many2one('operating.unit')