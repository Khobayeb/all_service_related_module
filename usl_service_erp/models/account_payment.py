from odoo import api, fields, models


# added because User Access error while creating advanced payment
class AccountPayment(models.Model):
    _inherit = 'account.payment'

    # trx = fields.Char(string="Trx")

    @api.model
    def create(self, vals):
        # Optional: Debug where this is being called from
        # import traceback
        # _logger.warning("Creating payment:\n%s", "".join(traceback.format_stack()))

        # Allow only the needed res.company write via sudo()
        # self.env['res.company'].sudo().browse(self.env.company.id).write({
        #     'last_payment_update': fields.Datetime.now()
        # })

        return super(AccountPayment, self).create(vals)


class ResCompany(models.Model):
    _inherit = 'res.company'

    def write(self, vals):
        import traceback
        print("DEBUG: Writing to res.company → vals:", vals)
        print("".join(traceback.format_stack()))
        return super().write(vals)


# class AccountPaymentRegister(models.TransientModel):
#     _inherit = 'account.payment.register'
#
#     def _get_available_journals(self):
#         journals = super()._get_available_journals()
#         # mobile_banking টাইপ যুক্ত করো
#         return journals.filtered(lambda j: j.type in ('bank', 'cash', 'mobile_banking'))
#
# class AccountPaymentMethodLine(models.Model):
#     _inherit = 'account.payment.method.line'
#
#     def _get_applicable_journal_types(self):
#         types = super()._get_applicable_journal_types()
#         if 'mobile_banking' not in types:
#             types.append('mobile_banking')
#         return types