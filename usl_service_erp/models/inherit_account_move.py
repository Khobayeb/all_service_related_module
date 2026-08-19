from odoo import api,fields,models

class InheritAccountMove(models.Model):
    _inherit = 'account.move'

    show_cancel_after_confirm = fields.Boolean(compute='compute_show_cancel_after_confirm')

    @api.depends('state')
    def compute_show_cancel_after_confirm(self):
        # res = super(InheritAccountMove,self).compute_show_cancel()
        for rec in self:
            if rec.state == 'posted':
                if rec.env.user.has_group('usl_service_erp.group_cancel_button_show'):
                    rec.show_cancel_after_confirm = True
                else:
                    rec.show_cancel_after_confirm = False
            else:
                rec.show_cancel_after_confirm = True

    # state_id_compute = fields.Many2many('payment.approval.configuration.line', string='Status',
    #                                     track_visibility='onchange', compute="_onchange_company_id")
    # no_edit = fields.Boolean(compute='compute_no_edit')
    # show_submit = fields.Boolean(compute='compute_show_submit')
    show_cancel = fields.Boolean(compute='compute_show_cancel')

    @api.depends('state')
    def compute_show_cancel(self):
        for rec in self:
            if rec.state == 'posted':
                if rec.env.user.has_group('usl_service_erp.group_cancel_button_show'):
                    rec.show_cancel = True
                else:
                    rec.show_cancel = False
            else:
                rec.show_cancel = True
