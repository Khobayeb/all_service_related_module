from odoo import api, fields, models


class ConveyanceClaimAccountingMobileTrx(models.Model):
    _inherit = 'conveyance.claim.accounting'

    show_mobile_banking_trx_column = fields.Boolean(
        string='Show Trx Column',
        compute='_compute_show_mobile_banking_trx_column',
    )

    @api.depends('line_ids.journal_id')
    def _compute_show_mobile_banking_trx_column(self):
        for claim in self:
            claim.show_mobile_banking_trx_column = claim._has_mobile_banking_journal_line()

    @api.onchange('line_ids', 'line_ids.journal_id')
    def _onchange_line_ids_mobile_banking_trx_column(self):
        for claim in self:
            claim.show_mobile_banking_trx_column = claim._has_mobile_banking_journal_line()

    def _has_mobile_banking_journal_line(self):
        self.ensure_one()
        Line = self.env['conveyance.claim.accounting.line']
        return any(
            Line._journal_is_mobile_banking(line.journal_id)
            for line in self.line_ids
        )


class AccountMoveConveyanceMobileTrx(models.Model):
    _inherit = 'account.move'

    show_mobile_banking_trx_column = fields.Boolean(
        string='Show Trx Column',
        compute='_compute_show_mobile_banking_trx_column',
    )

    @api.depends('journal_id', 'line_ids.mobile_banking_trx_no')
    def _compute_show_mobile_banking_trx_column(self):
        for move in self:
            move.show_mobile_banking_trx_column = move._has_mobile_banking_trx_line()

    def _journal_is_mobile_banking(self, journal):
        if not journal:
            return False
        if getattr(journal, 'is_mobile_banking', False):
            return True
        return journal.type == 'mobile_banking'

    def _has_mobile_banking_trx_line(self):
        self.ensure_one()
        if self._journal_is_mobile_banking(self.journal_id):
            return True
        if 'mobile_banking_trx_no' not in self.env['account.move.line']._fields:
            return False
        return any(self.line_ids.mapped('mobile_banking_trx_no'))
