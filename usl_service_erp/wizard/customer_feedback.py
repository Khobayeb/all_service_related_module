# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import UserError

CSAT_RATING_SELECTION = [
    ('1', '1 - Very Bad'),
    ('2', '2 - Bad'),
    ('3', '3 - Average'),
    ('4', '4 - Good'),
    ('5', '5 - Very Good'),
]

QA_STATUS_LABELS = {
    'pending': 'Pending',
    'progress': 'In Progress',
    'complete': 'Complete',
    'cancel': 'Cancelled',
    'qa_return': 'QA Return',
}

RATING_QUESTION_CODES = ('informed', 'attitude', 'technical', 'time', 'ownership')


class CsatCustomerFeedback(models.Model):
    _name = 'csat.customer.feedback'
    _description = 'Customer Feedback Form'
    _rec_name = 'order_no'

    so_id = fields.Many2one('field.service', string='SO Number',domain="[('repair_status1', 'not in', [50,31,49,46,29,28])]")
    order_no = fields.Char(string='Order No', readonly=True)
    show_feedback = fields.Boolean(string='Show Feedback', default=False)

    dealer_customer = fields.Char(string='Dealer/Customer', readonly=True)
    company_name = fields.Char(string='Company Name', readonly=True)
    customer_name = fields.Char(string='Customer Name', readonly=True)
    phone_number = fields.Char(string='Phone Number', readonly=True)
    mobile_number = fields.Char(string='Mobile Number', readonly=True)
    email = fields.Char(string='Email', readonly=True)
    address = fields.Char(string='Address', readonly=True)

    order_date = fields.Datetime(string='Order Date', readonly=True)
    purchase_date = fields.Date(string='Purchase Date', readonly=True)
    delivery_date = fields.Date(string='Delivery Date', readonly=True)
    log_by = fields.Char(string='Log By', readonly=True)
    service_type = fields.Char(string='Service Type', readonly=True)
    branch_name = fields.Char(string='Branch', readonly=True)

    product_line_ids = fields.One2many(
        'csat.customer.feedback.line', 'feedback_id', string='Service Product Information'
    )
    consumption_line_ids = fields.One2many(
        'csat.customer.feedback.consumption', 'feedback_id', string='Consumption Part'
    )
    failure_description = fields.Text(string='Product Failure Description', readonly=True)
    reasons = fields.Text(string='Reasons', readonly=True)

    claim_customer_user = fields.Char(string='Customer/User')
    claim_issue_description = fields.Text(string='Issue Description')
    claim_date = fields.Date(string='Date')
    claim_ticket_number = fields.Char(string='Ticket Number')
    claim_order_number = fields.Char(string='Order Number')

    assign_line_ids = fields.One2many(
        'csat.customer.feedback.assign', 'feedback_id', string='Assign Details'
    )

    rating_informed = fields.Selection(CSAT_RATING_SELECTION, string='Rating')
    rating_attitude = fields.Selection(CSAT_RATING_SELECTION, string='Rating')
    rating_technical = fields.Selection(CSAT_RATING_SELECTION, string='Rating')
    rating_time = fields.Selection(CSAT_RATING_SELECTION, string='Rating')
    rating_ownership = fields.Selection(CSAT_RATING_SELECTION, string='Rating')
    feedback_email = fields.Char(string='Feedback Email')

    rating_informed_cb_1 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_informed_cb_1')
    rating_informed_cb_2 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_informed_cb_2')
    rating_informed_cb_3 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_informed_cb_3')
    rating_informed_cb_4 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_informed_cb_4')
    rating_informed_cb_5 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_informed_cb_5')
    rating_attitude_cb_1 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_attitude_cb_1')
    rating_attitude_cb_2 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_attitude_cb_2')
    rating_attitude_cb_3 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_attitude_cb_3')
    rating_attitude_cb_4 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_attitude_cb_4')
    rating_attitude_cb_5 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_attitude_cb_5')
    rating_technical_cb_1 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_technical_cb_1')
    rating_technical_cb_2 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_technical_cb_2')
    rating_technical_cb_3 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_technical_cb_3')
    rating_technical_cb_4 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_technical_cb_4')
    rating_technical_cb_5 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_technical_cb_5')
    rating_time_cb_1 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_time_cb_1')
    rating_time_cb_2 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_time_cb_2')
    rating_time_cb_3 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_time_cb_3')
    rating_time_cb_4 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_time_cb_4')
    rating_time_cb_5 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_time_cb_5')
    rating_ownership_cb_1 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_ownership_cb_1')
    rating_ownership_cb_2 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_ownership_cb_2')
    rating_ownership_cb_3 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_ownership_cb_3')
    rating_ownership_cb_4 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_ownership_cb_4')
    rating_ownership_cb_5 = fields.Boolean(compute='_compute_rating_checkboxes', inverse='_inverse_rating_ownership_cb_5')

    @api.depends(
        'rating_informed', 'rating_attitude', 'rating_technical',
        'rating_time', 'rating_ownership',
    )
    def _compute_rating_checkboxes(self):
        for rec in self:
            for question in RATING_QUESTION_CODES:
                rating_value = rec[f'rating_{question}']
                for digit in range(1, 6):
                    rec[f'rating_{question}_cb_{digit}'] = rating_value == str(digit)

    def _inverse_rating_checkbox(self, question, digit):
        checkbox_field = f'rating_{question}_cb_{digit}'
        rating_field = f'rating_{question}'
        for rec in self:
            if rec[checkbox_field]:
                rec[rating_field] = str(digit)

    def _inverse_rating_informed_cb_1(self):
        self._inverse_rating_checkbox('informed', 1)

    def _inverse_rating_informed_cb_2(self):
        self._inverse_rating_checkbox('informed', 2)

    def _inverse_rating_informed_cb_3(self):
        self._inverse_rating_checkbox('informed', 3)

    def _inverse_rating_informed_cb_4(self):
        self._inverse_rating_checkbox('informed', 4)

    def _inverse_rating_informed_cb_5(self):
        self._inverse_rating_checkbox('informed', 5)

    def _inverse_rating_attitude_cb_1(self):
        self._inverse_rating_checkbox('attitude', 1)

    def _inverse_rating_attitude_cb_2(self):
        self._inverse_rating_checkbox('attitude', 2)

    def _inverse_rating_attitude_cb_3(self):
        self._inverse_rating_checkbox('attitude', 3)

    def _inverse_rating_attitude_cb_4(self):
        self._inverse_rating_checkbox('attitude', 4)

    def _inverse_rating_attitude_cb_5(self):
        self._inverse_rating_checkbox('attitude', 5)

    def _inverse_rating_technical_cb_1(self):
        self._inverse_rating_checkbox('technical', 1)

    def _inverse_rating_technical_cb_2(self):
        self._inverse_rating_checkbox('technical', 2)

    def _inverse_rating_technical_cb_3(self):
        self._inverse_rating_checkbox('technical', 3)

    def _inverse_rating_technical_cb_4(self):
        self._inverse_rating_checkbox('technical', 4)

    def _inverse_rating_technical_cb_5(self):
        self._inverse_rating_checkbox('technical', 5)

    def _inverse_rating_time_cb_1(self):
        self._inverse_rating_checkbox('time', 1)

    def _inverse_rating_time_cb_2(self):
        self._inverse_rating_checkbox('time', 2)

    def _inverse_rating_time_cb_3(self):
        self._inverse_rating_checkbox('time', 3)

    def _inverse_rating_time_cb_4(self):
        self._inverse_rating_checkbox('time', 4)

    def _inverse_rating_time_cb_5(self):
        self._inverse_rating_checkbox('time', 5)

    def _inverse_rating_ownership_cb_1(self):
        self._inverse_rating_checkbox('ownership', 1)

    def _inverse_rating_ownership_cb_2(self):
        self._inverse_rating_checkbox('ownership', 2)

    def _inverse_rating_ownership_cb_3(self):
        self._inverse_rating_checkbox('ownership', 3)

    def _inverse_rating_ownership_cb_4(self):
        self._inverse_rating_checkbox('ownership', 4)

    def _inverse_rating_ownership_cb_5(self):
        self._inverse_rating_checkbox('ownership', 5)

    @api.onchange('so_id')
    def _onchange_so_id(self):
        self.show_feedback = False
        self.order_no = False
        self.dealer_customer = False
        self.company_name = False
        self.customer_name = False
        self.phone_number = False
        self.mobile_number = False
        self.email = False
        self.address = False
        self.order_date = False
        self.purchase_date = False
        self.delivery_date = False
        self.log_by = False
        self.service_type = False
        self.branch_name = False
        self.product_line_ids = [(5, 0, 0)]
        self.consumption_line_ids = [(5, 0, 0)]
        self.failure_description = False
        self.reasons = False
        self.claim_customer_user = False
        self.claim_issue_description = False
        self.claim_date = False
        self.claim_ticket_number = False
        self.claim_order_number = False
        self.assign_line_ids = [(5, 0, 0)]
        self.rating_informed = False
        self.rating_attitude = False
        self.rating_technical = False
        self.rating_time = False
        self.rating_ownership = False
        self.feedback_email = False

    def _get_part_no(self, product):
        if not product:
            return False
        part_number = product.part_number_id or product.product_tmpl_id.part_number_id
        return part_number.name if part_number else False

    def _format_qa_status(self, qa_status):
        if not qa_status:
            return False
        return QA_STATUS_LABELS.get(qa_status, qa_status.replace('_', ' ').title())

    def _compute_assign_days(self, assign_date, delivery_date):
        if not assign_date or not delivery_date:
            return 0
        assign_d = fields.Datetime.to_datetime(assign_date)
        delivery_d = fields.Datetime.to_datetime(delivery_date)
        return max((delivery_d.date() - assign_d.date()).days, 0)

    def _get_qa_name(self, so, diagnosis_line):
        if diagnosis_line:
            qa_assign = self.env['assign.qa.engineer.line'].search([
                ('order_id', '=', so.id),
                ('diagnosis_repair_line_id', '=', diagnosis_line.id),
                ('engineer_name', '!=', False),
            ], limit=1)
            if qa_assign.engineer_name:
                return qa_assign.engineer_name.name
        qa = self.env['quality.assurance'].search([('order_id', '=', so.id)], limit=1)
        if qa and qa.assigne_qa_engnr_ids:
            return ', '.join(qa.assigne_qa_engnr_ids.mapped('name'))
        return False

    def _get_qa_details(self, diagnosis_line):
        if not diagnosis_line:
            return self.env['quality.assurance.details.lines']
        return self.env['quality.assurance.details.lines'].search([
            ('diagnosis_repair_lines_id', '=', diagnosis_line.id),
        ], order='id desc', limit=1)

    def _format_onsite_board_status(self, board):
        if not board or not board.state:
            return False
        state_labels = {
            'draft': 'Draft',
            'in_progress': 'In Progress',
            'job_start': 'Job Start',
            'delivered': 'Job Complete',
            'cancelled': 'Cancelled',
        }
        return state_labels.get(board.state, board.state.replace('_', ' ').title())

    def _get_onsite_eng_delivery(self, onsite_line):
        board = self.env['onsite.engr.board'].search([
            ('assign_line_id', '=', onsite_line.id),
        ], limit=1)
        if board and board.state == 'delivered':
            return board.write_date
        return False

    def _append_csc_assign_lines(self, lines, so):
        assign_details = self.env['assign.engineer.details'].search(
            [('order_id', '=', so.id)], order='id asc'
        )
        for assign in assign_details:
            for assign_line in assign.assign_engineer_lines_ids:
                if not assign_line.engineer_name:
                    continue
                diagnosis_line = assign_line.diagnosis_repair_line_id
                qa_details = self._get_qa_details(diagnosis_line)
                qa_result = False
                if qa_details and qa_details.qa_status == 'complete':
                    qa_result = (
                        qa_details.quality_assurance_id.repair_status_id.repair_status
                        if qa_details.quality_assurance_id.repair_status_id
                        else so.repair_status1.repair_status
                    )
                elif assign_line.assign_status2:
                    qa_result = assign_line.assign_status2.repair_status

                lines.append((0, 0, {
                    'engineer_name': assign_line.engineer_name.name,
                    'learner_id': diagnosis_line.learner_id if diagnosis_line else False,
                    'status': (
                        assign_line.assign_status2.repair_status
                        if assign_line.assign_status2
                        else (so.repair_status1.repair_status if so.repair_status1 else False)
                    ),
                    'assign_date': assign_line.assign_date,
                    'eng_delivery': assign_line.delivery_date,
                    'day_count': self._compute_assign_days(
                        assign_line.assign_date, assign_line.delivery_date
                    ),
                    'qa_status': self._format_qa_status(
                        qa_details.qa_status if qa_details else diagnosis_line.qa_status
                    ),
                    'qa_result': qa_result,
                    'qa_name': self._get_qa_name(so, diagnosis_line),
                }))

    def _append_onsite_assign_lines(self, lines, so):
        onsite_lines = self.env['onsite.engr.assign.line'].search([
            ('so_id', '=', so.id),
            ('onsite_engr', '!=', False),
        ], order='id asc')
        for onsite_line in onsite_lines:
            board = self.env['onsite.engr.board'].search([
                ('assign_line_id', '=', onsite_line.id),
            ], limit=1)
            eng_delivery = self._get_onsite_eng_delivery(onsite_line)
            status = (
                self._format_onsite_board_status(board)
                or (
                    onsite_line.repair_status_id.repair_status
                    if onsite_line.repair_status_id
                    else (so.repair_status1.repair_status if so.repair_status1 else False)
                )
            )
            lines.append((0, 0, {
                'engineer_name': onsite_line.onsite_engr.name,
                'learner_id': False,
                'status': status,
                'assign_date': onsite_line.assign_date,
                'eng_delivery': eng_delivery,
                'day_count': self._compute_assign_days(
                    onsite_line.assign_date, eng_delivery
                ),
                'qa_status': False,
                'qa_result': False,
                'qa_name': False,
            }))

    def _prepare_assign_lines(self, so):
        lines = [(5, 0, 0)]
        self._append_csc_assign_lines(lines, so)
        self._append_onsite_assign_lines(lines, so)
        return lines

    def _prepare_feedback_vals(self, so):
        partner = so.customer_id
        retail = so.retail
        address_parts = [
            so.pickup_street or '',
            so.pickup_area.area_name if so.pickup_area else '',
            so.pickup_district.area_name if so.pickup_district else '',
        ]
        address = ', '.join(part for part in address_parts if part)

        delivery = False
        if so.delivery_date:
            delivery = fields.Date.to_date(so.delivery_date)
        elif so.p_delivery_date:
            delivery = so.p_delivery_date

        model_name = so.product_model_id.name if so.product_model_id else False
        expiry = so.warranty_expiry_date_l or so.warranty_expiry_date_p or so.guaranty_expiry_date
        lines = [(5, 0, 0)]
        if so.product_id or so.imei_no:
            lines.append((0, 0, {
                'part_no': self._get_part_no(so.product_id),
                'product_name': so.product_id.display_name if so.product_id else False,
                'model': model_name,
                'serial_no': so.imei_no,
                'warranty_status': so.warranty_status.name if so.warranty_status else False,
                'expiry_date': expiry,
            }))

        symptom_lines = self.env['symptoms.lines'].search([('order_id', '=', so.id)])
        failure_parts = []
        reason_parts = []
        for line in symptom_lines:
            if line.symptoms:
                failure_parts.append(line.symptoms.display_name or line.symptoms.symptom or '')
            if line.reason:
                reason_parts.append(line.reason.display_name or line.reason.reason or '')
        failure_description = '\n'.join(part for part in failure_parts if part) or False
        reasons = '\n'.join(part for part in reason_parts if part) or False

        consumptions = self.env['so.item.consumption'].search([('so_id', '=', so.id)])
        consumption_lines = [(5, 0, 0)]
        for cons in consumptions:
            lot_names = ', '.join(cons.allocated_lot.mapped('name')) if cons.allocated_lot else False
            consumption_lines.append((0, 0, {
                'part_no': self._get_part_no(cons.product_id),
                'product_id': cons.product_id.id if cons.product_id else False,
                'allocated_lot': lot_names,
                'old_ct': cons.part_line_id.defective_sno if cons.part_line_id else False,
                'consume_quantity': cons.consume_quantity,
            }))

        return {
            'order_no': so.order_no,
            'show_feedback': True,
            'dealer_customer': retail.display_name if retail else False,
            'company_name': so.company_id.name if so.company_id else False,
            'customer_name': partner.name if partner else False,
            'phone_number': (partner.phone if partner else False) or (retail.phone if retail else False),
            'mobile_number': (
                (partner.mobile if partner else False)
                or so.phone
                or (retail.mobile if retail else False)
            ),
            'email': (partner.email if partner else False) or so.email,
            'address': address or False,
            'order_date': so.order_date,
            'purchase_date': so.p_date,
            'delivery_date': delivery,
            'log_by': so.create_uid.name if so.create_uid else (so.user_id.name if so.user_id else False),
            'service_type': so.service_type.name if so.service_type else False,
            'branch_name': so.branch_name.name if so.branch_name else False,
            'product_line_ids': lines,
            'consumption_line_ids': consumption_lines,
            'failure_description': failure_description,
            'reasons': reasons,
            'claim_customer_user': False,
            'claim_issue_description': False,
            'claim_date': False,
            'claim_ticket_number': False,
            'claim_order_number': False,
            'assign_line_ids': self._prepare_assign_lines(so),
        }

    def action_show_customer_feedback(self):
        self.ensure_one()
        if not self.so_id:
            raise UserError(_('Please select a Service Order (SO Number).'))
        self.write(self._prepare_feedback_vals(self.so_id))
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'csat.customer.feedback',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref('usl_service_erp.customer_feedback_form_view').id, 'form')],
            'target': 'current',
        }

    def action_print_customer_feedback_report(self):
        self.ensure_one()
        if not self.show_feedback:
            raise UserError(_('Please load Customer Feedback first.'))
        return self.env.ref('usl_service_erp.action_customer_feedback_report').report_action(self)


