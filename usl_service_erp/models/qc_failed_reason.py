from odoo import api,models,fields,_


class QCFailedReason(models.Model):
    _name = 'qc.failed.reason'
    _description = 'QC Failed Reason'


    name = fields.Char(string='Name')
