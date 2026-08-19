from odoo import models, fields, api
from odoo.tools.translate import _
from odoo.exceptions import UserError


class InheritAccountMoveReversal(models.TransientModel):
    _inherit = 'account.move.reversal'


    def _prepare_default_reversal(self, move):
        reverse_date = self.date if self.date else move.date
        return {
            'ref': _('Reversal of: %(move_name)s, %(reason)s', move_name=move.name, reason=self.reason)
                   if self.reason
                   else _('Reversal of: %s', move.name),
            'date': reverse_date,
            'payment_reference': move.name,
            'invoice_date': move.is_invoice(include_receipts=True) and (self.date or move.date) or False,
            'journal_id': self.journal_id.id,
            'invoice_payment_term_id': None,
            'invoice_user_id': move.invoice_user_id.id,
            'auto_post': False,
        }

    def reverse_moves(self,is_modify=False):
        for move in self.move_ids:
            move.write({
                'is_credit_note_created': True
            })
        return super(InheritAccountMoveReversal, self).reverse_moves(is_modify=is_modify)