class CsatCustomerFeedbackLine(models.Model):
    _name = 'csat.customer.feedback.line'
    _description = 'Customer Feedback Product Line'

    feedback_id = fields.Many2one(
        'csat.customer.feedback', string='Feedback', ondelete='cascade'
    )
    part_no = fields.Char(string='Part No', readonly=True)
    product_name = fields.Char(string='Product Name', readonly=True)
    model = fields.Char(string='Model', readonly=True)
    serial_no = fields.Char(string='Serial No', readonly=True)
    warranty_status = fields.Char(string='Warranty Status', readonly=True)
    expiry_date = fields.Date(string='Expiry Date', readonly=True)


class CsatCustomerFeedbackConsumption(models.Model):
    _name = 'csat.customer.feedback.consumption'
    _description = 'Customer Feedback Consumption Part'

    feedback_id = fields.Many2one(
        'csat.customer.feedback', string='Feedback', ondelete='cascade'
    )
    part_no = fields.Char(string='Part No', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    allocated_lot = fields.Char(string='New CT', readonly=True)
    old_ct = fields.Char(string='Old CT', readonly=True)
    consume_quantity = fields.Float(string='Consume Quantity', readonly=True)


class CsatCustomerFeedbackAssign(models.Model):
    _name = 'csat.customer.feedback.assign'
    _description = 'Customer Feedback Assign Details'

    feedback_id = fields.Many2one(
        'csat.customer.feedback', string='Feedback', ondelete='cascade'
    )
    engineer_name = fields.Char(string='Engineers Name', readonly=True)
    learner_id = fields.Char(string='Learner ID', readonly=True)
    status = fields.Char(string='Status', readonly=True)
    assign_date = fields.Datetime(string='Assign Date', readonly=True)
    eng_delivery = fields.Datetime(string='Eng. Delivery', readonly=True)
    day_count = fields.Integer(string='Day', readonly=True)
    qa_status = fields.Char(string='QA Status', readonly=True)
    qa_result = fields.Char(string='QA Result', readonly=True)
    qa_name = fields.Char(string='QA Name', readonly=True)
