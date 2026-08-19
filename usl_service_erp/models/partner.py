import logging

from odoo import api, fields, models, _
from datetime import date
from datetime import datetime
from odoo.exceptions import ValidationError, UserError
from odoo.tools import float_is_zero
from bs4 import BeautifulSoup
import re
_logger = logging.getLogger('odoo')

class PartnerInherit(models.Model):
    _inherit = "res.partner"

    # def _default_category(self):
    #     check_company_is_restricted = self.env['user.create.restriction'].search(
    #         [('company_id', '=', self.env.company.id)])
    #     if check_company_is_restricted:
    #         if check_company_is_restricted.is_given_partner_category == True:
    #             val = self.env['res.partner.category'].search([('is_end_user', '=', True), ('active', '=', True)])
    #         else:
    #             val = False
    #     else:
    #         val = False
    #     return val

    bin_number = fields.Many2one('vat.registration', string='BIN Number')
    category_id = fields.Many2many('res.partner.category', column1='partner_id',
                                   column2='category_id', string='Tags',
                                   domain=lambda self: self._get_category_domain(), )

    is_create_permission = fields.Boolean(compute='_compute_is_create_permission')
    mobile_normalized = fields.Char(
        string='Normalized Mobile',
        compute='_compute_mobile_normalized',
        store=True,
        index=True,
    )

    # Normalization method
    def _normalize_mobile(self, mobile):
        if not mobile:
            return False
        digits = ''.join(filter(str.isdigit, mobile))
        if not digits:
            return False
        if digits.startswith('880'):
            digits = digits[3:]
        if not digits.startswith('0'):
            digits = '0' + digits
        return digits

    @api.depends('mobile')
    def _compute_mobile_normalized(self):
        for rec in self:
            rec.mobile_normalized = rec._normalize_mobile(rec.mobile)

    @api.constrains('email', 'mobile')
    def _check_unique_email_mobile(self):
        """Prevent duplicate email or mobile across active partners."""
        for partner in self:
            # Check email uniqueness (case insensitive)
            if partner.email:
                same_email = self.search([
                    ('id', '!=', partner.id),
                    ('email', '=ilike', partner.email),
                    ('active', '=', True),
                ], limit=1)
                if same_email:
                    raise ValidationError(_(
                        "Another contact already uses this email address: %(email)s.\n"
                        "Contact: %(partner_name)s",
                        email=partner.email,
                        partner_name=same_email.display_name
                    ))

            # if partner.mobile:
            #     same_mobile = self.search([
            #         ('id', '!=', partner.id),
            #         ('mobile', '=ilike', partner.mobile),
            #         ('active', '=', True),
            #     ], limit=1)
            #     if same_mobile:
            #         raise ValidationError(_(
            #             "Another contact already uses this mobile address: %(mobile)s.\n"
            #             "Contact: %(partner_name)s",
            #             mobile=partner.mobile,
            #             partner_name=same_mobile.display_name
            #         ))

            if partner.mobile_normalized:
                same_mobile = self.search([
                    ('id', '!=', partner.id),
                    ('mobile_normalized', '=', partner.mobile_normalized),
                    ('active', '=', True),
                ], limit=1)
                if same_mobile:
                    raise ValidationError(_(
                        "Another contact already uses this mobile number: %(mobile)s.\n"
                        "Contact: %(partner_name)s",
                        mobile=partner.mobile,
                        partner_name=same_mobile.display_name
                    ))

    @api.depends('company_id')
    def _compute_is_create_permission(self):
        for rec in self:
            check_company_is_restricted = self.env['user.create.restriction'].search(
                [('company_id', '=', self.env.company.id)])
            if check_company_is_restricted:
                if check_company_is_restricted.is_given_partner_category == True:
                    if self.env.user.id in check_company_is_restricted.user_ids.ids:
                        rec.is_create_permission = True
                    else:
                        rec.is_create_permission = False
                else:
                    rec.is_create_permission = True
            else:
                rec.is_create_permission = True

    # For Create permission of Tags
    # @api.model
    # def get_view(self, view_id=None, view_type='form', **options):
    #     res = super().get_view(view_id=view_id, view_type=view_type, **options)
    #
    #     # Dynamic permission check for category_id field
    #     from lxml import etree
    #     import json
    #
    #     # Check if current user is in receive.approval.config
    #     user_id = self.env.user.id
    #     config_exists = self.env['receive.approval.config'].search_count([
    #         ('user_name', 'in', user_id),
    #         ('active', '=', True)
    #     ])
    #     # If user is in config -> can create (no_create = False)
    #     # If user is NOT in config -> cannot create (no_create = True)
    #     can_create = bool(config_exists)
    #
    #     if res.get('arch'):
    #         doc = etree.XML(res['arch'])
    #         for node in doc.xpath("//field[@name='category_id']"):
    #             # Set permissions based on user config
    #             # no_create: True = cannot create, False = can create
    #             new_options = {
    #                 'no_open': True,
    #                 'no_create': not can_create,
    #                 'no_create_edit': not can_create
    #             }
    #             node.set('options', json.dumps(new_options))
    #
    #         res['arch'] = etree.tostring(doc, encoding='unicode')
    #     return res

    # @api.constrains('mobile')
    # def _check_unique_mobile(self):
    #     """
    #     Prevent duplicate mobile numbers across partners
    #     """
    #     for rec in self:
    #         if not rec.mobile:
    #             continue
    #
    #         # mobile = rec._normalize_mobile(rec.mobile)
    #
    #         duplicate = self.search([
    #             ('id', '!=', rec.id),
    #             ('mobile', '=', rec.mobile),
    #             ('active', '=', True),
    #         ], limit=1)
    #
    #         if duplicate:
    #             raise ValidationError(_(
    #                 "The mobile number '%s' already exists for partner '%s'."
    #             ) % (rec.mobile, duplicate.display_name))

    # def _normalize_mobile(self, mobile):
    #     """
    #     Normalize mobile number to avoid format-based duplicates
    #     """
    #     return mobile.strip().replace(' ', '').replace('-', '')

    @api.model
    def name_search(self, name="", args=None, operator="ilike", limit=100):
        # First try exact mobile number match (for uploader/import)
        if name and name.strip().isdigit():
            mobile_results = self.search([
                ('mobile', '=ilike', '%' + name.strip() + '%')
            ], limit=limit).name_get()
            if mobile_results:
                return mobile_results
        
        # Make a search with default criteria
        names1 = []
        is_uploader = any([
            self.env.context.get('from_uploader'),
            self.env.context.get('import_file'),
            self.env.context.get('is_uploader'),
            self.env.context.get('upload_wizard'),
            self.env.context.get('import_type'),
            self.env.context.get('from_import'),
            self.env.context.get('in_upload'),
            self.env.context.get('default_is_import'),  # Added this
            'upload' in str(self.env.context.get('active_model', '')),  # Check if upload in model name
        ])
        if is_uploader:
            names1 = super(models.Model, self).name_search(
                name=name, args=args, operator=operator, limit=limit
            )
        # Make the other search
        names2 = []
        domain = ['|', '|', '|', '|', ("name", "=ilike", '%' + name + "%"), ("mobile", "=ilike", '%' + name + '%'),
                      ("email", "=ilike", '%' + name + '%'), ("phone", "=ilike", '%' + name + '%'), ("cin_number", "=ilike", '%' + name + '%')]
        if args:
            domain.extend(list(args))
        names2 = self.search(domain, limit=limit).name_get()
        # Merge both results
        return list(set(names1) | set(names2))[:limit]

    def name_get(self):
        res = []
        for ou in self:
            name = ou.name
            # if ou.mobile and self.env.context.get('default_is_so_form') or self.env.context.get(
            #         'is_pickup_delivery_req_form') or self.env.context.get('default_is_courier_form'):
            is_uploader = any([
                self.env.context.get('from_uploader'),
                self.env.context.get('import_file'),
                self.env.context.get('is_uploader'),
                self.env.context.get('upload_wizard'),
                self.env.context.get('import_type'),
                self.env.context.get('from_import'),
                self.env.context.get('in_upload'),
                self.env.context.get('default_is_import'),  # Added this
                'upload' in str(self.env.context.get('active_model', '')),  # Check if upload in model name
            ])
            if not is_uploader:
                if ou.cin_number and ou.mobile:
                    name = "[{}] {} [{}]".format(ou.cin_number, name, ou.mobile)
                elif ou.cin_number:
                    name = "[{}] {}".format(ou.cin_number, name)
                elif ou.mobile:
                    name = "{} [{}]".format(name, ou.mobile)
                else:
                    name = "{}".format(name)
                res.append((ou.id, name))
        return res

    @api.model
    def create(self, vals_list):
        results = super(PartnerInherit, self).create(vals_list)
        for rec in results:
            # Validate mobile number
            # rec._check_mobile_validity()

            # Auto-assign category if permission allows
            if rec.is_create_permission:
                if not rec.category_id:
                    category_id = self.env['res.partner.category'].search([
                        ('is_end_user', '=', True),
                        ('active', '=', True)
                    ], limit=1)
                    if category_id:
                        rec.write({'category_id': category_id.id})

            # Sync category_id with current user's partner_category_ids (For create permission of tags)
            # if rec.category_id:
            #     current_user = self.env.user
            #     # Get current categories assigned to the user
            #     user_categories = current_user.partner_category_ids
            #     # Get new categories from the partner that user doesn't have
            #     new_categories = rec.category_id - user_categories
            #     if new_categories:
            #         # Add new categories to user's allowed categories
            #         current_user.write({
            #             'partner_category_ids': [(4, cat.id) for cat in new_categories]
            #         })
        return results

    # ---------------------- #
    #          Write         #
    # ---------------------- #
    def write(self, vals):
        res = super(PartnerInherit, self).write(vals)

        # Validate mobile number
        # self._check_mobile_validity()

        # Permission check logic
        check_company_is_restricted = self.env['user.create.restriction'].search([
            ('company_id', '=', self.env.company.id)
        ], limit=1)

        if check_company_is_restricted:
            if check_company_is_restricted.is_given_partner_category:
                if self.env.user.id not in check_company_is_restricted.user_ids.ids:
                    raise ValidationError(_('You do not have permission to give tags!'))

        # Sync category_id with current user's partner_category_ids when category_id is updated
        if 'category_id' in vals:
            for rec in self:
                if rec.category_id:
                    current_user = self.env.user
                    # Get current categories assigned to the user
                    user_categories = current_user.partner_category_ids
                    # Get new categories from the partner that user doesn't have
                    new_categories = rec.category_id - user_categories
                    if new_categories:
                        # Add new categories to user's allowed categories
                        current_user.write({
                            'partner_category_ids': [(4, cat.id) for cat in new_categories]
                        })

        return res

    # @api.constrains('mobile')
    # def _check_mobile_validity(self):
    #     """
    #     Validate Bangladeshi mobile number format and prevent duplicates
    #     across all variants (+88 / 88 / 0).
    #     """
    #     for record in self:
    #         mobile = record.mobile.strip() if record.mobile else ''
    #         k = record.id
    #         # Check if only digits and optional + at start
    #         if mobile != '' and not re.match(r'^\+?\d+$', mobile):
    #             raise ValidationError(_("Mobile number must contain only digits (and optional leading +)."))
    #
    #         normalized = self._normalize_bd_mobile(mobile)
    #         # if mobile != '' and not normalized:
    #         #     raise ValidationError(_("Invalid Bangladeshi mobile number format. "
    #         #                             "Valid examples: 01915245574, +8801915245574."))
    #
    #         # Search for duplicates ignoring country code variations
    #         existing_partner = self.search([
    #             ('id', '!=', record.id),
    #             ('mobile', '!=', False)
    #         ])
    #
    #         if mobile != '':
    #             for partner in existing_partner:
    #                 if self._normalize_bd_mobile(partner.mobile) == normalized:
    #                     raise ValidationError(_(
    #                         "This mobile number (%s) already exists for another contact (%s)."
    #                     ) % (mobile, partner.display_name))

    def _normalize_bd_mobile(self, mobile):
        """
        Normalize BD mobile numbers to a standard 11-digit format (without +88 or 88).
        Returns normalized string or False if invalid.
        Examples:
            +8801915245574 → 01915245574
            8801915245574  → 01915245574
            01915245574    → 01915245574
        """
        # Remove spaces and symbols
        mobile = re.sub(r'[^\d+]', '', mobile)

        # Remove leading + if exists
        if mobile.startswith('+'):
            mobile = mobile[1:]

        # Remove leading 88 if exists
        if mobile.startswith('88'):
            mobile = mobile[2:]

        # Must start with 01 and be 11 digits long
        if not re.match(r'^01\d{9}$', mobile):
            return False

        return mobile

    def _get_category_domain(self):
        """Restrict domain only for new records (no id yet)."""
        # If we're creating a new contact (no id exists for any record)
        if not any(self.ids):
            return [('id', 'in', self.env.user.partner_category_ids.ids)]
        # Existing contact → show all categories
        return []


class InheritPartnerCategory(models.Model):
    _inherit = 'res.partner.category'

    is_end_user = fields.Boolean(default=False, string='Is End User')