from odoo import api, fields, models, _
from datetime import date

from odoo.tests import users


class TransferReceiveApproval(models.Model):
    _name = 'receive.approval.config'
    _description = 'Transfer Order Receive Approval'
    _rec_name = "user_branch"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    user_branch = fields.Many2one('res.branch', string="Branch", tracking=True)
    # user_name = fields.Many2many('res.users', string="Approve Admin")
    user_name = fields.Many2many('res.users', string="Approve Admin",
                                 domain="[('branch_id', '=', user_branch)]", tracking=True)
    active = fields.Boolean(default=True, string='Active', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)


    # @api.onchange('user_branch')
    # def _onchange_user_branch(self):
    #     if self.user_branch:
    #         user_ids = self.env['res.users'].search([('branch_id', '=', self.user_branch.id)])
    #         return {'domain':{'user_name': [('id', 'in', user_ids.ids)]}}

    @api.onchange('user_branch')
    def _onchange_user_branch(self):
        """Update domain and clear invalid selections when branch changes"""
        if self.user_branch:
            # Clear users that don't belong to the selected branch
            invalid_users = self.user_name.filtered(lambda user: user.branch_id != self.user_branch)
            if invalid_users:
                self.user_name -= invalid_users

class TransferConfirmApproval(models.Model):
    _name = 'transfer.confirm.approval.config'
    _description = 'Transfer Order Confirm Approval'
    _rec_name = "user_branch"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    user_branch = fields.Many2one('res.branch', string="Branch", tracking=True)
    user_name = fields.Many2many('res.users', string="Approve Admin", tracking=True)
    active = fields.Boolean(default=True, string='Active', tracking=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)


class ResUsers(models.Model):
    _inherit = 'res.users'

    def write(self, vals):
        """Remove users from approval configs when their branch changes"""
        # Store current branch before update
        if 'branch_id' in vals:
            user_branch_mapping = {user.id: user.branch_id.id for user in self}

        result = super(ResUsers, self).write(vals)

        # Clean up approval configs if branch changed
        if 'branch_id' in vals:
            self._remove_from_invalid_approval_configs(user_branch_mapping)

        return result

    def _remove_from_invalid_approval_configs(self, old_branches):
        """Remove users from approval configs where the branch doesn't match"""
        for user in self:
            old_branch_id = old_branches.get(user.id)
            new_branch_id = user.branch_id.id

            # Only proceed if branch actually changed
            if old_branch_id != new_branch_id:
                # Find configs where this user is selected but user_branch doesn't match new branch
                invalid_configs = self.env['receive.approval.config'].search([
                    ('user_name', 'in', user.ids),
                    ('user_branch', '!=', new_branch_id)
                ])

                # Remove user from these configs
                for config in invalid_configs:
                    config.user_name = config.user_name - user