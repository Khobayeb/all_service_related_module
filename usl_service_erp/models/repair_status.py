from odoo import api, fields, models, _
from datetime import date
from odoo.exceptions import ValidationError


class RepairStatus(models.Model):
    _name = 'repair.status'
    _description = 'Repair Status'
    _rec_name = "repair_status"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    repair_id = fields.Char(string='Repair ID', required=True, copy=False, readonly=True,
                            default=lambda self: _('New'), tracking=True)
    repair_status = fields.Char(string="Repair Status", tracking=True)
    is_approval = fields.Boolean(string='Is Approval', default=True, tracking=True)
    is_transfer = fields.Boolean(string='Is Transfer', default=False, tracking=True)
    is_engineer_activity = fields.Boolean(string='Is Engineer Activity', default=False, tracking=True)
    is_qa = fields.Boolean(string='Is QA', default=False, tracking=True)
    is_onsite = fields.Boolean(string='Is onsite', default=False, tracking=True)
    is_onsite_delivery = fields.Boolean(string='Is Onsite', default=False, tracking=True)
    is_closed = fields.Boolean(string='Is Closed', default=False, tracking=True)
    is_invoice = fields.Boolean(string='Is Invoice', default=False, tracking=True)
    is_delivery = fields.Boolean(string='Is delivery', default=False, tracking=True)
    sequence = fields.Integer(string='Sequence', tracking=True)
    active = fields.Boolean(string='Active', default=True, tracking=True)
    name = fields.Many2many('res.users', string="Approve Admin", tracking=True)
    transection_type=fields.Many2one('transection.type',string="Transection Type", tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company,  tracking=True)
    is_cancel = fields.Boolean(string='Is Cancel', default=False, tracking=True)
    unique_code = fields.Char(string="Unique Code")
    required_csat = fields.Boolean(string="Required CSAT")

    @api.onchange('required_csat')
    def onchange_required_csat(self):
        for rec in self:
            if not rec.is_closed:
                raise ValidationError("Required CSAT Can True If IS Closed True")



    @api.constrains('unique_code')
    def _check_unique_code(self):
        for record in self:
            if record.unique_code:
                if self.search_count([('unique_code', '=', record.unique_code)]) > 1:
                    raise ValidationError("The code must be unique!")

    @api.model
    def create(self, vals):
        if vals.get('repair_id', _('New')) == _('New'):
            vals['repair_id'] = self.env['ir.sequence'].next_by_code('repair.status') or _('New')
        res = super(RepairStatus, self).create(vals)

        return res
