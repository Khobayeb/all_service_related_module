from odoo import models, fields,api
from datetime import datetime

class PriceQueryChat(models.Model):
    _name = 'price.query.chat'
    _description = 'Price Query Chat'
    _rec_name = "name"

    name = fields.Char(string="Name")
    pq_no = fields.Many2one('usl.purchase.requisition',string="PQ NO.")
    default_product_id = fields.Many2many('product.product','pquery_product_rel')
    product_id = fields.Many2one('product.product', string="Product", domain="[('id', 'in', default_product_id)]")
    state = fields.Selection([
        ('open', 'Open'),
        ('closed_with_price', 'Closed With Price'),
        ('closed_without_price', 'Closed Without Price')], string="State")
    created_by = fields.Many2one('res.users', string="Created By", default=lambda self: self.env.uid)
    date_time = fields.Datetime(string="Date Time", default=lambda self: fields.Datetime.now())
    closed_date_time = fields.Datetime(string="Closed Date Time", readonly=True)
    diagnosis_repair_id = fields.Many2one('diagnosis.repair', string="Diagnosis Repair")
    service_order_id = fields.Many2one('field.service', string="Service Order",
                                       related='diagnosis_repair_id.order_id', store=False, readonly=True)
    message_ids = fields.One2many('price.query.chat.message','chat_id',string="message id")


    @api.onchange('state')
    def _onchange_state(self):
        """Update closed_date_time when state changes"""
        if self.state in ('open', 'closed_with_price', 'closed_without_price'):
            self.closed_date_time = fields.Datetime.now()

    @api.onchange('diagnosis_repair_id')
    def _onchange_diagnosis_repair_id(self):
        if self.diagnosis_repair_id:
            add_parts = self.diagnosis_repair_id.add_part_line
            self.default_product_id = add_parts.mapped('part_id').ids
            self.state = 'open'
            self.closed_date_time = fields.Datetime.now()
        else:
            self.default_product_id = [(6, 0, [])]

    def write(self, vals):
        """Update closed_date_time when state changes in write"""
        if 'state' in vals and vals['state'] in ('open', 'closed_with_price', 'closed_without_price'):
            vals['closed_date_time'] = fields.Datetime.now()
        return super(PriceQueryChat, self).write(vals)

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') in ('New', False):
            last_record = self.search([
                ('name', '!=', False),
                ('name', 'like', 'PQCM%')
            ], order='name desc', limit=1)

            if last_record:
                try:
                    last_number = int(last_record.name[4:])
                    new_number = last_number + 1
                except (ValueError, IndexError, AttributeError):
                    new_number = 1
            else:
                new_number = 1

            vals['name'] = 'PQCM' + str(new_number).zfill(6)

        # Set closed_date_time if state is set during create
        if vals.get('state') in ('open', 'closed_with_price', 'closed_without_price'):
            vals['closed_date_time'] = fields.Datetime.now()

        record = super(PriceQueryChat, self).create(vals)

        log_data = self.env['service.transaction.log'].sudo().search([
            ('service_order_id', '=', record.diagnosis_repair_id.order_id.id),
            ('service_type', '=', record.diagnosis_repair_id.order_id.service_type.id)
        ])

        for log in log_data:
            if log.parts_query_no:
                log.write({'parts_query_no': log.parts_query_no + ', ' + record.name})
            else:
                log.write({'parts_query_no': record.name})


        return record




class PriceQueryChatMessage(models.Model):
    _name = 'price.query.chat.message'
    _description = 'Chat Message'
    _order = 'create_date desc'

    chat_id = fields.Many2one('price.query.chat',string="")
    sender_id = fields.Many2one('res.users', string="Sender", default=lambda self: self.env.user)
    content = fields.Text(string="Message", required=True)
    create_date = fields.Datetime(string="Date", default=fields.Datetime.now)
    attachment = fields.Binary(
        string="Upload File",
        help="Upload your document here",
        attachment=True,
    )
    attachment_filename = fields.Char(string="Filename")

    def download_attachment(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{self._name}/{self.id}/attachment/{self.attachment_filename}?download=true',
            'target': 'new',
        }

    @api.model
    def create(self, vals):
        message = super(PriceQueryChatMessage, self).create(vals)

        # Fetch chat record
        chat = self.env['price.query.chat'].browse(vals.get('chat_id'))

        # Find users to notify (modify the logic to target the right users)
        # users_to_notify = self.env['res.users'].search([
        #     '|',
        #     ('groups_id', 'in', [self.env.ref('usl_service_erp.group_procurement_price').id]),
        #     ('id', '=', chat.created_by.id)
        # ])

        # Create notification records
        self.env['custom.notification'].create_notification(
            # branch_id=users_to_notify.ids,
            branch_id=self.env.user.branch_id.id,
            message=f"Price Query in {chat.service_order_id.order_no} on {chat.diagnosis_repair_id.name}: {message.content}",
            res_model='price.query.chat',
            res_id=chat.id
        )

        return message

    # def _remove_notification(self):
    #     notification = self.env['custom.notification'].search([
    #         ('res_model', '=', 'price.query.chat'),
    #         ('res_id', '=', self.id)
    #     ])
    #     notification.unlink()
