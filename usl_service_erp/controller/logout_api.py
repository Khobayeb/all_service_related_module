# -*- coding: utf-8 -*-
from odoo import http
from .main import validate_token
from odoo.http import request, Response
from .common import valid_response, invalid_response
from odoo.exceptions import AccessError, AccessDenied
import json


class LogOutClass(http.Controller):

    @validate_token
    @http.route('/log_out', methods=['POST'], type='http', csrf=False, auth="none")
    def log_out_func(self, **post):
        try:
            session_id = request.session.sid
            uid = request.session.uid
            if not uid:
                return invalid_response("Authentication Error", "User not logged in!", 401)
            if not session_id:
                return invalid_response("Session Error", "No active session found.", 401)

            user = request.env['res.users'].sudo().browse(uid)
            # user.sudo().write({'fcm_token': None})
            request.session.logout()

            res = {
                'message': 'Logged out successfully!'
            }
            return Response(json.dumps(res), content_type='application/json;charset=utf-8', status=200)

        except Exception as e:
            return invalid_response("Error", f"Unexpected error: {str(e)}", 500)