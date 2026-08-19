from datetime import datetime, timedelta
import secrets
from odoo.tools import config
from odoo import http
from .common import valid_response, invalid_response
from odoo.exceptions import AccessError, AccessDenied
import werkzeug
from odoo.http import request, Response
import json
import logging

_logger = logging.getLogger(__name__)


def get_user_from_access_token(request=None, token=None):
    access_token = token
    token_user = request.env['api.access_token'].search([("token", '=', access_token)])
    employee = request.env['hr.employee'].sudo().search([('user_id', '=', token_user.user_id.id)])

    return employee


def get_user_id_from(request=None, token=None):
    query = """select user_id from api_access_token where token = '{}'""".format(token)
    request.cr.execute(query)
    result = request.cr.fetchall()

    return result


class LoginApi(http.Controller):
    @http.route('/login', methods=['POST'], type='http', csrf=False, auth="none")
    def user_login(self, **post):
        if request.httprequest.method == 'POST':
            db = request.env.cr.dbname
            if not post:
                try:
                    post = json.loads(request.httprequest.data.decode())
                except Exception:
                    post = {}

            login = post.get('login')
            password = post.get('password')

            print("<" * 50, db)
            print(">" * 50, login)
            print("*" * 50, password)

            missing_fields = []
            if not db:
                missing_fields.append('Database')
            if not login:
                missing_fields.append('login')
            if not password:
                missing_fields.append('Password')

            if missing_fields:
                missing_fields_str = ', '.join(missing_fields)
                error_message = f"The following fields are required: {missing_fields_str}"
                response = {
                    'status': True,
                    'error_message': error_message,
                    'login': login,
                    'password': password,
                }

                return werkzeug.wrappers.Response(
                    status=400,
                    content_type="application/json; charset=utf-8",
                    headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                    response=json.dumps(response),
                )

            # Check for account
            account = request.env['res.users'].sudo().search([('login', '=', login)],limit=1)
            print("#"*50, account)
            if account:
                try:
                    print("("*50,db, login, password)
                    credential = {'login': login, 'password': password, 'type': 'password'}
                    uid = request.session.authenticate(request.db, credential)
                    print("!"*50, uid)
                    name = account.name
                    email = account.login
                except AccessError as aee:
                    return invalid_response(
                        "message", "Invalid email or password", 403,
                    )
                    # return invalid_response("Access error", "Error: %s" % aee.name)
                except AccessDenied as ade:
                    return invalid_response(
                        "message", "Invalid email or password", 403,
                    )
                    # return invalid_response("Access denied", "Login, password or db invalid",403)
                except Exception as e:
                    # Invalid database:
                    info = "The database name is not valid {}".format((e))
                    error = "invalid_database"
                    _logger.error(info)
                    return invalid_response("wrong database name", error, 403)

                # Odoo login failed
                uid = request.session.uid
                if not uid:
                    info = "authentication failed"
                    error = "authentication failed"
                    _logger.error(info)
                    return invalid_response(401, error, info)

                request.session['user_id'] = account.id
                request.session.login = login
                request.session.db = db

                # response = {
                #     'status': True,
                #     'message': "User has been logged in successfully",
                #     'user_id': uid,
                #     'name': name,
                #     'email': email,
                #     'access_token': request.session.sid,
                # }
                # Generate or update access token
                token = secrets.token_hex(32)
                expiration = datetime.now() + timedelta(hours=2)
                api_access_token = request.env['api.access_token'].sudo().search([('user_id', '=', account.id)],
                                                                                 limit=1)
                if api_access_token:
                    api_access_token.sudo().write({
                        'token': token,
                        'expires': expiration,
                    })
                else:
                    request.env['api.access_token'].sudo().create({
                        'token': token,
                        'user_id': account.id,
                        'expires': expiration,
                    })
                total_records = request.env['onsite.engr.board'].sudo().search_count(
                    [('onsite_engineer', '=', uid)])

                response = {
                    'status': True,
                    'message': "User has been logged in successfully",
                    'user_id': uid,
                    'name': name,
                    'email': email,
                    'session_id': request.session.sid,
                    'access_token': token,  # return this instead of session.sid
                    'total_assigned_task': total_records
                }

                return Response(
                    json.dumps(response),
                    content_type='application/json; charset=utf-8',
                    status=200
                )

                # response = {
                #     'status': True,
                #     'message': "User has been logged in successfully",
                # }
                #
                # return werkzeug.wrappers.Response(
                #     status=200,
                #     content_type="application/json; charset=utf-8",
                #     headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                #     response=json.dumps(response),
                # )
            else:
                response = {
                    'status': True,
                    'message': "User has been logged Fail",
                }

                return werkzeug.wrappers.Response(
                    status=401,
                    content_type="application/json; charset=utf-8",
                    headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
                    response=json.dumps(response),
                )



        # _token = request.env["api.access_token"]
        # params = ["login", "password"]
        # params = {key: post.get(key) for key in params if post.get(key)}
        #
        # username = post.get('login')
        # password = post.get('password')
        #
        # # username, password = (
        # #     # params.get("db"),
        # #     post.get("login"),
        # #     post.get("password"),
        # # )
        # db = request.env.cr.dbname
        # _credentials_includes_in_body = all([db, username, password])
        # if not _credentials_includes_in_body:
        #     # The request post body is empty the credetials maybe passed via the headers.
        #     headers = request.httprequest.headers
        #     db = headers.get("db")
        #     username = headers.get("login")
        #     password = headers.get("password")
        #     _credentials_includes_in_headers = all([db, username, password])
        #     if not _credentials_includes_in_headers:
        #         # Empty 'db' or 'username' or 'password:
        #         return invalid_response(
        #             "message", "Invalid email or password", 403,
        #         )
        # # Login in odoo database:
        # try:
        #     request.session.authenticate(db, username, password)
        # except AccessError as aee:
        #     return invalid_response(
        #         "message", "Invalid email or password", 403,
        #     )
        #     # return invalid_response("Access error", "Error: %s" % aee.name)
        # except AccessDenied as ade:
        #     return invalid_response(
        #         "message", "Invalid email or password", 403,
        #     )
        #     # return invalid_response("Access denied", "Login, password or db invalid",403)
        # except Exception as e:
        #     # Invalid database:
        #     info = "The database name is not valid {}".format((e))
        #     error = "invalid_database"
        #     _logger.error(info)
        #     return invalid_response("wrong database name", error, 403)
        #
        # uid = request.session.uid
        # # odoo login failed:
        # if not uid:
        #     info = "authentication failed"
        #     error = "authentication failed"
        #     _logger.error(info)
        #     return invalid_response(401, error, info)
        # # Set user's FCM token
        # login_user = request.env['res.users'].search([('id', '=', int(uid))])
        # # Generate tokens
        # access_token = _token.find_one_or_create_token(user_id=uid, create=True)
        # employee = get_user_from_access_token(request, access_token)
        # user_dict = dict()
        # user_dict['user_id'] = uid
        #
        #
        # if employee.id:
        #     user_dict['employee_id'] = employee.id
        # else:
        #     user_dict['employee_id'] = ''
        #
        # if employee.name:
        #     user_dict['name'] = employee.name
        # else:
        #     user_dict['name'] = ''
        # if employee.work_email:
        #     user_dict['email'] = employee.work_email
        # else:
        #     user_dict['email'] = ''
        #
        # if login_user.partner_id.id:
        #     get_customer_area = request.env['res.partner'].sudo().search(
        #         [('id', '=', login_user.partner_id.id)]).mapped('customer_area')
        #     user_dict['customer_area'] = request.env['customer.area.setup'].sudo().search(
        #         [('id', '=', get_customer_area.id)]).mapped('area_name')
        # else:
        #     user_dict['customer_area'] = []
        #
        # if employee.image_128:
        #     user_dict['profile_image'] = employee.image_128.decode('utf-8')
        # else:
        #     user_dict['profile_image'] = 'Image not Found'
        #
        # response_data = {
        #     'status': 200,
        #     'message': "User has been logged in successfully",
        #     'user': user_dict,
        #     'access_token': access_token,
        # }
        # response = json.dumps(response_data)
        # return response

        # response = {
        #     'status': True,
        #     'message': "User has been logged in successfully",
        #     'user': user_dict,
        #     'access_token': access_token,
        #
        # }
        #
        # return werkzeug.wrappers.Response(
        #     status=200,
        #     content_type="application/json; charset=utf-8",
        #     headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
        #     response=json.dumps(response),
        # )

    # def send_password_reset_email(self, name, email, db, token):
    #     # Customize the email content as per your requirements
    #     subject = 'Password Reset Instructions'
    #     base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
    #     body = f'Hello {name},\n\nTo reset your password, click the following link:\n\n{base_url}/web/reset_password?db={db}&token={token}\n\nBest regards,\nYour Company'
    #
    #     # For this example, we are using the Odoo's mail API
    #     request.env['mail.mail'].sudo().create({
    #         'email_from': 'anika.jerin@uslbd.com',  # Replace with your desired email sender address
    #         'email_to': email,
    #         'subject': subject,
    #         'body_html': body,
    #     }).send()
    #
    #     return True
    #
    # @http.route('/web/goal-erp/forgot_password', type='http', auth='public', methods=['POST'], csrf=False)
    # def forgot_password(self, **kwargs):
    #     email = kwargs.get('email')
    #     db = kwargs.get('db')
    #
    #     if not email:
    #         return {'error': 'Invalid email address'}
    #
    #     employee = request.env['res.users'].sudo().search([('login', '=', email)])
    #
    #     if not employee:
    #         return {'error': 'User with this email address not found'}
    #     expiration_date = datetime.datetime.now() + datetime.timedelta(days=1)
    #     # Generate a random token for password reset
    #     chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    #     token = ''.join(random.SystemRandom().choice(chars) for _ in range(20))
    #     employee.partner_id.sudo().write(
    #         {'signup_token': token, 'signup_type': 'reset', 'signup_expiration': expiration_date})
    #
    #     # Create a record for the password reset token
    #     request.env['api.access_token'].sudo().create({
    #         'user_id': employee.id,
    #         'token': token,
    #         'expires': expiration_date,
    #     })
    #
    #     # Send the password reset email to the user
    #     self.send_password_reset_email(employee.name, email, db, token)
    #
    #     return werkzeug.wrappers.Response(
    #         response=json.dumps({'message': 'Password Reset Option has been Sent to Your Email'}), status=200,
    #         content_type='application/json')
    #
    # @http.route('/web/goal-erp/change_password', type='http', auth='public', methods=['POST'], csrf=False)
    # def change_password_api(self, **kwargs):
    #     old_passwd = kwargs.get('old_passwd')
    #     new_passwd = kwargs.get('new_passwd')
    #
    #     login_user = request.env.user
    #     change_password = login_user.change_password(old_passwd, new_passwd)
    #     if change_password:
    #         return werkzeug.wrappers.Response(
    #             response=json.dumps({'message': 'Your Password has Been Changed'}), status=200,
    #             content_type='application/json')
    #     else:
    #         return werkzeug.wrappers.Response(
    #             response=json.dumps({'Setting empty passwords is not allowed for security reasons!'}), status=403,
    #             content_type='application/json')
    #
    #     # try:
    #     #     _token = request.env["api.access_token"]
    #     #     db = config.get('db_name')
    #     #     if post.get('login'):
    #     #         username = post.get('login')
    #     #     else:
    #     #         return invalid_response("Value Missing Error", "login is missing!", 406, )
    #     #     if post.get('password'):
    #     #         password = post.get('password')
    #     #     else:
    #     #         return invalid_response("Value Missing Error", "password is missing!", 406, )
    #     #     fcm_token = post.get('fcm_token') if post.get('fcm_token') else None
    #     #     request.session.authenticate(db,username, password)
    #     #
    #     # except AccessError as aee:
    #     #     return invalid_response("Access error", "Error: %s" % aee.name)
    #     # except AccessDenied as ade:
    #     #     return invalid_response("Access denied", "Invalid Login or Password", 403,)
    #     # except Exception as e:
    #     #     # Invalid database:
    #     #     info = "The database name is not valid {}".format((e))
    #     #     error = "invalid_database"
    #     #     _logger.error(info)
    #     #     return invalid_response("wrong database name", error, 403)
    #     #
    #     # uid = request.session.uid
    #     # # odoo login failed:
    #     # if not uid:
    #     #     info = "authentication failed"
    #     #     error = "authentication failed"
    #     #     _logger.error(info)
    #     #     return invalid_response(401, error, info)
    #     # # Set user's FCM token
    #     # if fcm_token:
    #     #     login_user = request.env['res.users'].search([('id', '=', int(uid))])
    #     #     if login_user.fcm_token != fcm_token:
    #     #         login_user.sudo().write({'fcm_token': str(fcm_token)})
    #     # # Generate tokens
    #     # access_token = _token.find_one_or_create_token(user_id=uid, create=True)
    #     # employee = get_user_from_access_token(request, access_token)
    #     # admin = False
    #     # employee_access = False
    #     # # if employee.user_id.has_group('usl_ohrms_extend.super_admin_group'):
    #     # #     admin = True
    #     # #     employee_access = True
    #     # # else:
    #     # #     query = """SELECT * FROM leave_app_recommender_rel
    #     # #                     WHERE hr_employee_id = {}
    #     # #                             UNION
    #     # #                 SELECT * FROM leave_app_approver_rel
    #     # #                     WHERE hr_employee_id = {}""".format(employee.id, employee.id)
    #     # #     request._cr.execute(query=query)
    #     # #     application_to_approve = request._cr.fetchall()
    #     # #     if application_to_approve:
    #     # #         admin = True
    #     # user_dict = dict()
    #     # if employee.id:
    #     #     user_dict['employee_id'] = employee.id
    #     # else:
    #     #     user_dict['employee_id'] = ''
    #     # if employee.name:
    #     #     user_dict['name'] = employee.name
    #     # else:
    #     #     user_dict['name'] = ''
    #     # if employee.work_email:
    #     #     user_dict['email'] = employee.work_email
    #     # else:
    #     #     user_dict['email'] = ''
    #     # # if employee.employee_code:
    #     # #     user_dict['employee_pin'] = employee.employee_code
    #     # # else:
    #     # #     user_dict['employee_pin'] = ''
    #     # #
    #     # # if employee.birthday:
    #     # #     user_dict['dob'] = str(employee.birthday)
    #     # # else:
    #     # #     user_dict['dob'] = ''
    #     #
    #     # if employee.job_id:
    #     #     user_dict['position'] = employee.job_id.name
    #     # else:
    #     #     user_dict['position'] = ''
    #     #
    #     # user_dict['user_id'] = uid
    #     #
    #     # # if employee.allow_remote_attendance:
    #     # #     user_dict['remote_attendance'] = True
    #     # # else:
    #     # #     user_dict['remote_attendance'] = False
    #     # #
    #     # # user_dict['is_admin'] = admin
    #     # # user_dict['access_employee_directory'] = employee_access
    #     # #
    #     # # if employee.company_id:
    #     # #     user_dict['company_id'] = employee.company_id.id
    #     # #     user_dict['company_name'] = employee.company_id.name
    #     # # else:
    #     # #     user_dict['company_id'] = ''
    #     # #     user_dict['company_name'] = ''
    #     #
    #     # # base_url = request.env['ir.config_parameter'].sudo().get_param('web.base.url')
    #     # # if employee.image_128:
    #     # #     # image_url = base_url + '/web/content/hr.employee/{}/image_1920'.format(employee.id)
    #     # #     user_dict['profile_image'] = str(employee.image_128)
    #     # # else:
    #     # #     user_dict['profile_image'] = ''
    #     #
    #     # response = {
    #     #     'status': True,
    #     #     'message': "User has been logged in successfully",
    #     #     'user': user_dict,
    #     #     'access_token': access_token,
    #     #
    #     # }
    #     #
    #     # return werkzeug.wrappers.Response(
    #     #     status=200,
    #     #     content_type="application/json; charset=utf-8",
    #     #     headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")],
    #     #     response=json.dumps(response),
    #     # )