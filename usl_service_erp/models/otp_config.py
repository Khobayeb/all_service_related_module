from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class OtpConfig(models.Model):
    _name = "otp.config"
    _description = 'OTP Config'
    _inherit = ["mail.thread", "mail.activity.mixin"]

    max_otp_attempt = fields.Integer("Max. OTP Attemptation")
    otp_life = fields.Integer("OTP Lifespan in Minutes")
    otp_lifespan = fields.Integer("OTP Lifespan in Seconds")
    otp_location_update_duration = fields.Integer("OTP Location Update Duration")

    @api.onchange('otp_life')
    def _onchange_otp_life(self):
        exists = self.env['otp.config'].search([])
        if exists:
            raise ValidationError("There already exists a configuration!")
        if self.otp_life:
            self.otp_lifespan = self.otp_life * 60