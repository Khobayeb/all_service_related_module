from odoo import api, fields, models


class ResBranchInherit(models.Model):
    _inherit = 'res.branch'

    is_head_office = fields.Boolean(string="Is Head Office")

    # def get_allowed_branches(self, is_stock_manager=False):
    #     # current_user = self.env.user
    #     # if self.user_has_groups('inventory_report.group_all_stock_manager'):
    #     #     viewable_branch_id
    #     current_user = self.env.user
    #     company = self.env.company
    #     if not is_stock_manager:
    #         return

