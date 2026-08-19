from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError


class InheritUserCreateRestriction(models.Model):
    _inherit = 'user.create.restriction'

    is_given_partner_category = fields.Boolean(string='Is Given Permission')
    user_ids = fields.Many2many('res.users', 'allowed_partner_category_user_rels', string='Allowed Users For Partner Category',domain="[('company_id','=',company_id)]" )


    @api.onchange('is_given_partner_category')
    def _get_permission_users(self):
        if self.is_restricted and self.allowed_user_ids:
            if self.is_given_partner_category:
                self.user_ids = self.allowed_user_ids.ids
            else:
                self.user_ids = False



