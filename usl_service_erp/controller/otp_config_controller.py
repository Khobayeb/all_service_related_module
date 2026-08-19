from odoo import http
from odoo.http import request

class OtpConfigController(http.Controller):

    @http.route('/get_otp_lifespan', type='json', auth="public")
    def get_otp_lifespan(self):
        otp_config = request.env['otp.config'].sudo().search([], limit=1)
        if otp_config:
            return {'otp_lifespan': otp_config.otp_lifespan}
        return {'otp_lifespan': 0}

    @http.route('/api/reset/onsite/board', type='http', auth='public', methods=['POST'], csrf=False)
    def reset_onsite_board(self, **kwargs):

        try:
            ids = kwargs.get('ids')

            if not ids:
                return request.make_json_response({
                    "status": "error",
                    "message": "Missing ids"
                })

            board_ids = [int(x) for x in ids.split(',')]

            boards = request.env['onsite.engr.board'].sudo().browse(board_ids)

            boards.write({
                'state': 'draft'
            })

            return request.make_json_response({
                "status": "success",
                "updated_ids": boards.ids
            })

        except Exception as e:
            return request.make_json_response({
                "status": "error",
                "message": str(e)
            })
