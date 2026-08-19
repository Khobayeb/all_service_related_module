from odoo import models, fields, api, _
from odoo.exceptions import AccessError, UserError, ValidationError
from datetime import date
from datetime import datetime
import requests, re





class InheritCompetitiveStatement(models.Model):
    _inherit = 'competitive.statement'

    competitive_statement_line_readonly= fields.Boolean(string="Competitive Statement Line Readonly", compute="_compute_is_lines_readonly")
    def _compute_is_lines_readonly(self):
        for rec in self:
            if rec.is_from_add_part and any(line.select_quotation for line in rec.competitive_line_ids):
                rec.competitive_statement_line_readonly = True
            else:
                rec.competitive_statement_line_readonly = False


    def compute_show_create_btn(self):
        super(InheritCompetitiveStatement,self).compute_show_create_btn()
        if self.requisition_id.part_line_id:
            exists_po = self.env['purchase.order'].search([('origin', '=', self.name)])
            # exists_fpo = self.env['foreign.purchase.order'].search([('origin', '=', self.name)])
            # if any(line.select_quotation for line in self.competitive_line_ids) and not exists_po and not exists_fpo:
            if any(line.select_quotation for line in self.competitive_line_ids) and not exists_po:
                self.show_create_btn = True
            else:
                self.show_create_btn = False


    def approve_button(self):
        res = super(InheritCompetitiveStatement, self).approve_button()
        for rec in self:
            record = self.env['line.transaction.log'].search([('transaction_type','=ilike','price_query%'),
                                                               ('transaction_id','=',rec.requisition_id.part_line_id.id)])
            if record:
                record.write({
                'approve_by': self.env.user.id,
                'approve_date': fields.Datetime.today(),
            })
            return res

    # is_sent_to_approval_show = fields.Boolean(compute="_set_is_sent_to_approval_show", default=False)
    # diagnosis_repair_id = fields.Many2one('diagnosis.repair',string="Diagnosis Repair")
    @api.depends('competitive_line_ids')
    def _set_is_sent_to_approval_show(self):
        for rec in self:
            if rec.competitive_line_ids:
                if any(line.approve_button == True for line in rec.competitive_line_ids):
                    rec.is_sent_to_approval_show = True
                else:
                    rec.is_sent_to_approval_show = False
            else:
                rec.is_sent_to_approval_show = False

    # def competitive_statement_sent_to_approval(self):
    #     for rec in self:
    #         if rec.requisition_id:
    #             part_line_id = rec.requisition_id.part_line_id

    class InheritCompetitiveStatementLine(models.Model):
        _inherit = 'competitive.statement.line'

        diagnosis_repair_id = fields.Many2one('diagnosis.repair', string="Diagnosis Repair")
        select_quotation = fields.Boolean('Select Quotation',default=False)
        is_sent_to_email_show = fields.Boolean( default=False, compute="_set_is_sent_to_email_show")
        is_show_approve_btn = fields.Boolean(default=False)
        is_show_denied_btn = fields.Boolean(default=False)
        service_order_id = fields.Many2one('field.service',related="diagnosis_repair_id.order_id", string="Service Order")

        # @api.depends('is_show_approve_btn','is_show_denied_btn')
        def _set_is_sent_to_email_show(self):
            for res in self:
                if  not res.is_show_approve_btn and not res.is_show_denied_btn and res.select_quotation == False:
                    res.is_sent_to_email_show = True
                else:
                    res.is_sent_to_email_show = False

        def action_sent_email_to_customer(self):
            # if self.select_quotation:
            user = self.env.user
            self._send_sms('price_query')
            self.env['custom.notification'].create_notification(
                # user_ids=user.ids,
                branch_id=self.env.user.branch_id.id,
                message=f"A Quotation is Created For {self.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.order_id.order_no}",
                res_model='diagnosis.repair',
                res_id=self.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.id
            )


            # self.env['mail.message'].create({
            #     'message_type': 'notification',
            #     'body': 'Email has been successfully sent to the customer.',
            #     'subject': 'Email Sent',
            #     'model': self._name,  # Links the message to the current model
            #     'res_id': self.id,  # Links the message to the current record
            #     'notification_ids': [(0, 0, {
            #         'res_partner_id': self.requisition_id.part_line_id.diagnosis_id.customer.user_id.employee_id,  # Notify the current user
            #         'notification_type': 'inbox'  # Shows it in the notification button
            #     })],
            # })

            self.is_show_approve_btn = True
            self.is_show_denied_btn = True
            self.is_sent_to_email_show = False
            for rec in self:
                repair_status = self.env['repair.status'].search([
                    ('repair_status', '=ilike', 'Waiting for Customer Consent%')
                ])
                rec.diagnosis_repair_id.repair_status_id = repair_status.id

        def action_after_approved(self):
            # if self.select_quotation:
            # self.is_show_approve_btn = False
            # self.is_show_denied_btn = False
            # self.is_sent_to_email_show = False
            log_data = self.env['service.transaction.log'].sudo().search([
                ('service_order_id', '=', self.diagnosis_repair_id.order_id.id),('service_type','=',self.diagnosis_repair_id.order_id.service_type.id)
            ])
            for log in log_data:
                current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if log.customer_consent_date_time:
                    log.customer_consent_date_time += '| ' + current_time
                else:
                    log.customer_consent_date_time = current_time



            self.select_quotation = True
            for line in self.competitive_statement_id.competitive_line_ids:
                self.is_show_approve_btn = False
                self.is_show_denied_btn = False
                self.is_sent_to_email_show = False
                if line.id != self.id:
                    line.approve_button = False
            self.competitive_statement_id.requisition_id.part_line_id.write({'pq_state':'confirmed'})
            # all_pq_part = line.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.add_part_line.mapped('pq_state')
            part_line = self.competitive_statement_id.requisition_id.part_line_id
            if part_line.pq_state == 'confirmed' and part_line.pq_state != 'cancel':
                # Get the symptom from this single part_line_id
                part_line_symptom = part_line.symptom_id

                # Find diagnosis repair lines that match this symptom
                diagnosis_repair_lines = part_line.diagnosis_id.diagnosis_repair_lines_ids.filtered(lambda line: line.symptoms == part_line_symptom)
                # Set customer_confirmation only for lines with matching symptoms
                diagnosis_repair_lines.write({'customer_confirmation': 'confirmed'})
                # For Repair Status Change to Under Repair
                # self.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.diagnosis_repair_lines_ids.write({'customer_confirmation': 'confirmed'})
                # For Repair Status Change to Under Repair
                # rp_id = self.env['repair.status'].search([('repair_status', '=ilike', 'Under Repair')]).id
                # self.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.repair_status_id = rp_id
            for rec in self:
                repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Part In Transit%'), ('transection_type', '=',
                                                                       self.env['transection.type'].search([(
                                                                           'name',
                                                                           '=ilike',
                                                                           'Part In Transit%')]).id)])
                rec.diagnosis_repair_id.repair_status_id = repair_status.id

        def action_after_denied(self):
            for rec in self:
                rec.is_show_approve_btn = False
                rec.is_show_denied_btn = False
                rec.is_sent_to_email_show = False
                rec.approve_button = False
                quotation_lines =  rec.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.all_quotation_lines.filtered(lambda x:x.requisition_no == rec.competitive_statement_id.requisition_id.name)
                # for line in quotation_lines:
                #     if line.requisition_no == rec.competitive_statement_id.requisition_id.requisition_no:
                # if all(not line.is_show_approve_btn and not line.is_show_denied_btn and not line.is_sent_to_email_show and not line.select_quotation for line in quotation_lines):
                if quotation_lines:
                    rec.competitive_statement_id.requisition_id.part_line_id.write({'pq_state':'cancel'})
                    # rec.competitive_statement_id.requisition_id.part_line_id.diagnosis_id.diagnosis_repair_lines_ids.write(
                    #     {'customer_confirmation': 'cancelled'})
                    part_line = self.competitive_statement_id.requisition_id.part_line_id
                    if part_line.pq_state != 'confirmed' and part_line.pq_state == 'cancel':
                        # Get the symptom from this single part_line_id
                        part_line_symptom = part_line.symptom_id

                        # Find diagnosis repair lines that match this symptom
                        diagnosis_repair_lines = part_line.diagnosis_id.diagnosis_repair_lines_ids.filtered(lambda line: line.symptoms == part_line_symptom)
                        # Set customer_confirmation only for lines with matching symptoms
                        diagnosis_repair_lines.write({'customer_confirmation': 'cancelled'})
                repair_status = self.env['repair.status'].search(
                    [('repair_status', '=ilike', 'Under Diagnosis%'), ('transection_type', '=',
                                                                       self.env['transection.type'].search([(
                                                                           'name',
                                                                           '=ilike',
                                                                           'Under Diagnosis%')]).id)])
                rec.diagnosis_repair_id.repair_status_id = repair_status.id

        def _send_sms(self, source):
            sms_config = self.env['sms.conf'].search(
                [('state', '=', 'active'), ('event', '=', source), ('type', '=', 'sms'),
                 ('company_id', '=', self.env.company.id)])
            if sms_config:
                api_url = sms_config.sms_api_url
                mobile_number = self.diagnosis_repair_id.customer.user_id.mobile
                pattern = r"^(?:\+8801[3-9]\d{8}|01[3-9]\d{8})$"
                error_log = ''
                if not mobile_number:
                    error_log += "The CAM does not have a valid mobile number saved in the ERP "
                if mobile_number and re.fullmatch(pattern, mobile_number) == None:
                    error_log += "The CAM number is invalid "
                message = sms_config.message_box_sms.format(
                    so_number=self.diagnosis_repair_id.order_id.order_no,
                    product=self.product_id.product_tmpl_id.name,
                    qty = self.product_qty,
                    unit_price = "{:,.2f}".format(self.sales_price),

                )
                formatted_url = api_url.format(mobile_number, message)
                try:
                    response = requests.get(formatted_url)
                    erp_send_status = 'ok'
                    response_data = response.json()
                    api_response = ''
                    if response.status_code == 200:
                        api_response = response_data.get('success_message')
                    elif response.status_code != 200:
                        api_response = response_data.get('error_message')
                except requests.RequestException as e:
                    error_log = e

                self.env['so.sms.log'].create({
                    'service_order_id': self.diagnosis_repair_id.order_id.id,
                    'source': source,
                    'transaction': self.diagnosis_repair_id.order_id,
                    'customer_id': self.diagnosis_repair_id.customer.user_id.id,
                    'mobile': mobile_number,
                    'message_body': message,
                    'erp_sent_status': erp_send_status,
                    'response_api': api_response,
                    'error_log': error_log,
                    'sms_sent_datetime': fields.Datetime.now(),
                    'created_by': self.env.user.id,
                })

            else:
                return
