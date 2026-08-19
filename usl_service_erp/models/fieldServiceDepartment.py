# # -*- coding: utf-8 -*-
from odoo import api, fields, models, _
#
#
# class FieldServiceDepartment(models.Model):
#     _name = "field.service.department"
#     _description = "Field Service Department"
#     _rec_name = 'name'
#
#     name = fields.Char(string="Name", required=True)
#     active = fields.Boolean(string="Active", default=True)
#
#
# class ResUsers(models.Model):
#     _inherit = 'res.users'
#
#     service_department_id = fields.Many2one('field.service.department', string='Department')
class FieldServiceDepartment(models.Model):
    _name = "field.service.department"
    _description = "Field Service Department"
    _rec_name = 'name'
    name = fields.Char(string="Name", required=True)
    active = fields.Boolean(string="Active", default=True)
    company_id = fields.Many2one('res.company', string='Company')



class ResUsers(models.Model):
    _inherit = 'res.users'
    service_department_id = fields.Many2one('field.service.department', string='Department')

    document_access_type = fields.Selection([
        ('own', 'Own Documents Only'),
        ('all', 'All Documents')
    ], string="Access for Procurement Message", default='own')

    @api.model
    def create(self, vals):
        user = super(ResUsers, self).create(vals)
        user._update_document_access_groups()
        return user

    def write(self, vals):
        res = super(ResUsers, self).write(vals)
        if 'document_access_type' in vals:
            self._update_document_access_groups()
        return res

    def _update_document_access_groups(self):
        for user in self:
            own_group = self.env.ref('usl_service_erp.group_own_document_viewer', raise_if_not_found=False)
            all_group = self.env.ref('usl_service_erp.group_all_document_viewer', raise_if_not_found=False)

            if own_group and all_group:
                if user.document_access_type == 'own':
                    user.write({'groups_id': [(3, all_group.id),
                                              (4, own_group.id)]})  # Remove all docs access and add own docs access
                elif user.document_access_type == 'all':
                    user.write({'groups_id': [(3, own_group.id), (4, all_group.id)]})



