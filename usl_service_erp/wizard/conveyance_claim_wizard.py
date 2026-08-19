from odoo import models, fields, _
from odoo.exceptions import UserError


class ConveyanceClaimWizard(models.TransientModel):
    _name = 'conveyance.claim.wizard'
    _description = 'Conveyance Claim Wizard'

    service_order_id = fields.Many2one('field.service', string="Service Order")
    onsite_job_id = fields.Many2one('onsite.engr.board')
    from_loc = fields.Many2one('res.branch', string="From Location (CSC)")
    to_loc = fields.Many2one('customer.area.setup', string="To Location (Customer Area)")
    distance = fields.Float(string="Distance in Km")
    fair_amount = fields.Float(string="Fair Amount")
    remarks = fields.Text(string="Remarks")
    conveyance_attachment_ids = fields.Many2many(
        'ir.attachment',
        'conveyance_attachment_wizard_rels',
        string="Upload Attachment",
    )

    def action_submit(self):
        self.ensure_one()
        if not self.onsite_job_id:
            raise UserError(_('Onsite job is required.'))
        if not self.onsite_job_id.onsite_engineer:
            raise UserError(_('Onsite engineer is required.'))

        service_order = self.onsite_job_id.service_order
        if not service_order:
            raise UserError(_('Service order is required.'))

        claim_by = self.onsite_job_id.onsite_engineer
        operating_unit = getattr(claim_by, 'default_operating_unit_id', False)
        from_loc = (
            self.from_loc.id
            if self.from_loc
            else service_order.branch_name.id if service_order.branch_name else claim_by.branch_id.id
        )

        multi = self.env['conveyance.claim.multi'].add_line_from_wizard_vals({
            'claim_by': claim_by.id,
            'service_order_id': service_order.id,
            'onsite_job_id': self.onsite_job_id.id,
            'from_loc': from_loc,
            'distance': self.distance,
            'amount': self.fair_amount,
            'remarks': self.remarks,
            'attachment_ids': self.conveyance_attachment_ids.ids,
            'branch_id': from_loc,
            'company_id': self.env.company.id,
            'operating_unit_id': operating_unit.id if operating_unit else False,
        })

        if (
            multi.claim_by == self.env.user
            or self.env.user.has_group('usl_service_erp.group_conveyance_multi_admin_viewer')
        ):
            return {
                'type': 'ir.actions.act_window',
                'name': _('Conveyance Claim'),
                'res_model': 'conveyance.claim.multi',
                'res_id': multi.id,
                'view_mode': 'form',
                'view_id': self.env.ref('usl_service_erp.conveyance_claim_multi_form').id,
                'target': 'current',
            }

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Claim line added to %s.') % multi.display_name,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
