from odoo import models,api,fields,_


class ResUsersCustomerCategoryPermission(models.Model):
    _inherit = "res.users"
    _rec_name = "name"


    partner_category_ids = fields.Many2many('res.partner.category', column1='partner_id',
                                    column2='category_id', string='Allowed Customer Category', default=lambda self: self._default_category())

    def _default_category(self):
        check_company_is_restricted = self.env['user.create.restriction'].search(
            [('company_id', '=', self.env.company.id)])
        if check_company_is_restricted:
            if check_company_is_restricted.is_given_partner_category == True:
                val = self.env['res.partner.category'].search([('is_end_user', '=', True), ('active', '=', True)])
            else:
                val = False
        else:
            val = False
        return val

