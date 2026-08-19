from email.policy import default

from odoo import api, fields, models, _
import datetime
from odoo.exceptions import ValidationError, UserError

class OnsiteSoTransfer(models.Model):
    _name = 'onsite.so.transfer'
    _description = 'Onsite SO Transfer'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'

    name = fields.Char(readonly=True, default=lambda self: _('New'), string="Reference")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted_for_approval', 'Submitted For Approval'),
        ('approved', 'Approved'),
        ('cancel', 'Cancelled')
    ], string="Status",default='draft',tracking=True)

    dest_type = fields.Selection([
        # ('branch', 'Branch'),
        ('department', 'Department')

    ], string="Destination Type",default='department')
    source_department = fields.Many2one('operating.unit', string="Source Department")
    dest_department = fields.Many2one('operating.unit', string="Destination Department")
    branch_id = fields.Many2one('res.branch',default=lambda self: self._get_branch(), domain=lambda self: self._get_branch_domain()) #
    transfer_to_branch = fields.Many2one('res.branch', default=lambda self: self._get_branch(), domain=lambda self: self._get_branch_domain())
    service_order_ids = fields.Many2many('field.service',  'onsite_so_transfer_field_service_rel','onsite_so_transfer_id','field_service_id', string="Service Order", ondelete='cascade', domain="[('repair_status1.is_transfer', '=', True),('service_type.is_onsite', '=', True),('branch_name', '=',branch_id)]") #
    onsite_service_transfer_id = fields.One2many('onsite.so.transfer.line','onsite_so_transfer_id','Onsite SO Transfer')
    contact_id = fields.Many2one('res.partner', string="Contact")
    remark = fields.Char(string="Remark")
    receive_approve = fields.Boolean(compute='_transfer_receive_approve', string='approve', default=False)

    def _get_branch_domain(self):
        if self.env.user.id:
            user_branches = self.env.user.branch_ids
            return [('id', 'in', user_branches.ids)]

    def _get_branch(self):
        if self.env.user.id:
            user_branch = self.env.user.branch_id
            if user_branch:
                return user_branch.id
            else:
                return False

    @api.model
    def create(self, vals):
        # if 'dest_type' in vals.keys() and vals.get('dest_type') == 'branch' in vals.keys():
        #     if self.transfer_to_branch.id == self.branch_id.id:
        #         raise ValidationError("The source branch and destination branch cannot be the same. Please select a different destination branch!")
        if 'dest_type' in vals.keys() and vals.get('dest_type') == 'department':
            if self.transfer_to_branch.id != self.branch_id.id:
                raise ValidationError("Department transfers are only allowed within the same branch. Please select the same branch as the source branch.!")
        res = super(OnsiteSoTransfer, self).create(vals)
        if vals.get('name', ('New')) == ('New'):
            val = self.env['ir.sequence'].next_by_code('onsite.so.transfer') or _('New')
            res.name = val
        return res

    @api.onchange('service_order_ids')
    def _onchange_service_order_ids(self):
        self.onsite_service_transfer_id = [(5, 0, 0)]
        lines = []

        for order in self.service_order_ids:
                lines.append((0, 0, {
                    'order_id': order.id,
                    'product_id': order.product_id.id,
                    'department_id': order.departments,
                    'repair_status_id': order.repair_status1.id,
                    'quantity': 1,
                }))

        self.onsite_service_transfer_id = lines

    def btn_submit(self):
        for rec in self:
            if not rec.dest_type:
                raise ValidationError(_("Please select the Destination Type."))

            if not rec.service_order_ids:
                raise ValidationError(_("Please select at least one Service Order."))

            if not rec.onsite_service_transfer_id:
                raise ValidationError(_("No transfer items found. Please select Service Orders first."))

            rec.state = 'submitted_for_approval'

    def btn_approved(self):
        for rec in self:
            if rec.state != 'submitted_for_approval':
                raise ValidationError(_("Only submitted transfers can be approved."))
            values = {}

            if rec.dest_type == 'department':
                values['current_department'] = rec.dest_department.id

            # elif rec.dest_type == 'branch':
            #     values.update({
            #         'branch_name': rec.transfer_to_branch.id,
            #         'current_department': rec.dest_department.id,
            #     })

            if values:
                rec.service_order_ids.write(values)

            rec.state = 'approved'

    def btn_cancel(self):
        for rec in self:
            if rec.state == 'approved':
                raise ValidationError(_("An approved transfer cannot be cancelled.") )
            rec.state = 'cancel'

    @api.depends('contact_id', 'transfer_to_branch', 'dest_department')
    def _transfer_receive_approve(self):
        current_user = self.env.user
        for rec in self:
            approve = False

            # ✅ Condition 1: partner_id exists → only for that partner's linked user
            if rec.contact_id and rec.contact_id.user_ids:
                if current_user in rec.contact_id.user_ids:
                    approve = True

            # ✅ Condition 2: otherwise, check approval config for logged-in user
            elif rec.transfer_to_branch and rec.dest_department:
                configs = self.env['receive.approval.config'].search([
                    ('user_branch', '=', rec.transfer_to_branch.id),
                    ('active', '=', True)
                ])
                for config in configs:
                    if current_user in config.user_name:
                        if rec.dest_department in current_user.operating_unit_ids:
                            approve = True
                            break

            rec.receive_approve = approve

class OnsiteSoTransferLine(models.Model):
    _name = 'onsite.so.transfer.line'
    _description = 'SO Transfer'

    onsite_so_transfer_id = fields.Many2one('onsite.so.transfer')
    product_id = fields.Many2one('product.product', string="Product")
    department_id = fields.Many2one('operating.unit', string="Department")
    order_id = fields.Many2one('field.service', string="Order")
    repair_status_id = fields.Many2one('repair.status', string="Status")
    quantity = fields.Float(string="Quantity")

    def unlink(self):
        for rec in self:
            if rec.onsite_so_transfer_id.state in ('approved', 'cancel'):
                raise UserError(_("You cannot delete transfer items after the transfer has been approved or cancelled."))
        return super().unlink()

