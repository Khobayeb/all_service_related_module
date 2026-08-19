from datetime import datetime
from odoo import api, fields, models, http, _
from odoo.exceptions import ValidationError, UserError
from odoo.http import request
from odoo.addons.survey.controllers.main import Survey

class SurveyInherit(Survey):

    # @http.route('/survey/start/<string:survey_token>', type='http', auth='public', website=True)
    # def survey_start(self, survey_token, answer_token=None, email=False, **post):
    #
    #     response = super(SurveyInherit, self).survey_start(survey_token, answer_token=answer_token, email=email, **post)
    #
    #     so_id = request.params.get('so_id')
    #
    #     if response.location and so_id:
    #         custom_url = f"{response.location}?so_id={so_id}"
    #         response.location = custom_url
    #
    #     return response

    @http.route('/survey/start/<string:survey_token>', type='http', auth='public', website=True)
    def survey_start(self, survey_token, answer_token=None, email=False, **post):
        """ Customized survey start method with `so_id` handling """

        so_id = request.params.get('so_id')
        if so_id and so_id.isdigit():
            so_id_int = int(so_id)
        else:
            so_id_int = None

        access_data = self._get_access_data(survey_token, answer_token, ensure_token=False)

        if access_data['validity_code'] is not True:
            return self._redirect_with_error(access_data, access_data['validity_code'])

        survey_sudo, answer_sudo = access_data['survey_sudo'], access_data['answer_sudo']

        if not answer_sudo:
            try:
                answer_sudo = survey_sudo._create_answer(user=request.env.user, email=email)
                if so_id_int:
                    answer_sudo.so_id = so_id_int
            except UserError:
                answer_sudo = False

        if not answer_sudo:
            try:
                survey_sudo.with_user(request.env.user).check_access_rights('read')
                survey_sudo.with_user(request.env.user).check_access_rule('read')
            except:
                return request.redirect("/")
            else:
                return request.render("survey.survey_403_page", {'survey': survey_sudo})

        response = request.redirect('/survey/%s/%s' % (survey_sudo.access_token, answer_sudo.access_token))

        if so_id_int:
            response.location += f'?so_id={so_id_int}'

        return response

    def _prepare_survey_data(self, survey_sudo, answer_sudo, **post):
        data = super(SurveyInherit, self)._prepare_survey_data(survey_sudo, answer_sudo, **post)

        so_id = request.params.get('so_id', None)

        service_order = request.env['field.service'].sudo().search([('id', '=', so_id)])

        data.update({
            'so_id': service_order,
        })
        return data


class Survey(models.Model):
    _inherit = 'survey.survey'

    department_id = fields.Many2one('operating.unit', string="Department")
    for_spec_dept = fields.Boolean("Specific Department?")

    @api.onchange('question_and_page_ids')
    def _onchange_line(self):
        for record in self:
            count = sum(line.is_overall_rating for line in record.question_and_page_ids)

            if count > 1:
                raise ValidationError(
                    _("Only one question can have 'Is Overall Rating' set to True. Please correct your selection.")
                )

    def _create_answer(self, user, email=False, **kwargs):
        so_id = request.params.get('so_id', None)
        if so_id and str(so_id).isdigit():
            so_id_int = int(so_id)
        else:
            so_id_int = None
        answer = super(Survey, self)._create_answer(user, email=email, **kwargs)
        if so_id_int:
            answer.so_id = self.env['field.service'].search([('id', '=', so_id_int)])
        return answer


class SurveyUserInput(models.Model):
    _inherit = 'survey.user_input'

    so_id = fields.Many2one('field.service', string="Service Order")
    customer_id = fields.Many2one(related='so_id.customer_id', string="Customer")
    c_mobile = fields.Char(related='so_id.customer_id.mobile', string="Mobile")
    c_phone = fields.Char(related='so_id.customer_id.phone', string="Phone")
    c_email = fields.Char(related='so_id.customer_id.email', string="Email")
    overall_rating = fields.Char(string="Overall CSAT Rating", compute='_get_csat_rating', store=True)
    is_dissatisfied = fields.Boolean(string="Is Dissatisfied", compute='_compute_is_dissatisfied',store=True)
    recovery_status = fields.Many2one('csat.recovery.status', String="Recovery Status")
    recovery_feedback = fields.Char(String="Feedback")
    recovery_remarks = fields.Char(String="Remarks")
    action_taken = fields.Char(String="Action Taken")
    feedback_date = fields.Datetime("Feedback Date")
    feedback_tat = fields.Integer(string="Feedback TAT (Days)", compute='_compute_feedback_tat', store=True)
    reason = fields.Char(string="Dissatisfaction Reason")
    sqa_verification = fields.Char(string="SQA Verification")
    csc_remarks = fields.Char(string="CSC Remarks")


    @api.depends('create_date', 'feedback_date')
    def _compute_feedback_tat(self):
        for rec in self:
            if rec.create_date and rec.feedback_date:
                create_date = rec.create_date
                feedback_date = rec.feedback_date
                rec.feedback_tat = (feedback_date - create_date).days
            else:
                rec.feedback_tat = 0

    @api.onchange('recovery_status')
    def _onchange_recovery_status(self):
        if self.recovery_status:
            self.feedback_date = datetime.now()

    @api.depends('so_id')
    def _compute_is_dissatisfied(self):
        for rec in self:
            try:
                rating = int(rec.overall_rating) if rec.overall_rating else 0
                rec.is_dissatisfied = rating <= 3
            except ValueError:
                rec.is_dissatisfied = False

    @api.depends('so_id')
    def _get_csat_rating(self):
        for rec in self:
            for line in rec.user_input_line_ids:
                if line.question_id.is_overall_rating == True:
                    rec.overall_rating = line.answer_char
                    break
                else:
                    rec.overall_rating = False

    def action_reopen(self):
        survey_url = f"/survey/{self.survey_id.access_token}/{self.access_token}?so_id={self.so_id.id}"
        return {
            'type': 'ir.actions.act_url',
            'url': survey_url,
            'target': 'new'
        }


class SurveyUserInputLine(models.Model):
    _inherit = 'survey.user_input.line'

    answer_char = fields.Char(string="Answer", compute='_get_answer')

    @api.depends('suggested_answer_id')
    def _get_answer(self):
        for rec in self:
            if rec.suggested_answer_id:
                rec.answer_char = str(rec.suggested_answer_id.display_name)
            elif rec.value_char_box:
                rec.answer_char = str(rec.value_char_box)
            elif rec.value_text_box:
                rec.answer_char = str(rec.value_text_box)
            elif rec.value_numerical_box:
                rec.answer_char = str(rec.value_numerical_box)
            else:
                rec.answer_char = False


class SurveyQuestionInherit(models.Model):
    _inherit = 'survey.question'

    is_overall_rating = fields.Boolean(string="Is Overall Rating?")