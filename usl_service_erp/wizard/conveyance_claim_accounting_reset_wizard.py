from odoo import fields, models, _


class ConveyanceClaimAccountingResetWizard(models.TransientModel):
    _name = 'conveyance.claim.accounting.reset.wizard'
    _description = 'Accounting Conveyance Reset Warning'

    claim_id = fields.Many2one(
        'conveyance.claim.accounting',
        string='Accounting Conveyance Claim',
        required=True,
        readonly=True,
    )
    message = fields.Text(readonly=True)

    def action_open_journal_entry(self):
        self.ensure_one()
        return self.claim_id.action_view_journal_entry()
