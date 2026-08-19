from odoo import fields,api,models


class EngineerWiseServiceOrderRepairWizard(models.TransientModel):
    _name = 'engineer.wise.sor'
    _description = 'Engineer Wise Service Order Repair Wizard'

    start_date = fields.Datetime('Start Date')
    end_date = fields.Datetime('End Date')
    branch_id = fields.Many2one('res.branch', string='Branch')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    engineer_id = fields.Many2many('res.users', string='Engineer')


    def action_print_excel_report(self):
        pass
