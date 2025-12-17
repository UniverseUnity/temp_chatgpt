# -*- coding: utf-8 -*-
#############################################################################
#
#    Cybrosys Technologies Pvt. Ltd.
#
#    Copyright (C) 2023-TODAY Cybrosys Technologies(<https://www.cybrosys.com>)
#    Author: Cybrosys Techno Solutions(<https://www.cybrosys.com>)
#
#    You can modify it under the terms of the GNU LESSER
#    GENERAL PUBLIC LICENSE (LGPL v3), Version 3.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU LESSER GENERAL PUBLIC LICENSE (LGPL v3) for more details.
#
#    You should have received a copy of the GNU LESSER GENERAL PUBLIC LICENSE
#    (LGPL v3) along with this program.
#    If not, see <http://www.gnu.org/licenses/>.
#
#############################################################################

import json
import logging
from odoo import http, fields
from odoo.http import request, Response
import base64
from datetime import datetime
import requests
import time
import ast

_logger = logging.getLogger(__name__)


class RestApi(http.Controller):
    """This is a controller which is used to generate responses based on the
    api requests"""

    def auth_api_key(self, api_key):
        """This function is used to authenticate the api-key when sending a
        request"""

        user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)])
        print(">>>>", user_id)
        if api_key is not None and user_id:
            response = True
        elif not user_id:
            response = False
        else:
            response = False

        return response

    def generate_response(self, method, model, rec_id):
        option = request.env['connection.api'].search(
            [('model_id', '=', model)], limit=1)

        if not option:
            return "<html><body><h2>No Record Created for the model</h2></body></html>"

        model_name = option.model_id.model
        print(">>", model_name, model)
        data = {}

        if method != 'DELETE':
            raw_data = request.httprequest.data
            if raw_data:
                try:
                    data = json.loads(raw_data)
                except json.JSONDecodeError:
                    return "<html><body><h2>Invalid JSON Data</h2></body></html>"
            else:
                if method != 'GET':
                    return "<html><body><h2>No request body provided</h2></body></html>"

        # Extract fields safely
        fields = data.get('fields', []) if method != 'DELETE' else []
        if method != 'DELETE' and not fields:
            return "<html><body><h2>No fields selected for the model</h2></body></html>"

        try:
            env_model = request.env[model_name]
            print(">>....", env_model)
            if method == 'GET':
                if not option.is_get:
                    return "<html><body><h2>Method Not Allowed</h2></body></html>"

                domain = [('id', '=', rec_id)] if rec_id else []
                records = env_model.search_read(domain=domain, fields=fields)
                print(">>>>>", records, rec_id, env_model, model)
                return request.make_response(data=json.dumps({'records': records}))

            if method == 'POST':
                if not option.is_post:
                    return "<html><body><h2>Method Not Allowed</h2></body></html>"

                values = data.get('values')
                if not values:
                    return "<html><body><h2>No values provided</h2></body></html>"

                new_record = env_model.create(values)
                created_record = env_model.search_read(domain=[('id', '=', new_record.id)], fields=fields)
                return request.make_response(data=json.dumps({'New resource': created_record}))

            if method == 'PUT':
                if not option.is_put:
                    return "<html><body><h2>Method Not Allowed</h2></body></html>"
                if not rec_id:
                    return "<html><body><h2>No ID Provided</h2></body></html>"

                resource = env_model.browse(rec_id)
                if not resource.exists():
                    return "<html><body><h2>Resource not found</h2></body></html>"

                values = data.get('values')
                if not values:
                    return "<html><body><h2>No values provided for update</h2></body></html>"

                resource.write(values)
                updated_record = env_model.search_read(domain=[('id', '=', resource.id)], fields=fields)
                return request.make_response(data=json.dumps({'Updated resource': updated_record}))

            if method == 'DELETE':
                if not option.is_delete:
                    return "<html><body><h2>Method Not Allowed</h2></body></html>"
                if not rec_id:
                    return "<html><body><h2>No ID Provided</h2></body></html>"

                resource = env_model.browse(rec_id)
                if not resource.exists():
                    return "<html><body><h2>Resource not found</h2></body></html>"

                deleted_record = env_model.search_read(domain=[('id', '=', resource.id)], fields=['id', 'display_name'])
                resource.unlink()
                return request.make_response(data=json.dumps({'Resource deleted': deleted_record}))

            return "<html><body><h2>Method Not Supported</h2></body></html>"

        except Exception as e:
            return f"<html><body><h2>Server Error: {str(e)}</h2></body></html>"

    @http.route(['/privacy_policy'], type='http', auth="public", website=True)
    def PrivacyPolicy(self, **kwargs):
        # Render the QWeb template
        return request.render("rest_api_odoo.privacy_policy_tes_template")

    @http.route(['/send_request'], type='http',
                auth='none',
                methods=['GET', 'POST', 'PUT', 'DELETE'], csrf=False)
    def fetch_data(self, **kw):
        """This controller will be called when sending a request to the
        specified url, and it will authenticate the api-key and then will
        generate the result"""

        http_method = request.httprequest.method
        api_key = request.httprequest.headers.get('api-key')
        auth_api = self.auth_api_key(api_key)
        model = kw.get('model')
        username = request.httprequest.headers.get('login')
        password = request.httprequest.headers.get('password')
        # print(">>>>>>>>>>>>",request.session.db,model,username,password)
        request.session.authenticate(request.session.db, username,
                                     password)
        model_id = request.env['ir.model'].search(
            [('model', '=', model)])

        if not model_id:
            return ("<html><body><h3>Invalid model, check spelling or maybe "
                    "the related "
                    "module is not installed"
                    "</h3></body></html>")

        if auth_api == True:
            if not kw.get('Id'):
                rec_id = 0
            else:
                rec_id = int(kw.get('Id'))
            print(">>>>>", rec_id, model_id.id)
            result = self.generate_response(http_method, model_id.id, rec_id)
            return result
        else:
            return auth_api

    @http.route('/api/payment', type='http', auth='public', methods=['POST', 'OPTIONS'], csrf=False)
    def create_payment(self, **kwargs):
        """
        Create Ottu Sandbox Payment Session via REST API
        """
        try:
            # ✅ Handle CORS Preflight
            if request.httprequest.method == 'OPTIONS':
                headers = [
                    ('Access-Control-Allow-Origin', '*'),
                    ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                    ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                    ('Content-Length', '0'),
                    ('Content-Type', 'text/plain'),
                ]
                return request.make_response("", headers=headers, status=204)

            # ✅ Read and parse JSON body safely
            raw_data = request.httprequest.data.decode('utf-8')
            payload = json.loads(raw_data) if raw_data else {}

            # ✅ Validate payload
            if not payload.get("order_no") or not payload.get("amount"):
                return request.make_response(
                    json.dumps({
                        "code": 400,
                        "status": "Failed",
                        "message": "Missing required fields: order_no or amount.",
                        "data": {}
                    }),
                    headers=[('Content-Type', 'application/json'), ('Access-Control-Allow-Origin', '*')]
                )
            provider_id= request.env['payment.provider'].sudo().search([('code','=','ottu_universal_payment'),('is_published','=',True)],limit=1)
            if not provider_id:
                _logger.exception("Error while creating Ottu Sandbox payment session")
                error_data = {
                    "code": 500,
                    "status": "Failed",
                    "message": f"Please configure provider first and publish",
                    "data": {}
                }
                return request.make_response(
                    json.dumps(error_data),
                    headers=[('Content-Type', 'application/json'),
                             ('Access-Control-Allow-Origin', '*')]
                )

            # ✅ OTTU SANDBOX Configuration
            ottu_gateway_url = provider_id.gateway_url
            ottu_api_key = provider_id.private_api_key
            ottu_pg_code = ast.literal_eval(provider_id.gateway_code)
            ottu_currency = "KWD"
            ottu_language = "en"

            # ✅ Ensure essential parameters are present in payload
            payload.setdefault("currency_code", ottu_currency)
            payload.setdefault("language", ottu_language)
            payload.setdefault("type", "e_commerce")
            payload.setdefault("pg_codes", [ottu_pg_code])
            payload.setdefault("include_sdk_setup_preload", True)

            # ✅ Send request to OTTU Sandbox API
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Api-Key {ottu_api_key}"
            }

            response = requests.post(ottu_gateway_url, headers=headers, json=payload)
            _logger.info(f"Ottu Sandbox Payment Response: {response.text}")

            # ✅ Handle successful response
            if response.status_code in (200, 201):
                result = response.json()
                res_data = {
                    "code": 200,
                    "status": "Success",
                    "message": "Sandbox payment session created successfully.",
                    "data": result
                }
            else:
                _logger.error(f"Ottu Sandbox API Error: {response.text}")
                res_data = {
                    "code": response.status_code,
                    "status": "Failed",
                    "message": f"Ottu API returned {response.status_code}",
                    "data": response.text
                }

            # ✅ Return JSON response
            return request.make_response(
                json.dumps(res_data),
                headers=[('Content-Type', 'application/json'),
                         ('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            _logger.exception("Error while creating Ottu Sandbox payment session")
            error_data = {
                "code": 500,
                "status": "Failed",
                "message": f"Error while creating Ottu Sandbox payment session: {str(e)}",
                "data": {}
            }
            return request.make_response(
                json.dumps(error_data),
                headers=[('Content-Type', 'application/json'),
                         ('Access-Control-Allow-Origin', '*')]
            )

    @http.route('/api/payment1', type='http', auth='public', methods=['POST'], csrf=False)
    def create_payment1(self, **kwargs):
        try:
            # ✅ Read and parse raw JSON body safely
            raw_data = request.httprequest.data.decode('utf-8')
            payload = json.loads(raw_data) if raw_data else {}

            url = "https://online.tes.edu.kw/b/checkout/v1/pymt-txn"
            headers = {
                "Content-Type": "application/json",
                "Authorization": "Api-Key qipd0Q0U.IjO6qAybSbCJhwl3ZGI58vrcieWgf0bE"
            }

            # ✅ Send request using correct JSON encoding
            response = requests.post(url, headers=headers, json=payload)

            if response.status_code in (200, 201):
                result = response.json()
                res_data = {
                    "code": 200,
                    "status": "Success",
                    "message": "Payment session created successfully",
                    "data": result
                }
            else:
                _logger.error(f"Ottu API Error: {response.text}")
                res_data = {
                    "code": response.status_code,
                    "status": "Failed",
                    "message": f"Ottu API returned {response.status_code}",
                    "data": response.text
                }

            # ✅ Return JSON response properly
            return request.make_response(
                json.dumps(res_data),
                headers=[('Content-Type', 'application/json')]
            )

        except Exception as e:
            _logger.exception("Error while creating payment session")
            error_data = {
                "code": 500,
                "status": "Failed",
                "message": f"Error while creating payment session: {str(e)}",
                "data": {}
            }
            return request.make_response(
                json.dumps(error_data),
                headers=[('Content-Type', 'application/json')]
            )

    # @http.route(['/fetch_installment_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    # def fetch_installment_data(self, **kw):
    #     # Handle CORS Preflight
    #     if request.httprequest.method == 'OPTIONS':
    #         headers = [
    #             ('Access-Control-Allow-Origin', '*'),
    #             ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
    #             ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
    #             ('Content-Length', '0'),
    #             ('Content-Type', 'text/plain'),
    #         ]
    #         return Response("", status=204, headers=headers)

    #     api_key = kw.get('api-key')
    #     student_id = kw.get('student_id')

    #     #  Check API Key
    #     auth_api = self.auth_api_key(api_key)
    #     if not auth_api:
    #         response = {"code": 401, "status": "Failed", "message": "Invalid API Key.", "data": {}}
    #         return Response(json.dumps(response), content_type='application/json', status=200,
    #                         headers=[('Access-Control-Allow-Origin', '*')])

    #     try:
    #         domain = []
    #         if student_id:
    #             domain.append(('student_id', '=', int(student_id)))

    #         #  Fetch installments
    #         installments = request.env['school.payment.installment'].sudo().search(domain)

    #         installment_list = [
    #             {
    #                 "id": inst.id,
    #                 "name": inst.name,
    #                 "student_payment_id": inst.student_payment_id.id,
    #                 "student_id": inst.student_id.id if inst.student_id else False,
    #                 "amount": inst.amount_due,
    #                 "amount_due": inst.amount_due,
    #                 "due_date": inst.due_date.isoformat() if inst.due_date else "",
    #                 "paid": inst.paid,
    #                 "status": 'Paid' if inst.paid else 'Pending',
    #                 "invoice_id": inst.invoice_id.id if inst.invoice_id else False,
    #                 "product_id": inst.product_id.id if inst.product_id else False,
    #             }
    #             for inst in installments
    #         ]

    #         #  Tuition Summary
    #         tuition_paid = sum(inst.amount for inst in installments if inst.paid)
    #         tuition_balance = sum(inst.amount for inst in installments if not inst.paid)
    #         next_due_date = (
    #             min([inst.due_date for inst in installments if not inst.paid], default=None)
    #         )
    #         next_due_date = next_due_date.isoformat() if next_due_date else "N/A"

    #         #  Registration Fees (take latest one by date_submitted if exists)
    #         registration_fee = request.env['school.registration.fee'].sudo().search(
    #             [('student_id', '=', int(student_id))], order="date_submitted desc", limit=1
    #         )

    #         reg_paid = sum(f.amount for f in registration_fee if f.state == 'posted')
    #         reg_unpaid = sum(f.amount for f in registration_fee if f.state != 'posted')

    #         registration_fee_dict = {}
    #         if registration_fee:
    #             registration_fee_dict = {
    #                 "name": registration_fee.name,
    #                 "id": registration_fee.id,
    #                 "amount": registration_fee.amount,
    #                 "state": registration_fee.state,
    #                 "paid": True if registration_fee.state == 'posted' else False,
    #                 "status": 'Paid' if registration_fee.state == 'posted' else 'Pending',
    #                 "date": registration_fee.date_submitted.isoformat() if registration_fee.date_submitted else "",
    #             }

    #         #  Subscription Charges (take latest by due_date if exists)
    #         subscription_charge = request.env['school.subscription.charge'].sudo().search(
    #             [('student_id', '=', int(student_id))], order="due_date desc", limit=1
    #         )

    #         subscription_charge_dict = {}
    #         if subscription_charge:
    #             subscription_charge_dict = {
    #                 "name": subscription_charge.name,
    #                 "id": subscription_charge.id,
    #                 "student_id": subscription_charge.student_id.id,
    #                 "amount_due": subscription_charge.amount,
    #                 "due_date": subscription_charge.due_date.isoformat() if subscription_charge.due_date else "",
    #                 "paid": True if subscription_charge.state in ('posted', 'paid') else False,
    #                 "status": 'Paid' if subscription_charge.state in ('posted', 'paid') else 'Pending',
    #             }

    #         # Fees Summary
    #         fees_summary = {
    #             "registration_fees_total": reg_paid + reg_unpaid,
    #             "registration_paid": reg_paid,
    #             "registration_unpaid": reg_unpaid,
    #             "tuition_paid": tuition_paid,
    #             "tuition_balance": tuition_balance,
    #             "next_due_date": next_due_date,
    #         }

    #         #  API Response
    #         if installment_list or registration_fee_dict or subscription_charge_dict:
    #             response = {
    #                 "code": 200,
    #                 "status": "Success",
    #                 "message": "Installment data fetched successfully.",
    #                 "data": {
    #                     "installments": installment_list,
    #                     "registration_fees": registration_fee_dict,
    #                     "subscription_charges": subscription_charge_dict,
    #                     "fees_summary": fees_summary,
    #                 }
    #             }
    #         else:
    #             response = {"code": 200, "status": "Success", "message": "No Installment data found.", "data": {}}

    #         return Response(json.dumps(response), content_type='application/json', status=200,
    #                         headers=[('Access-Control-Allow-Origin', '*')])

    #     except Exception as e:
    #         response = {"code": 500, "status": "Failed", "message": f"Error fetching installment data: {str(e)}",
    #                     "data": {}}
    #         return Response(json.dumps(response), content_type='application/json', status=200,
    #                         headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/fetch_installment_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_installment_data(self, **kw):

        # Handle CORS
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        student_id = kw.get('student_id')

        # Validate API key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {"code": 401, "status": "Failed", "message": "Invalid API Key.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        try:
            # Domain filter
            domain = []
            if student_id:
                domain.append(('student_id', '=', int(student_id)))

            installments = request.env['school.payment.installment'].sudo().search(domain)

            PAYMENT_STATE_SELECTION = [
                ('not_paid', 'Not Paid'),
                ('in_payment', 'In Payment'),
                ('paid', 'Paid'),
                ('partial', 'Partially Paid'),
                ('reversed', 'Reversed'),
                ('invoicing_legacy', 'Invoicing App Legacy'),
            ]
            PAYMENT_STATE_DICT = dict(PAYMENT_STATE_SELECTION)

            # ---------------------------------------------------------
            # FIX: Convert ALL numeric values to float for Flutter
            # ---------------------------------------------------------
            
            installment_list=[]
            for inst in installments:
                payment_status=''
                if inst.invoice_id and inst.invoice_id.payment_state in ["paid","in_payment"]:
                    payment_status="paid"
                elif inst.invoice_id:
                    payment_status=inst.invoice_id.payment_state
                else:
                    payment_status=""
                installment_list.append(
                    {
                        "id": inst.id,  # Keep int unless your app requires double
                        "name": inst.name or "",
                        "student_payment_id": inst.student_payment_id.id if inst.student_payment_id else False,
                        "student_id": inst.student_id.id if inst.student_id else False,
                        "amount": float(inst.amount_due),
                        "amount_due": float(inst.amount_due),
                        "due_date": inst.due_date.isoformat() if inst.due_date else "",
                        "paid": bool(inst.paid),
                        "status": 'Paid' if inst.paid else 'Pending',
                        "invoice_id": inst.invoice_id.id if inst.invoice_id else False,
                        "payment_status": PAYMENT_STATE_DICT.get(
                            payment_status
                        ) if payment_status != "" else "",
                        "product_id": inst.product_id.id if inst.product_id else False,
                    }
                    
                )
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {installments}")

            # Tuition Summary
            tuition_paid = sum(
                (float(inst.amount or 0.0) - float(inst.amount_due or 0.0))
                for inst in installments
            )
            tuition_balance = sum(float(inst.amount_due) for inst in installments if not inst.paid)

            next_due_date = min(
                [inst.due_date for inst in installments if not inst.paid and inst.due_date],
                default=None
            )
            next_due_date = next_due_date.isoformat() if next_due_date else "N/A"

            # Registration Fee
            registration_fee = request.env['school.registration.fee'].sudo().search(
                [('student_id', '=', int(student_id))],
                order="date_submitted desc",
                limit=1
            )

            reg_paid = sum(float(f.amount) for f in registration_fee if f.invoice_id.payment_state == 'paid')
            reg_unpaid = sum(float(f.amount) for f in registration_fee if f.invoice_id.payment_state != 'paid')

            registration_fee_dict = {
                "name": registration_fee.name if registration_fee else "",
                "id": registration_fee.id if registration_fee else False,
                "amount": float(registration_fee.amount) if registration_fee else 0.0,
                "state": 'posted' if registration_fee.invoice_id.payment_state=='paid' else "draft",
                "paid": bool(registration_fee and registration_fee.invoice_id.payment_state == 'paid'),
                "invoice_id":registration_fee.invoice_id.id if registration_fee.invoice_id else False,
                "payment_status": PAYMENT_STATE_DICT.get(
                        registration_fee.invoice_id.payment_state, ""
                    ) if registration_fee.invoice_id else "",
                "status": 'Paid' if registration_fee.invoice_id and registration_fee.invoice_id.payment_state == 'paid' else 'Pending',
                "date": registration_fee.date_submitted.isoformat()
                if registration_fee and registration_fee.date_submitted else "",
            }

            # Subscription Charges
            subscription_charge = request.env['school.subscription.charge'].sudo().search(
                [('student_id', '=', int(student_id))],
                order="due_date desc",
                limit=1
            )

            subscription_paid = sum(float(s.amount) for s in subscription_charge if s.state in ('posted', 'paid'))
            subscription_unpaid = sum(float(s.amount) for s in subscription_charge if s.state not in ('posted', 'paid'))
            payment_status=''
            if subscription_charge.move_id and subscription_charge.move_id.payment_state in ["paid","in_payment"]:
                payment_status="paid"
            elif subscription_charge.move_id:
                payment_status=inst.invoice_id.payment_state
            else:
                payment_status=""
            subscription_charge_dict = {
                "name": subscription_charge.name if subscription_charge else "",
                "id": subscription_charge.id if subscription_charge else False,
                "student_id": subscription_charge.student_id.id if subscription_charge else False,
                "amount_due": float(subscription_charge.amount) if subscription_charge.move_id.payment_state not in ['paid','in_payment'] else 0.0,
                "due_date": subscription_charge.due_date.isoformat()
                if subscription_charge and subscription_charge.due_date else "",
                "invoice_id":subscription_charge.move_id.id if subscription_charge.move_id else False,
                "paid": bool(subscription_charge and subscription_charge.move_id.payment_state in ['paid','in_payment']),
                "payment_status": PAYMENT_STATE_DICT.get(
                            payment_status
                        ) if payment_status != "" else "",
                "status": 'Paid' if subscription_charge and subscription_charge.move_id.payment_state in ['paid','in_payment'] else 'Pending',
            }

            # Fees Summary
            fees_summary = {
                "registration_fees_total": float(reg_paid + reg_unpaid),
                "registration_paid": float(reg_paid),
                "registration_unpaid": float(reg_unpaid),

                "tuition_paid": float(tuition_paid),
                "tuition_balance": float(tuition_balance),

                "subscription_fees_total": float(subscription_paid + subscription_unpaid),
                "subscription_paid": float(subscription_paid),
                "subscription_unpaid": float(subscription_unpaid),

                "next_due_date": next_due_date,
            }
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {fees_summary}")
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {registration_fee_dict}")
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {installment_list}")
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {subscription_charge_dict}")

            # Final response
            response = {
                "code": 200,
                "status": "Success",
                "message": "Installment data fetched successfully.",
                "data": {
                    "installments": installment_list,
                    "registration_fees": registration_fee_dict,
                    "subscription_charges": subscription_charge_dict,
                    "fees_summary": fees_summary,
                }
            }
            _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..response {response}")
            

            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching installment data: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])



    @http.route(['/pay_installment'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def pay_installment(self, **kw):
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>......>>>>>>>>>>>>>>>>>,,,,,,,,,,>>>>>>>>>>>>>>..ottu_gateway_url {kw}")
        """
        Create Ottu Sandbox Payment Session for Registration, Subscription, or Installment.
        Works even for public API calls (no auth).
        """

        # ✅ Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        record_id = kw.get('id')
        payment_type = kw.get('type')  # registration / subscription / installment
        half_amount = kw.get('amount')

        # ✅ Validate API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {"code": 401, "status": "Failed", "message": "Invalid API Key.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # ✅ Validate parameters
        if not record_id or not payment_type:
            response = {"code": 400, "status": "Failed", "message": "Missing required parameters (id or type).",
                        "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # ✅ Model mapping
        model_mapping = {
            'registration': 'school.registration.fee',
            'subscription': 'school.subscription.charge',
            'installment': 'school.payment.installment'
        }

        model_name = model_mapping.get(payment_type)
        if not model_name:
            response = {"code": 400, "status": "Failed", "message": "Invalid payment type.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # ✅ Fetch record (sudo to avoid access rule issues)
        record = request.env[model_name].sudo().browse(int(record_id))
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>,,,,,,,,,,>>>>>>>>>>>>>>..ottu_gateway_url {model_name}")
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>,,,,,,,,>>>>>>>>>>>>>>>>>..ottu_gateway_url")
        if not record.exists():
            return request.redirect('/page/not-found')

        # ✅ Partner and amount
        if payment_type == 'installment':
            if not record.student_payment_id or record.paid:
                return request.redirect('/page/not-found')
            partner = record.invoice_id.partner_id.sudo()
            amount = half_amount or record.amount_due
        elif payment_type in ('registration'):
            partner = record.invoice_id.partner_id.sudo()
            amount = record.amount
        elif payment_type in ('subscription'):
            partner = record.move_id.partner_id.sudo()
            amount = record.amount
        else:
            return request.redirect('/page/not-found')

        # ✅ Generate unique reference
        unique_ref = f"{payment_type.upper()}-{record_id}-{int(time.time())}"
        provider_id= request.env['payment.provider'].sudo().search([('code','=','ottu_universal_payment'),('is_published','=',True)],limit=1)
        if not provider_id:
            _logger.exception("Error while creating Ottu Sandbox payment session")
            error_data = {
                "code": 500,
                "status": "Failed",
                "message": f"Please configure provider first and publish",
                "data": {}
            }
            return request.make_response(
                json.dumps(error_data),
                headers=[('Content-Type', 'application/json'),
                         ('Access-Control-Allow-Origin', '*')]
            )

        # ✅ OTTU SANDBOX Configuration
        ottu_gateway_url = provider_id.gateway_url
        ottu_api_key = provider_id.private_api_key
        ottu_pg_code = ast.literal_eval(provider_id.gateway_code)
        ottu_merchant_domain = provider_id.merchant_id

        # ✅ Ottu Sandbox Config
        # ottu_gateway_url = "https://online.tes.edu.kw/b/checkout/v1/pymt-txn"
        # ottu_api_key = "qipd0Q0U.IjO6qAybSbCJhwl3ZGI58vrcieWgf0bE"
        # ottu_pg_code =  ["knet", "nbk-cards-only", "apple-pay"]
        
        # ottu_merchant_domain = "online.tes.edu.kw"

        # ✅ Prepare payload

        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_gateway_url {ottu_gateway_url}")
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_api_key {ottu_api_key}")
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_pg_code {ottu_pg_code}")
        _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>..ottu_merchant_domain {ottu_merchant_domain}")

        payload = {
            "order_no": unique_ref,
            "amount": amount,
            "currency_code": "KWD",
            "language": "en",
            "type": "e_commerce",
            "pg_codes": ottu_pg_code,
            "customer_email": partner.email or "noemail@example.com",
            "notifications": {"email": ["canceled", "paid", "failed"]},
            "customer_first_name": partner.name or "",
            "customer_last_name": partner.name or "",
            "include_sdk_setup_preload": True,
        }

        # ✅ Call Ottu Sandbox API
        try:
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Api-Key {ottu_api_key}",
            }

            response = requests.post(ottu_gateway_url, headers=headers, json=payload)
            _logger.info(f"Ottu Sandbox Response: {response.text}")

            if response.status_code in (200, 201):
                result = response.json()

                ottu_txn_id = result.get("id") or result.get("txn_id")
                session_id = (
                    result.get("session_id")
                    or result.get("sdk_setup_preload_payload", {}).get("session_id")
                    or result.get("response", {}).get("session_id")
                )

                # ✅ Use sudo for all Odoo record creation
                provider_id = request.env['payment.provider'].sudo().search([('code', 'ilike', 'ottu')], limit=1).id
                company = request.env.company or request.env.user.company_id or request.env['res.company'].sudo().search([], limit=1)

                txn = request.env['payment.transaction'].sudo().create({
                    'amount': amount,
                    'currency_id': company.currency_id.id,
                    'partner_id': partner.id,
                    'reference': unique_ref,
                    'provider_id': provider_id,
                    'state': 'draft',
                    'operation': 'online_redirect',
                    'provider_reference': ottu_txn_id or '',
                    'ottu_session_id': session_id,
                    'universal_payment_provider': 'ottu',
                    'ottu_result': 'pending',
                    'ottu_payment_data': {
                        'payment_type': payment_type,
                        'model': model_name,
                        'record_id': record.id,
                    }
                })

                res_data = {
                    "code": 200,
                    "status": "Success",
                    "message": f"{payment_type.capitalize()} payment session created successfully (Sandbox)",
                    "response": response.json(),
                    "data": {
                        "transaction_id": txn.id,
                        "merchant_id": ottu_merchant_domain,
                        "api_key": ottu_api_key,
                        "session_id": session_id
                    }
                }
                _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>.. {res_data}")
                return Response(json.dumps(res_data), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            else:
                _logger.error(f"Ottu Sandbox API Error: {response.text}")
                res_data = {
                    "code": response.status_code,
                    "status": "Failed",
                    "message": f"Ottu API returned {response.status_code}",
                    "data": response.text
                }
                return Response(json.dumps(res_data), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            _logger.exception("Error while creating Ottu payment session (Sandbox)")
            error_data = {
                "code": 500,
                "status": "Failed",
                "message": f"Error while creating Ottu sandbox session: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(error_data), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])


    @http.route(['/pay_installment1'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def pay_installment1(self, **kw):
        # ✅ Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        record_id = kw.get('id')
        payment_type = kw.get('type')  # registration, subscription, installment
        half_amount = kw.get('amount')

        # ✅ Validate API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {"code": 401, "status": "Failed", "message": "Invalid API Key.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        if not record_id or not payment_type:
            response = {"code": 400, "status": "Failed", "message": "Missing required parameters (id or type).",
                        "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # ✅ Model mapping
        model_mapping = {
            'registration': 'school.registration.fee',
            'subscription': 'school.subscription.charge',
            'installment': 'school.payment.installment'
        }

        model_name = model_mapping.get(payment_type)
        if not model_name:
            response = {"code": 400, "status": "Failed", "message": "Invalid payment type.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # ✅ Fetch record
        record = request.env[model_name].sudo().browse(int(record_id))
        if not record.exists():
            return request.redirect('/page/not-found')

        # ✅ Partner and Amount
        if payment_type == 'installment':
            if not record.student_payment_id or record.paid:
                return request.redirect('/page/not-found')
            partner = record.student_payment_id.student_id.partner_id
            if half_amount:
                amount = half_amount
            else:
                amount = record.amount

        elif payment_type == 'registration':
            partner = record.student_id.partner_id
            amount = record.amount
        elif payment_type == 'subscription':
            partner = record.student_id.partner_id
            amount = record.amount
        else:
            return request.redirect('/page/not-found')

        # ✅ Generate unique reference
        import time
        unique_ref = f"{payment_type.upper()}-{record_id}-{int(time.time())}"

        # ✅ Prepare Ottu payload
        payload = {
            "order_no": unique_ref,
            "amount": amount,
            "currency_code": "KWD",
            "language": "en",
            "type": "e_commerce",
            "pg_codes": ["knet-staging"],
            # "pg_codes": ["knet", "nbk-cards-only", "apple-pay"],
            "customer_email": partner.email or "noemail@example.com",
            "notifications": {"email": ["canceled", "paid", "failed"]},
            "customer_first_name": partner.name or "",
            "customer_last_name": partner.name or "",
            "include_sdk_setup_preload": True
        }

        # ✅ Send request to Ottu API
        try:
            url = "https://online.tes.edu.kw/b/checkout/v1/pymt-txn"
            headers = {
                "Content-Type": "application/json",
                "Authorization": "Api-Key qipd0Q0U.IjO6qAybSbCJhwl3ZGI58vrcieWgf0bE"
            }

            response = requests.post(url, headers=headers, json=payload)
            _logger.info(f"Ottu Response: {response.text}")

            if response.status_code in (200, 201):
                result = response.json()
                ottu_txn_id = result.get("id") or result.get("txn_id")
                session_id = (
                        result.get("session_id")
                        or result.get("sdk_setup_preload_payload", {}).get("session_id")
                        or result.get("response", {}).get("session_id")
                )
                provider_id = request.env['payment.provider'].sudo().search([('code', 'ilike', 'ottu')], limit=1).id
                company = request.env.company or request.env.user.company_id or request.env[
                    'res.company'].sudo().search([], limit=1)
                print(">>>>", company)

                # ✅ Create only a Payment Transaction
                txn = request.env['payment.transaction'].sudo().create({
                    'amount': amount,
                    'currency_id': company.currency_id.id,
                    'partner_id': partner.id,
                    'reference': unique_ref,
                    'provider_id': provider_id,
                    'state': 'draft',
                    'operation': 'online_redirect',
                    'provider_reference': ottu_txn_id or '',
                    'ottu_session_id': session_id,
                    'universal_payment_provider': 'ottu',
                    'ottu_result': 'pending',
                    'ottu_payment_data': {
                        'payment_type': payment_type,
                        'model': model_name,
                        'record_id': record.id,
                    }
                })

                session_id = (
                        result.get("session_id")
                        or result.get("sdk_setup_preload_payload", {}).get("session_id")
                        or result.get("response", {}).get("session_id")
                )

                res_data = {
                    "code": 200,
                    "status": "Success",
                    "message": f"{payment_type.capitalize()} payment session created successfully",
                    "response": response.json(),
                    "data": {
                        "transaction_id": txn.id,
                        "merchant_id": "online.tes.edu.kw",
                        "api_key": "qipd0Q0U.IjO6qAybSbCJhwl3ZGI58vrcieWgf0bE",
                        "session_id": session_id
                    }
                }
                return Response(json.dumps(res_data), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            else:
                _logger.error(f"Ottu API Error: {response.text}")
                res_data = {
                    "code": response.status_code,
                    "status": "Failed",
                    "message": f"Ottu API returned {response.status_code}",
                    "data": response.text
                }
                return Response(json.dumps(res_data), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            _logger.exception("Error while creating payment session")
            error_data = {
                "code": 500,
                "status": "Failed",
                "message": f"Error while creating payment session: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(error_data), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

    # @http.route(['/api/payment/status'], type='json', auth='none', methods=['POST'], csrf=False, cors='*')
    # def payment_status(self, **kw):
    #     """Receive payment response from Flutter app and update Odoo."""
    #     try:
    #         # Parse raw JSON body
    #         raw_data = request.httprequest.data.decode('utf-8')
    #         payload = json.loads(raw_data)
    #         _logger.info("Flutter payment callback received: %s", payload)
    #         order_no = payload.get("order_no")
    #         status = payload.get("status")
    #         session_id = payload.get("session_id")
    #         pg_info = payload.get("payment_gateway_info", {})
    #         pg_response = pg_info.get("pg_response", {})

    #         transaction_result = pg_response.get("result")
    #         transaction_id = pg_response.get("tranid")
    #         payment_id = pg_response.get("paymentid")
    #         gateway_name = pg_info.get("pg_name")
    #         reference_number = payload.get("reference_number")

    #         _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{order_no})

    #         if not order_no:
    #             return {
    #                 "code": 400,
    #                 "status": "failed",
    #                 "message": "Missing order_no in payload",
    #                 "data": {}
    #             }

    #         # 🔹 Find Payment Transaction (by Ottu order ref)
    #         payment_tx = request.env["payment.transaction"].sudo().search([
    #             ("reference", "=", order_no)
    #         ], limit=1)

    #         if not payment_tx:
    #             return {
    #                 "code": 404,
    #                 "status": "failed",
    #                 "message": f"No transaction found for {order_no}",
    #                 "data": {}
    #             }

    #         # 🔹 Extract meta info from order_no
    #         model_mapping = {
    #             'registration': 'school.registration.fee',
    #             'subscription': 'school.subscription.charge',
    #             'installment': 'school.payment.installment'
    #         }

    #         origin_parts = order_no.split('-')
    #         if len(origin_parts) == 3:
    #             payment_type, record_id, _ = origin_parts
    #             model_name = model_mapping.get(payment_type.strip().lower())
    #             record = request.env[model_name].sudo().browse(int(record_id)) if model_name else False
    #         else:
    #             model_name = None
    #             record = False

    #         if not model_name or not record:
    #             return {
    #                 "code": 400,
    #                 "status": "failed",
    #                 "message": "Invalid payment type or record not found.",
    #                 "data": {}
    #             }

    #         # 🔹 Handle successful payments
    #         print(">", status)
    #         _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{payment_type})
    #         _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{status})
    #         _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{payment_tx})
    #         _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{record})
    #         if status.upper() == "SUCCESS":
    #             payment_tx.write({
    #                 "state": "done",
    #                 "provider_reference": transaction_id or reference_number,
    #                 "ottu_session_id": session_id,
    #                 "universal_payment_provider": gateway_name,
    #                 "ottu_result": transaction_result,
    #                 "ottu_gateway_name": pg_info.get("pg_code"),
    #                 "ottu_transaction_id": transaction_id,
    #                 "ottu_payment_id": payment_id,
    #                 "ottu_auth_id": pg_response.get("auth"),
    #                 "ottu_track_id": pg_response.get("trackid") or order_no,
    #                 "ottu_payment_data": payload,
    #             })

    #             invoice = False
    #             if record.exists():
    #                 # ✅ Installment
    #                 print(">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>", payment_type)
    #                 _logger.info(f">>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>",{payment_type})
    #                 if payment_type.lower() == "installment":
    #                     record.write({"paid": True, "amount_due": 0.0})
    #                     invoice = record.invoice_id if hasattr(record, 'invoice_id') else False

    #                 # ✅ Registration
    #                 elif payment_type.lower() == "registration":
    #                     record.write({"state": "posted"})
    #                     admin_user = request.env.ref("base.user_admin")
    #                     admin_env = request.env(user=admin_user, su=True)
    #                     record_sudo = admin_env[model_name].browse(record.id)
    #                     record_sudo.action_post()
    #                     invoice = record.invoice_id if hasattr(record, 'invoice_id') else False

    #                 # ✅ Subscription
    #                 elif payment_type.lower() == "subscription":
    #                     admin_user = request.env.ref("base.user_admin")
    #                     admin_env = request.env(user=admin_user, su=True)
    #                     record_sudo = admin_env[model_name].browse(record.id)
    #                     record_sudo.action_post()
    #                     invoice = record.move_id if hasattr(record, 'move_id') else False

    #                 # 🔹 Create invoice if none exists
    #                 if not invoice:
    #                     _logger.info(f"No invoice found for {model_name} ID {record_id}, creating a new one.")
    #                     partner = (
    #                         record.student_id.partner_id
    #                         if hasattr(record, "student_id")
    #                         else payment_tx.partner_id
    #                     )
    #                     amount = (
    #                             getattr(record, "amount", 0.0)
    #                             or getattr(record, "charge_amount", 0.0)
    #                     )
    #                     journal = request.env["account.journal"].sudo().search(
    #                         [("type", "=", "sale")], limit=1
    #                     )
    #                     company = request.env.company or request.env.user.company_id or request.env[
    #                         'res.company'].sudo().search([], limit=1)

    #                     admin_user = request.env.ref("base.user_admin")
    #                     admin_env = request.env(user=admin_user, su=True)
    #                     invoice = admin_env["account.move"].sudo().create({
    #                         "move_type": "out_invoice",
    #                         "partner_id": partner.id,
    #                         "invoice_date": fields.Date.today(),
    #                         "journal_id": journal.id,
    #                         "invoice_line_ids": [(0, 0, {
    #                             "name": f"{payment_type.capitalize()} Payment for {partner.name}",
    #                             "quantity": 1,
    #                             "price_unit": amount,
    #                         })],
    #                         "company_id": company.id,
    #                     })

    #                     # Link new invoice to record
    #                     if hasattr(record, "invoice_id"):
    #                         record.write({"invoice_id": invoice.id})
    #                     elif hasattr(record, "move_id"):
    #                         record.write({"move_id": invoice.id})

    #                 # ✅ Post invoice
    #                 if invoice and invoice.state == "draft":
    #                     invoice.action_post()
    #                     _logger.info(f"📘 Invoice {invoice.name} posted successfully")

    #                 # ✅ Register payment
    #                 if invoice and invoice.payment_state != "paid":
    #                     admin_user = request.env.ref("base.user_admin")
    #                     admin_env = request.env(user=admin_user, su=True)
    #                     payment_register = admin_env["account.payment.register"].with_context(
    #                         active_model="account.move", active_ids=invoice.ids
    #                     ).create({
    #                         "amount": invoice.amount_total,
    #                         "payment_date": fields.Date.today(),
    #                         "journal_id": admin_env["account.journal"].sudo().search(
    #                             [("type", "=", "bank")], limit=1
    #                         ).id,
    #                     })
    #                     payment_register._create_payments()
    #                     _logger.info(f"💰 Payment registered for invoice {invoice.name}")

    #             message = "Payment captured successfully and invoice posted."

    #         else:
    #             payment_tx.write({
    #                 "state": "error",
    #                 "provider_reference": transaction_id or reference_number,
    #                 "ottu_payment_data": payload,
    #             })
    #             message = f"Payment failed or pending: {transaction_result}"

    #         return {
    #             "code": 200,
    #             "status": status,
    #             "message": message,
    #             "data": {
    #                 "transaction_id": transaction_id,
    #                 "record_model": model_name,
    #                 "record_id": record_id,
    #                 "invoice": invoice.name if invoice else None,
    #                 "state": payment_tx.state,
    #             }
    #         }

    #     except Exception as e:
    #         _logger.exception("Payment status callback error")
    #         return {
    #             "code": 500,
    #             "status": "failed",
    #             "message": f"Server error: {str(e)}",
    #             "data": {}
    #         }

    @http.route(['/api/payment/status'], type='json', auth='none', methods=['POST'], csrf=False, cors='*')
    def payment_status(self, **kw):
        """Receive payment response from Ottu / Flutter app and update Odoo records."""
        try:
            # ✅ Parse raw JSON body
            raw_data = request.httprequest.data.decode('utf-8')
            _logger.info("📥 Ottu/Flutter payment callback receiv======ed: %s", raw_data)
            payload = json.loads(raw_data or "{}")
            _logger.info("📥 Ottu/Flutter payment callback received: %s", payload)

            order_no = payload.get("order_no")
            status = (payload.get("status") or "").upper()
            session_id = payload.get("session_id")
            pg_info = payload.get("payment_gateway_info", {})
            pg_response = pg_info.get("pg_response", {})

            transaction_result = pg_response.get("result")
            transaction_id = pg_response.get("tranid")
            payment_id = pg_response.get("paymentid")
            amount_str = pg_response.get("amt", "0.0")
            amount = float(amount_str) if amount_str else 0.0
            gateway_name = pg_info.get("pg_name")
            reference_number = payload.get("reference_number")

            # --- Basic validation
            if not order_no:
                return {
                    "code": 400,
                    "status": "failed",
                    "message": "Missing order_no in payload.",
                    "data": {}
                }

            # --- Locate Payment Transaction
            payment_tx = request.env["payment.transaction"].sudo().search([
                ("reference", "=", order_no)
            ], limit=1)

            if not payment_tx:
                return {
                    "code": 404,
                    "status": "failed",
                    "message": f"No transaction found for {order_no}",
                    "data": {}
                }

            # --- Identify payment source (registration, subscription, installment)
            model_mapping = {
                'registration': 'school.registration.fee',
                'subscription': 'school.subscription.charge',
                'installment': 'school.payment.installment'
            }

            origin_parts = order_no.split('-')
            if len(origin_parts) == 3:
                payment_type, record_id, _ = origin_parts
                model_name = model_mapping.get(payment_type.strip().lower())
                record = request.env[model_name].sudo().browse(int(record_id)) if model_name else False
            else:
                model_name, record = None, False

            if not model_name or not record:
                return {
                    "code": 400,
                    "status": "failed",
                    "message": "Invalid payment type or record not found.",
                    "data": {}
                }

            _logger.info("💳 Payment received: %s | Type: %s | Amount: %.3f | Status: %s",
                         order_no, payment_type, amount, status)

            # --- Use admin privileges for financial operations
            admin_user = request.env.ref("base.user_admin", raise_if_not_found=False)
            if not admin_user:
                admin_user = request.env['res.users'].sudo().browse(2)
            admin_env = request.env(user=admin_user, su=True)

            # --- SUCCESS CASE
            if status == "SUCCESS":
                payment_tx.write({
                    "state": "done",
                    "provider_reference": transaction_id or reference_number,
                    "ottu_session_id": session_id,
                    "universal_payment_provider": gateway_name,
                    "ottu_result": transaction_result,
                    "ottu_gateway_name": pg_info.get("pg_code"),
                    "ottu_transaction_id": transaction_id,
                    "ottu_payment_id": payment_id,
                    "ottu_auth_id": pg_response.get("auth"),
                    "ottu_track_id": pg_response.get("trackid") or order_no,
                    "ottu_payment_data": payload,
                })

                invoice = False

                if record.exists():
                    paid_amount = payment_tx.amount
                        
                    # --- INSTALLMENT LOGIC (Partial Payments Supported)
                    if payment_type.lower() == "installment":
                        prev_due = float(record.amount_due)
                        paid_amount = payment_tx.amount
                        new_due = max(prev_due - paid_amount, 0.0)

                        _logger.info(
                            "💳 Partial installment payment: Prev Due=%.3f | Paid=%.3f | New Due=%.3f",
                            prev_due, paid_amount, new_due
                        )

                        record.write({
                            "amount_due": new_due,
                            "paid": True if new_due <= 0.0 else False
                        })

                        invoice = record.invoice_id
                        if record.invoice_id:
                            partner = record.invoice_id.partner_id
                        else:
                            partner = record.student_payment_id.student_id.parent_ids[0].user_id.parent_id
                        journal = request.env["account.journal"].sudo().search([("type", "=", "sale")], limit=1)
                        company = (
                            request.env.company
                            or request.env.user.company_id
                            or request.env['res.company'].sudo().search([], limit=1)
                        )

                        # --- Create invoice if missing
                        if not invoice or (invoice and invoice.state=='cancel'):
                            invoice = admin_env["account.move"].sudo().create({
                                "move_type": "out_invoice",
                                "partner_id": partner.id,
                                "invoice_date": fields.Date.today(),
                                "journal_id": journal.id,
                                "invoice_line_ids": [(0, 0, {
                                    "name": f"Installment Payment ({order_no})",
                                    "quantity": 1,
                                    "price_unit": paid_amount,
                                })],
                                "company_id": company.id,
                            })
                            record.write({"invoice_id": invoice.id})

                        # --- Ensure invoice is posted
                        if invoice.state == "draft":
                            invoice.with_env(admin_env).action_post()

                        # --- Register the partial payment only (no full amount!)
                        payment_register = admin_env["account.payment.register"].with_context(
                            active_model="account.move", active_ids=invoice.ids
                        ).create({
                            "amount": paid_amount,
                            "payment_date": fields.Date.today(),
                            "journal_id": admin_env["account.journal"].sudo().search(
                                [("type", "=", "bank")], limit=1
                            ).id,
                        })
                        payment_register._create_payments()

                        _logger.info("💰 Partial payment of %.3f registered for invoice %s", paid_amount, invoice.name)

                        # --- OPTIONAL: Record history
                        try:
                            request.env['school.installment.payment.history'].sudo().create({
                                'installment_id': record.id,
                                'amount_paid': paid_amount,
                                'reference_no': order_no,
                                'payment_date': fields.Date.today(),
                            })
                        except Exception:
                            pass

                    # --- REGISTRATION PAYMENT
                    elif payment_type.lower() == "registration":
                        record.write({"state": "posted"})
                        record_sudo = admin_env[model_name].browse(record.id)
                        if hasattr(record_sudo, "action_post"):
                            record_sudo.action_post()
                        invoice = record.invoice_id if hasattr(record, 'invoice_id') else False
                        # payment_register = admin_env["account.payment.register"].with_context(
                        #     active_model="account.move", active_ids=invoice.ids
                        # ).create({
                        #     "amount": paid_amount,
                        #     "payment_date": fields.Date.today(),
                        #     "journal_id": admin_env["account.journal"].sudo().search(
                        #         [("type", "=", "bank")], limit=1
                        #     ).id,
                        # })
                        # payment_register._create_payments()

                        # _logger.info("💰 Partial payment of %.3f registered for invoice %s", paid_amount, invoice.name)
                        

                    # --- SUBSCRIPTION PAYMENT
                    elif payment_type.lower() == "subscription":
                        record_sudo = admin_env[model_name].browse(record.id)
                        if hasattr(record_sudo, "action_post") and record_sudo.state != 'posted':
                            record_sudo.action_post()
                        _logger.info(f"✅ invoice------------------------------------------------invoice {record.move_id} ,,,,,,,,,,,,,,,,,,,,, {record_sudo} ==============={model_name}========{record}")
                        invoice = record.move_id if hasattr(record, 'move_id') else False
                        # payment_register = admin_env["account.payment.register"].with_context(
                        #     active_model="account.move", active_ids=invoice.ids
                        # ).create({
                        #     "amount": paid_amount,
                        #     "payment_date": fields.Date.today(),
                        #     "journal_id": admin_env["account.journal"].sudo().search(
                        #         [("type", "=", "bank")], limit=1
                        #     ).id,
                        # })
                        # payment_register._create_payments()

                        # _logger.info("💰 Partial payment of %.3f registered for invoice %s", paid_amount, invoice.name)
                        
                        # invoice = record_sudo.move_id
                        # payment_register = admin_env["account.payment.register"].with_context(
                        #     active_model="account.move", active_ids=invoice.ids
                        # ).create({
                        #     "amount": paid_amount,
                        #     "payment_date": fields.Date.today(),
                        #     "journal_id": admin_env["account.journal"].sudo().search(
                        #         [("type", "=", "bank")], limit=1
                        #     ).id,
                        # })
                        # payment_register._create_payments()

                        # _logger.info("💰 Partial payment of %.3f registered for invoice %s", paid_amount, invoice.name)
                        # journal=request.env['account.journal'].sudo().search([('type','=','bank'),('company_id','=',invoice.company_id.id)],limit=1)    
                        # _logger.info(f"✅ invoice------------------------------------------------invoice {journal}")
                        # if invoice:
                        #     if invoice.state=='draft':
                        #         invoice.action_post()
                        #     if invoice.state == 'cancel':
                        #         invoice.button_draft()
                        #         invoice.action_post()
                        #     account_payment_method_id =request.env['account.payment.method'].sudo().search([('payment_type','=','inbound'),('name',"=",'ottu_universal_payment')],limit=1)
                        #     payment_method_line_id = request.env['account.payment.method.line'].sudo().search([('code','=','ottu_universal_payment')],limit=1)
                        #     _logger.info(f"✅ invoice------------------------------------------------invoice {payment_method_line_id}")
                        #     payment_id=request.env['account.payment.register'].with_context(default_move_id=False,active_model='account.move.line',active_ids=invoice.line_ids.ids,active_id=invoice.id, dont_redirect_to_payments= True, display_account_trust= True).sudo().create({'journal_id':journal.id,'payment_method_line_id':payment_method_line_id.id})._create_payments()
                        #     payment_tx.payment_id=payment_id.id

                    # --- Finalize invoice payment for non-installment cases only
                    _logger.info(f"✅ invoice------------------------------------------------payment_type.lower() {payment_type.lower()}")
                    
                    if payment_type.lower() != "installment":
                        if invoice and invoice.state == "draft":
                            invoice.with_env(admin_env).action_post()
                        _logger.info(f"✅ invoice-mmmmmmmm--{invoice}")
                        _logger.info(f"✅ invoice-mmmmmmmm--{invoice.payment_state}")
                        
                        if invoice and invoice.payment_state != "paid":
                            payment_register = admin_env["account.payment.register"].with_context(
                                active_model="account.move", active_ids=invoice.ids
                            ).create({
                                "amount": invoice.amount_total,
                                "payment_date": fields.Date.today(),
                                "journal_id": admin_env["account.journal"].sudo().search(
                                    [("type", "=", "bank")], limit=1
                                ).id,
                            })
                            _logger.info(f"✅ invoice-mmmmmmmm--{payment_register}")
                            payment_register._create_payments()

                message = "✅ Payment processed successfully."

            # --- FAILURE CASE
            else:
                payment_tx.write({
                    "state": "error",
                    "provider_reference": transaction_id or reference_number,
                    "ottu_payment_data": payload,
                })
                message = f"❌ Payment failed or pending: {transaction_result}"

            # --- API Response
            return {
                "code": 200,
                "status": status,
                "message": message,
                "data": {
                    "transaction_id": transaction_id,
                    "record_model": model_name,
                    "record_id": record.id if record else False,
                    "invoice": invoice.name if invoice else None,
                    "amount_paid": amount,
                    "state": payment_tx.state,
                }
            }

        except Exception as e:
            _logger.exception("💥 Payment status callback error")
            return {
                "code": 500,
                "status": "failed",
                "message": f"Server error: {str(e)}",
                "data": {}
            }




    @http.route(['/api/signup'], type='json', auth='none', methods=['POST'], csrf=False, cors='*')
    def api_signup(self, **kw):
        """API for user signup — creates a portal user safely even with auth='none'."""
        try:
            raw_data = request.httprequest.data.decode('utf-8')
            payload = json.loads(raw_data)
            _logger.info(f"Signup Request: {payload}")

            name = payload.get("name")
            email = payload.get("email")
            phone = payload.get("phone")
            password = payload.get("password")

            if not all([name, email, password]):
                return {
                    "code": 400,
                    "status": "Failed",
                    "message": "Missing required fields (name, email, password).",
                    "data": {}
                }

            # ✅ Check existing user
            existing_user = request.env["res.users"].sudo().search([("login", "=", email)], limit=1)
            if existing_user:
                return {
                    "code": 409,
                    "status": "Failed",
                    "message": "Email already registered.",
                    "data": {}
                }

            # ✅ Use Admin Environment
            admin_user = request.env.ref("base.user_admin")
            admin_env = request.env(user=admin_user, su=True)

            # ✅ Get or fallback company
            company = (
                    admin_env.company
                    or admin_env.user.company_id
                    or admin_env["res.company"].sudo().search([], limit=1)
            )

            # ✅ Create Partner
            partner = admin_env["res.partner"].sudo().create({
                "name": name,
                "email": email,
                "phone": phone or "",
                "company_id": company.id,
            })

            # ✅ Create Portal User under admin context
            portal_group = admin_env.ref("base.group_portal")
            new_user = admin_env["res.users"].sudo().create({
                "name": name,
                "login": email,
                "email": email,
                "partner_id": partner.id,
                "company_id": company.id,
                "company_ids": [(6, 0, [company.id])],
                "groups_id": [(6, 0, [portal_group.id])],
            })

            # ✅ Set Password
            new_user.sudo().write({"password": password})

            _logger.info(f"✅ Signup successful for {email}")

            return {
                "code": 200,
                "status": "Success",
                "message": "User registered successfully.",
                "data": {
                    "user_id": new_user.id,
                    "partner_id": partner.id,
                    "email": email,
                    "name": name,
                    "phone": phone or "",
                    "company_id": company.id,
                }
            }

        except Exception as e:
            _logger.exception("Error in signup API")
            return {
                "code": 500,
                "status": "Failed",
                "message": f"Server error: {str(e)}",
                "data": {}
            }

    @http.route(['/fetch_all_emp_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_all_emp_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            return Response(
                json.dumps({
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid API Key.",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
        if not user_id:
            return Response(
                json.dumps({
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid API Key.",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        env = request.env(user=user_id)

        try:
            # Fetch data directly into dictionary format
            emp_expenses = [
                {
                    "id": exp.id,
                    "name": exp.name or "",
                    "employee": exp.employee_id.name or "",
                    "total_amount": exp.total_amount or 0.0,
                    "bill_reference": exp.reference or "",
                    "status": exp.state or "",
                    "date": exp.date.isoformat() if exp.date else ""
                }
                for exp in env['hr.expense'].sudo().search([])
            ]

            emp_leave = [
                {
                    "id": leave.id,
                    "employee_name": leave.employee_id.name or "",
                    "leave_type": leave.holiday_status_id.name or "",
                    "from": leave.request_date_from.isoformat() if leave.request_date_from else "",
                    "to": leave.request_date_to.isoformat() if leave.request_date_to else "",
                    "number_day": leave.number_of_days_display or 0.0,
                    "Description": leave.name or "",
                    "status": leave.state or "",
                    "first_approver_id": leave.first_approver_id.name if leave.first_approver_id else "",
                    "second_approver_id": leave.second_approver_id.name if leave.second_approver_id else "",
                    "support_document": [
                        {
                            "id": attachment.id,
                            "name": attachment.name,
                            "mimetype": attachment.mimetype,
                            "url": f"/web/content/{attachment.id}?download=true"
                        }
                        for attachment in leave.supported_attachment_ids
                    ],
                }
                for leave in env['hr.leave'].sudo().search([])
            ]

            leave_type = [
                {
                    "id": lt.id,
                    "name": lt.name or ""
                }
                for lt in env['hr.leave.type'].sudo().search([])
            ]

            # Final response with dictionary in "data"
            response = {
                "code": 200,
                "status": "Success",
                "message": "Employee data fetched successfully.",
                "data": {
                    "emp_expenses": emp_expenses,
                    "emp_leave": emp_leave,
                    "leave_type": leave_type
                }
            }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            return Response(
                json.dumps({
                    "code": 500,
                    "status": "Failed",
                    "message": f"Error fetching employee data: {str(e)}",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/fetch_emp_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_emp_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')

        # Validate API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            return Response(
                json.dumps({
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid API Key.",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
        if not user_id:
            return Response(
                json.dumps({
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid API Key.",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        env = request.env(user=user_id)
        emp_id = env['hr.employee'].sudo().search([('user_id', '=', user_id.id)], limit=1)

        try:
            if not emp_id:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Employee data Not Found.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )

            # ---------------- EXPENSES ----------------
            emp_expenses = [
                {
                    "id": expense.id,
                    "name": expense.name or "",
                    "employee": expense.employee_id.name or "",
                    "total_amount": expense.total_amount or 0.0,
                    "bill_reference": expense.reference or "",
                    "status": expense.state or "",
                    "date": expense.date.isoformat() if expense.date else ""
                }
                for expense in request.env['hr.expense'].sudo().search([('employee_id', '=', emp_id.id)])
            ]

            # ---------------- LEAVES ----------------
            emp_leave = [
                {
                    "id": leave.id,
                    "employee_name": leave.employee_id.name or "",
                    "leave_type": leave.holiday_status_id.name or "",
                    "from": leave.request_date_from.isoformat() if leave.request_date_from else "",
                    "to": leave.request_date_to.isoformat() if leave.request_date_to else "",
                    "number_day": leave.number_of_days_display or 0.0,
                    "Description": leave.name or "",
                    "status": leave.state or "",
                    "first_approver_id": leave.first_approver_id.name if leave.first_approver_id else "",
                    "second_approver_id": leave.second_approver_id.name if leave.second_approver_id else ""
                }
                for leave in request.env['hr.leave'].sudo().search([('employee_id', '=', emp_id.id)])
            ]

            # ---------------- LEAVE TYPES ----------------
            leave_types_data = [
                {
                    "id": leave_type.id,
                    "name": leave_type.name or "",
                }
                for leave_type in request.env['hr.leave.type'].sudo().search([])
            ]

            # ---------------- LEAVE ALLOCATION ----------------
            leave_allocation_data = []
            leave_types = request.env['hr.leave.type'].sudo().search([])
            for leave_type in leave_types:
                emp_days = leave_type.get_employees_days([emp_id.id])[emp_id.id]
                days_info = emp_days.get(leave_type.id, {})
                leave_allocation_data.append({
                    "leave_type_id": leave_type.id,
                    "leave_type_name": leave_type.name,
                    "allocated_days": days_info.get('max_leaves', 0.0),
                    "taken_days": days_info.get('leaves_taken', 0.0),
                    "virtual_leaves_taken": days_info.get('virtual_leaves_taken', 0.0),
                    "remaining_days": days_info.get('remaining_leaves', 0.0),
                    "virtual_remaining_days": days_info.get('virtual_remaining_leaves', 0.0),
                })

            # ---------------- FINAL RESPONSE ----------------
            response = {
                "code": 200,
                "status": "Success",
                "message": "Employee data fetched successfully.",
                "data": {
                    "emp_expenses": emp_expenses,
                    "emp_leave": emp_leave,
                    "leave_type": leave_types_data,
                    "leave_allocation_data": leave_allocation_data
                }
            }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            return Response(
                json.dumps({
                    "code": 500,
                    "status": "Failed",
                    "message": f"Error fetching employee data: {str(e)}",
                    "data": {}
                }),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/get_student_list'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_std_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch student data
        try:
            student = request.env['op.student'].sudo().search([])
            print(">>", student)

            if student:
                data = [
                    {
                        "id": std.id,
                        "name": std.name or "",
                        "gender": std.gender or "",
                        "email": std.email or "",
                        "phone": std.mobile or "",
                        "GR_Number": std.gr_no or "",
                        "blood_group": std.blood_group or "",
                        "religion": std.religion or "",
                        "nationality": std.nationality.name if std.nationality else "",
                        "birth_date": std.birth_date.isoformat() if std.birth_date else "",
                        "previous_school": std.previous_school or "",
                        "previous_grade": std.previous_grade or "",
                        "leaving_reason": std.leaving_reason or "",
                        "english_proficiency": std.english_proficiency or "",
                        "native_language": std.native_language or "",
                        "emergency_contact_name": std.emergency_contact_name or "",
                        "emergency_contact_relation": std.emergency_contact_relation or "",
                        "emergency_contact_phone": std.emergency_contact_phone or "",
                        "primary_contact_forename": std.primary_contact_forename or "",
                        "primary_contact_surname": std.primary_contact_surname or "",
                        "primary_contact_phone": std.primary_contact_phone or "",
                        "primary_contact_email": std.primary_contact_email or "",
                        "secondary_contact_forename": std.secondary_contact_forename or "",
                        "secondary_contact_surname": std.secondary_contact_surname or "",
                        "secondary_contact_email": std.secondary_contact_email or "",
                        "allergies": std.allergies or "",
                        "chronic_conditions": std.chronic_conditions or "",
                        "special_needs_details": std.special_needs_details or "",
                        "sibling_names": std.sibling_names or "",
                        "special_needs": std.special_needs or False,
                        "data_protection_consent": std.data_protection_consent or False,
                        "photo_consent": std.photo_consent or False,
                        "medical_consent": std.medical_consent or False,
                        "sibling_at_school": std.sibling_at_school or False,
                        "subscription_charges": std.subscription_charges or 0.0,
                        "term_1_fees": std.term_1_fees or 0.0,
                        "term_2_fees": std.term_2_fees or 0.0,
                        "term_3_fees": std.term_3_fees or 0.0,
                        "birth_cert_issue_date": std.birth_cert_issue_date.isoformat() if std.birth_cert_issue_date else "",
                        "passport_expiry_date": std.passport_expiry_date.isoformat() if std.passport_expiry_date else "",
                        "residency_expiry_date": std.residency_expiry_date.isoformat() if std.residency_expiry_date else "",
                        "enrolment_date": std.enrolment_date.isoformat() if std.enrolment_date else "",
                        "street": std.street or "",
                        "street2": std.street2 or "",
                        "city": std.city or "",
                        "zip": std.zip or "",
                        "state_id": std.state_id.id or 0,
                        "state_name": std.state_id.name or "",
                        "country": {
                            "id": std.country_id.id,
                            "name": std.country_id.name,
                            "code": std.country_id.code,
                        } if std.country_id else None,

                        "image": std.image_1920.decode('utf-8') if std.image_1920 else "",

                    }
                    for std in student
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Student data fetched successfully.",
                    "data": data
                }
            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Student data Not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching student data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/get_student_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def get_std_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        student_id = kw.get('student_id')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch student data
        try:
            std = request.env['op.student'].sudo().search([('id', '=', int(student_id))])

            if std:
                data = {
                    "id": std.id,
                    "name": std.name or "",
                    "gender": std.gender or "",
                    "email": std.email or "",
                    "phone": std.mobile or "",
                    "GR_Number": std.gr_no or "",
                    "blood_group": std.blood_group or "",
                    "religion": std.religion or "",
                    "nationality": std.nationality.name if std.nationality else "",
                    "birth_date": std.birth_date.isoformat() if std.birth_date else "",
                    "previous_school": std.previous_school or "",
                    "previous_grade": std.previous_grade or "",
                    "leaving_reason": std.leaving_reason or "",
                    "english_proficiency": std.english_proficiency or "",
                    "native_language": std.native_language or "",
                    "emergency_contact_name": std.emergency_contact_name or "",
                    "emergency_contact_relation": std.emergency_contact_relation or "",
                    "emergency_contact_phone": std.emergency_contact_phone or "",
                    "primary_contact_forename": std.primary_contact_forename or "",
                    "primary_contact_surname": std.primary_contact_surname or "",
                    "primary_contact_phone": std.primary_contact_phone or "",
                    "primary_contact_email": std.primary_contact_email or "",
                    "secondary_contact_forename": std.secondary_contact_forename or "",
                    "secondary_contact_surname": std.secondary_contact_surname or "",
                    "secondary_contact_email": std.secondary_contact_email or "",
                    "allergies": std.allergies or "",
                    "chronic_conditions": std.chronic_conditions or "",
                    "special_needs_details": std.special_needs_details or "",
                    "sibling_names": std.sibling_names or "",
                    "special_needs": std.special_needs or False,
                    "data_protection_consent": std.data_protection_consent or False,
                    "photo_consent": std.photo_consent or False,
                    "medical_consent": std.medical_consent or False,
                    "sibling_at_school": std.sibling_at_school or False,
                    "subscription_charges": std.subscription_charges or 0.0,
                    "term_1_fees": std.term_1_fees or 0.0,
                    "term_2_fees": std.term_2_fees or 0.0,
                    "term_3_fees": std.term_3_fees or 0.0,
                    "birth_cert_issue_date": std.birth_cert_issue_date.isoformat() if std.birth_cert_issue_date else "",
                    "passport_expiry_date": std.passport_expiry_date.isoformat() if std.passport_expiry_date else "",
                    "residency_expiry_date": std.residency_expiry_date.isoformat() if std.residency_expiry_date else "",
                    "enrolment_date": std.enrolment_date.isoformat() if std.enrolment_date else "",
                    "street": std.street or "",
                    "street2": std.street2 or "",
                    "city": std.city or "",
                    "zip": std.zip or "",
                    "state_id": std.state_id.id or 0,
                    "state_name": std.state_id.name or "",
                    "country": {
                        "id": std.country_id.id,
                        "name": std.country_id.name,
                        "code": std.country_id.code,
                    } if std.country_id else None,

                    "image": std.image_1920.decode('utf-8') if std.image_1920 else "",
                }

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Student data fetched successfully.",
                    "data": data
                }
            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Student data Not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching student data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/update_profile'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    def update_profile(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        payload = {}
        try:
            if request.httprequest.content_type and "application/json" in request.httprequest.content_type:
                payload = json.loads(request.httprequest.data.decode('utf-8'))
            else:
                payload = dict(request.params)
        except Exception:
            payload = {}

        # Validate API Key
        api_key = payload.get('api-key')
        auth_api = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)

        if not auth_api:
            return Response(json.dumps({
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }), content_type='application/json', status=200,
                headers=[('Access-Control-Allow-Origin', '*')])

        try:
            # =====================================================
            # CASE: Update Student
            # =====================================================
            if payload.get('student_id'):
                student = request.env['op.student'].sudo().browse(int(payload.get('student_id')))
                if not student.exists():
                    return Response(json.dumps({
                        "code": 404,
                        "status": "Failed",
                        "message": "Student not found.",
                        "data": {}
                    }), content_type='application/json', status=200,
                        headers=[('Access-Control-Allow-Origin', '*')])

                fields_student = [
                    "name", "gender", "email", "mobile", "gr_no",
                    "blood_group", "religion", "birth_date", "previous_school",
                    "previous_grade", "leaving_reason", "english_proficiency",
                    "native_language", "emergency_contact_name", "emergency_contact_relation",
                    "emergency_contact_phone", "primary_contact_forename", "primary_contact_surname",
                    "primary_contact_phone", "primary_contact_email", "secondary_contact_forename",
                    "secondary_contact_surname", "secondary_contact_email", "allergies",
                    "chronic_conditions", "special_needs_details", "sibling_names",
                    "class", "nationality", "image_1920", "address_home_id"
                ]

                vals = {f: payload[f] for f in fields_student if f in payload}
                if vals:
                    student.sudo().write(vals)

                updated_data = {f: getattr(student, f, False) for f in fields_student}

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Student profile updated successfully.",
                    "data": {"student_id": student.id, "updated_fields": updated_data}
                }

            # =====================================================
            # CASE: Update Employee
            # =====================================================
            else:

                emp_id = request.env['op.parent'].sudo().search([('user_id', '=', auth_api.id)], limit=1)
                _logger.info(f"----------------------: {payload}")
                if not emp_id.exists():
                    return Response(json.dumps({
                        "code": 404,
                        "status": "Failed",
                        "message": "Employee not found.",
                        "data": {}
                    }), content_type='application/json', status=200,
                        headers=[('Access-Control-Allow-Origin', '*')])

                emp_fields = [
                    "email", "mobile",
                    "birthday", "gender"
                ]
                partner_fields = ["email", "mobile","name","street", "street2", "city", "zip", "state_id", "country_id","image_1920"]

                vals = {f: payload[f] for f in emp_fields if f in payload}
                for f in emp_fields:
                    if f in payload:
                        _logger.info(f"----------------------: {payload[f]}")

                partner_vals = {f: payload[f]  for f in partner_fields if f in payload and payload[f] != ''}
                _logger.info(f"--------------->>>>>>>>>>>-------: {vals}")

                partner = emp_id.name
                if partner_vals:
                    if partner:
                        _logger.info(f"----------...................----->>>>>>>>>>>-------: {partner_vals}")
                        partner.sudo().write(partner_vals)
                    # else:
                    #     partner = request.env['res.partner'].sudo().create(partner_vals)
                    #     vals['address_home_id'] = partner.id

                if vals:
                    _logger.info(f"--------------->>>>>>>>>>>-------: {vals}")
                    emp_id.sudo().write(vals)

                # ✅ Build structured employee profile
                # emp_id.user_id.name = emp_id.name
                # employee_profile = {
                #     "employee_id": emp_id.id,
                #     "work_email": emp_id.work_email or "",
                #     "work_phone": emp_id.work_phone or "",
                #     "department": emp_id.department_id.name if emp_id.department_id else False,
                #     "job_id": emp_id.job_id.name if emp_id.job_id else False,
                #     "gender": emp_id.gender,
                #     "nationality": {
                #         "country_id": emp_id.country_id.id if emp_id.country_id else 0,
                #         "name": emp_id.country_id.name if emp_id.country_id else "",
                #         "code": emp_id.country_id.code if emp_id.country_id else ""
                #     },
                #     "birthdate": emp_id.birthday.isoformat() if emp_id.birthday else "",
                #     "address": {
                #         "address_home_id": partner.id if partner else False,
                #         "street": partner.street or "" if partner else "",
                #         "street2": partner.street2 or "" if partner else "",
                #         "city": partner.city or "" if partner else "",
                #         "zip": partner.zip or "" if partner else "",
                #         "state_id": partner.state_id.id if partner and partner.state_id else 0,
                #         "state_name": partner.state_id.name if partner and partner.state_id else "",
                #     },
                #     'image_1920': emp_id.image_1920.decode('utf-8') if emp_id.image_1920 else "",
                # }

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Employee profile updated successfully.",
                    "data": {
                        "user_id": emp_id.user_id.id,
                        "user_name": emp_id.user_id.name or "",
                        # "employee_profile": employee_profile
                    }
                }

            return Response(json.dumps(response, default=str), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            return Response(json.dumps({
                "code": 500,
                "status": "Failed",
                "message": f"Error updating data: {str(e)}",
                "data": {}
            }), content_type='application/json', status=200,
                headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/odoo_connect'], type="http", auth="none", csrf=False, methods=['GET', 'OPTIONS'])
    def odoo_connect(self, **kw):
        # CORS Preflight Handling
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        # Actual GET logic
        login = kw.get('login')
        password = kw.get('password')
        db = request.env.cr.dbname

        if not login or not password:
            response = {
                "code": 400,
                "status": "Failed",
                "message": "Login and password are required.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            request.session.update(http.get_default_session(), db=db)
            uid = request.session.authenticate(db, login, password)

            print(">>>>>>>", uid)
            if not uid:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid login credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )

            env = request.env(user=uid)
            user = env['res.users'].sudo().browse(uid)
            api_key = user.sudo().generate_api(login)

            # Detect user type
            partner = user.partner_id
            if partner.is_student:
                user_type = 'Student'
            elif partner.is_parent:
                user_type = 'Parent'
            else:
                user_type = 'Employee'

            emp_id = env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
            if emp_id:
                employee_profile = {
                    "employee_id": emp_id.id,
                    "work_email": emp_id.work_email,
                    "work_phone": emp_id.work_phone,
                    "department": emp_id.department_id.name,
                    "job_id": emp_id.job_id.name,
                    "nationality": {
                        "country_id": emp_id.country_id.id,
                        "name": emp_id.country_id.name,
                        "code": emp_id.country_id.code,
                    } if emp_id.country_id else None,
                    "birthdate": emp_id.birthday.isoformat() if emp_id.birthday else "",
                    "gender": emp_id.gender,
                    "address":
                        {
                            "address_home_id": emp_id.address_home_id.id,
                            "street": emp_id.address_home_id.street or "",
                            "street2": emp_id.address_home_id.street2 or "",
                            "city": emp_id.address_home_id.city or "",
                            "zip": emp_id.address_home_id.zip or "",
                            "state_id": emp_id.address_home_id.state_id.id or 0,
                            "state_name": emp_id.address_home_id.state_id.name or "",
                        } if emp_id.address_home_id else None,
                    'image_1920': emp_id.image_1920.decode('utf-8') if emp_id.image_1920 else "",

                }

            else:
                employee_profile = []

            response = {
                "code": 200,
                "status": "Success",
                "message": "User login successful",
                "data": {
                    "user_id": user.id,
                    "user_name": user.name or "",
                    "api_key": api_key or "",
                    "user_type": user_type,
                    "employee_profile": employee_profile,
                }
            }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Server Error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/get_state_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def get_state_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        country_id = kw.get('country_id')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch parent data
        try:
            states = request.env['res.country.state'].sudo().search([('country_id', '=', int(country_id))])

            if states:
                data = [
                    {
                        "id": state.id,
                        "name": state.name or "",
                    }
                    for state in states
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "State data fetched successfully.",
                    "data": data
                }

            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "State data not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching State data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/fetch_parent_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_parent_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # ✅ Step 1: Validate API key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # ✅ Step 2: Identify User
        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )

            env = request.env(user=user_id)

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # ✅ Step 3: Fetch Parent Data filtered by user_id
        try:
            # Filter parents where op.parent.user_id == the authenticated user
            parents = env['op.parent'].sudo().search([('user_id', '=', user_id.id)])

            if parents:
                data = [
                    {
                        "id": parent.id,
                        "name": parent.name.name or "",
                        "relationship_id": parent.relationship_id.name or "",
                        "phone": parent.mobile or "",
                        "student_ids": [
                            {
                                "id": student.id,
                                "name": student.name,
                                "email": student.email or "",
                                "gender": student.gender or "",
                                "phone": student.phone or "",
                                "birth_date": student.birth_date.strftime('%Y-%m-%d') if student.birth_date else "",
                                "image": student.image_1920.decode('utf-8') if student.image_1920 else "",
                            }
                            for student in parent.student_ids.sudo()
                        ]
                    }
                    for parent in parents
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Parent data fetched successfully.",
                    "data": data,
                    "user_id": user_id.id,
                }

            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "No parent data found for this user.",
                    "data": {},
                    "user_id": user_id.id,
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching parent data: {str(e)}",
                "data": {},
                "user_id": user_id.id if user_id else None
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/fetch_expense_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_expense_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch expense data
        try:
            expenses = request.env['hr.expense'].sudo().search([])
            if expenses:
                data = [
                    {
                        "id": expense.id,
                        "name": expense.name or "",
                        "employee": expense.employee_id.name or "",
                        "total_amount": expense.total_amount or "",
                        "bill_reference": expense.reference or "",
                        "status": expense.state or "",
                        "date": expense.date.isoformat() if expense.date else ""
                    }
                    for expense in expenses
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "expense data fetched successfully.",
                    "data": data
                }
            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Expense data Not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching expense data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/create_expense'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    def create_expense(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        # Parse incoming JSON or form-data
        payload = {}
        files = []
        try:
            if request.httprequest.content_type and "application/json" in request.httprequest.content_type:
                payload = json.loads(request.httprequest.data.decode('utf-8'))
            else:
                payload = dict(request.params)
                files = request.httprequest.files.getlist('attachments')
        except Exception:
            payload = {}

        api_key = payload.get('api-key')

        # Authenticate API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])
            env = request.env(user=user_id)
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # Extract expense data
        employee_id = payload.get('employee_id')  # Required
        name = payload.get('name')  # Required
        amount = payload.get('amount')  # Required
        reference = payload.get('bill_reference', '')
        date = payload.get('date', False)

        if not employee_id or not name or not amount:
            response = {
                "code": 400,
                "status": "Failed",
                "message": "Missing required fields: employee_id, name, amount.",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # Handle attachments
        attachment_ids = []
        try:
            if files:  # form-data upload
                for f in files:
                    file_data = f.read()
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': f.filename,
                        'datas': base64.b64encode(file_data),
                        'res_model': 'hr.expense',  # ✅ correct model
                        'res_id': 0,
                    })
                    attachment_ids.append(attachment.id)
            else:  # JSON with single "attachment"
                attachment = payload.get('attachment')
                if attachment and attachment.get('filename') and attachment.get('data'):
                    att = request.env['ir.attachment'].sudo().create({
                        'name': attachment['filename'],
                        'mimetype': attachment.get('content_type', 'application/octet-stream'),
                        'datas': attachment['data'],
                        'res_model': 'hr.expense',  # ✅ correct model
                        'res_id': 0,
                    })
                    attachment_ids.append(att.id)
        except Exception as e:
            return Response(json.dumps({
                "code": 500,
                "status": "Failed",
                "message": f"Attachment upload error: {str(e)}",
                "data": {}
            }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])

        # Create Expense
        try:
            company_id = 1  # Example: Main Company
            currency_id = request.env['res.company'].browse(company_id).currency_id.id

            expense = request.env['hr.expense'].sudo().create({
                'employee_id': employee_id,
                'name': name,
                'total_amount': amount,  # ✅ correct field
                'reference': reference,
                'date': date or False,
                'currency_id': currency_id,
                'company_id': company_id,
                'quantity': 1.0,
            })

            if attachment_ids:
                request.env['ir.attachment'].sudo().browse(attachment_ids).write({
                    'res_model': 'hr.expense',
                    'res_id': expense.id,
                })

            response = {
                "code": 200,
                "status": "Success",
                "message": "Expense created successfully.",
                "data": {
                    "id": expense.id,
                    "name": expense.name,
                    "employee": expense.employee_id.name,
                    "total_amount": expense.total_amount,
                    "bill_reference": expense.reference,
                    "date": expense.date.isoformat() if expense.date else "",
                    "currency_id": expense.currency_id.id if expense.currency_id else None,
                    "currency_name": expense.currency_id.name if expense.currency_id else None,
                    "company_id": expense.company_id.id if expense.company_id else None,
                    "company_name": expense.company_id.name if expense.company_id else None,
                    "attachments": [
                        {
                            "id": att.id,
                            "name": att.name,
                            "url": f"/web/content/{att.id}?download=true"
                        }
                        for att in request.env['ir.attachment'].sudo().browse(attachment_ids)
                    ]
                }
            }
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error creating expense: {str(e)}",
                "data": {}
            }

        return Response(json.dumps(response), content_type='application/json', status=200,
                        headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/fetch_leave_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_leave_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Check login credentials

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch leave data
        try:
            leaves = request.env['hr.leave'].sudo().search([])

            if leaves:
                data = [
                    {
                        "id": leave.id,
                        "employee_name": leave.employee_id.name or "",
                        "leave_type": leave.holiday_status_id.name or "",
                        "from": leave.request_date_from.isoformat() if leave.request_date_from else "",
                        "to": leave.request_date_to.isoformat() if leave.request_date_to else "",
                        "number_day": leave.number_of_days_display or "",
                        "Description": leave.name or "",
                        "status": leave.state or "",
                        "first_approver_id": leave.first_approver_id.name or "",
                        "second_approver_id": leave.second_approver_id.name or "",
                        "support_document": [
                            {
                                "id": attachment.id,
                                "name": attachment.name,
                                "mimetype": attachment.mimetype,
                                "url": f"/web/content/{attachment.id}?download=true"
                            }
                            for attachment in leave.supported_attachment_ids
                        ],
                    }
                    for leave in leaves
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "leave data fetched successfully.",
                    "data": data
                }

            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Leave data Not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching leave data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/create_leave'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    def create_leave(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        payload = {}
        files = []
        try:
            if request.httprequest.content_type and "application/json" in request.httprequest.content_type:
                payload = json.loads(request.httprequest.data.decode('utf-8'))
            else:
                payload = dict(request.params)
                files = request.httprequest.files.getlist('attachments')
        except Exception:
            payload = {}

        api_key = payload.get('api-key') or request.httprequest.headers.get('api-key')

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            return Response(json.dumps({
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])

        # Authenticate user
        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            print(">>>.", user_id)
            if not user_id:
                return Response(json.dumps({
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])
            env = request.env(user=user_id)
        except Exception as e:
            return Response(json.dumps({
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])

        # Extract fields
        employee_id = int(payload.get('employee_id', 0))
        leave_type_id = int(payload.get('leave_type_id', 0))
        date_from = payload.get('from')
        date_to = payload.get('to')
        description = payload.get('description', '')

        if not employee_id or not leave_type_id or not date_from or not date_to:
            return Response(json.dumps({
                "code": 400,
                "status": "Failed",
                "message": "Missing required fields: employee_id, leave_type_id, from, to.",
                "data": {}
            }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])

        # Handle attachments
        attachment_ids = []
        try:
            if files:  # form-data upload
                for f in files:
                    file_data = f.read()
                    attachment = request.env['ir.attachment'].sudo().create({
                        'name': f.filename,
                        'datas': base64.b64encode(file_data),
                        'res_model': 'hr.leave',
                        'res_id': 0,
                    })
                    attachment_ids.append(attachment.id)
            else:  # JSON with single "attachment"
                attachment = payload.get('attachment')
                if attachment and attachment.get('filename') and attachment.get('data'):
                    att = request.env['ir.attachment'].sudo().create({
                        'name': attachment['filename'],
                        'mimetype': attachment.get('content_type', 'application/octet-stream'),
                        'datas': attachment['data'],
                        'res_model': 'hr.leave',
                        'res_id': 0,
                    })
                    attachment_ids.append(att.id)
        except Exception as e:
            return Response(json.dumps({
                "code": 500,
                "status": "Failed",
                "message": f"Attachment upload error: {str(e)}",
                "data": {}
            }), content_type='application/json', status=200, headers=[('Access-Control-Allow-Origin', '*')])

        # Create leave request
        try:
            d1 = datetime.strptime(date_from, "%Y-%m-%d")
            d2 = datetime.strptime(date_to, "%Y-%m-%d")

            # Difference in days
            days_count = (d2 - d1).days

            leave = request.env['hr.leave'].sudo().create({
                'employee_id': employee_id,
                'holiday_status_id': leave_type_id,
                'request_date_from': date_from,
                'request_date_to': date_to,
                'name': description,
            })

            print(">>>>>", leave)

            if attachment_ids:
                request.env['ir.attachment'].sudo().browse(attachment_ids).write({'res_id': leave.id})

            response = {
                "code": 200,
                "status": "Success",
                "message": "Leave request created successfully.",
                "data": {
                    "id": leave.id,
                    "employee_name": leave.employee_id.name or "",
                    "leave_type": leave.holiday_status_id.name or "",
                    "from": leave.request_date_from.isoformat() if leave.request_date_from else "",
                    "to": leave.request_date_to.isoformat() if leave.request_date_to else "",
                    "number_of_days_display": leave.number_of_days_display or "",
                    "description": leave.name or "",
                    "status": leave.state or "",
                    "attachments": [
                        {
                            "id": att.id,
                            "name": att.name,
                            "url": f"/web/content/{att.id}?download=true"
                        }
                        for att in request.env['ir.attachment'].sudo().browse(attachment_ids)
                    ]
                }
            }
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error creating leave: {str(e)}",
                "data": {}
            }

        return Response(json.dumps(response), content_type='application/json', status=200,
                        headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/fetch_leave_allocation_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_leave_allocation_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        emp_id = kw.get('employee_id')

        # 🔑 Validate API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {"code": 401, "status": "Failed", "message": "Invalid API Key.", "data": {}}
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        try:
            # Get user
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            if not user_id:
                response = {"code": 401, "status": "Failed", "message": "Invalid api-key credentials.", "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            # Get employee
            emp = request.env['hr.employee'].sudo().search([('id', '=', int(emp_id))], limit=1)
            print(">>>>.", emp_id)
            if not emp:
                response = {"code": 404, "status": "Failed", "message": "No employee found for this user.", "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            # Get all leave types for this employee
            leave_types = request.env['hr.leave.type'].sudo().search([])
            employee = {
                'id': emp.id,
                'name': emp.name
            }

            data = [employee]
            for leave_type in leave_types:
                # Get dictionary for this leave type
                emp_days = leave_type.get_employees_days([emp.id])[emp.id]
                print(">>>>>.", emp_days)
                days_info = emp_days.get(leave_type.id, {})
                print(">>>..", days_info, leave_type.id)

                data.append({
                    "leave_type_id": leave_type.id,
                    "leave_type_name": leave_type.name,
                    "allocated_days": days_info.get('max_leaves', 0.0),
                    "taken_days": days_info.get('leaves_taken', 0.0),
                    "virtual_leaves_taken": days_info.get('virtual_leaves_taken', 0.0),
                    "remaining_days": days_info.get('remaining_leaves', 0.0),
                    "virtual_remaining_days": days_info.get('virtual_remaining_leaves', 0.0),
                })

            response = {
                "code": 200,
                "status": "Success",
                "message": "Leave allocation data fetched successfully.",
                "data": data
            }

            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching leave data: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/fetch_leave_type_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_leave_type_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Check login credentials

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch leave types data
        try:
            leave_types = request.env['hr.leave.type'].sudo().search([])

            if leave_types:
                data = [
                    {
                        "id": leave_type.id,
                        "name": leave_type.name or "",
                    }
                    for leave_type in leave_types
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "leave_type data fetched successfully.",
                    "data": data
                }

            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "leave_type data Not Found.",
                    "data": {}
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching leave_type data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    @http.route(['/create_leave_type'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    def create_leave_type(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        # Parse JSON payload
        try:
            payload = json.loads(request.httprequest.data.decode('utf-8'))
        except Exception:
            payload = {}

        api_key = payload.get('api-key')

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # Authenticate user
        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])
            env = request.env(user=user_id)
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # Extract required fields
        name = payload.get("name")
        requires_allocation = payload.get("requires_allocation", "no")  # "fixed", "no", "accrual"
        request_unit = payload.get("request_unit", "day")  # "day" or "hour"
        leave_validation_type = payload.get("leave_validation_type", "manager")  # "manager", "both", "no_validation"
        unpaid = payload.get("unpaid", False)  # True or False

        if not name or not requires_allocation or not leave_validation_type or not request_unit:
            response = {
                "code": 400,
                "status": "Failed",
                "message": "Missing required fields: name, allocation_type, leave_validation_type, request_unit.",
                "data": {}
            }
            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # Create leave request
        try:
            leave_type = request.env['hr.leave.type'].sudo().create({
                "name": name,
                "requires_allocation": requires_allocation,
                "request_unit": request_unit,
                "leave_validation_type": leave_validation_type,
                "unpaid": unpaid,
            })

            response = {
                "code": 200,
                "status": "Success",
                "message": "Leave type created successfully.",
                "data": {
                    "id": leave_type.id,
                    "name": leave_type.name
                }
            }
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error creating leave type: {str(e)}",
                "data": {}
            }

        return Response(json.dumps(response), content_type='application/json', status=200,
                        headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/fetch_admission_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def fetch_admission_data(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')
        db = request.env.cr.dbname

        # Check API Key
        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        try:
            user_id = request.env['res.users'].sudo().search([('api_key', '=', api_key)], limit=1)
            env = request.env(user=user_id)
            if not user_id:
                response = {
                    "code": 401,
                    "status": "Failed",
                    "message": "Invalid api-key credentials.",
                    "data": {}
                }
                return Response(
                    json.dumps(response),
                    content_type='application/json',
                    status=200,
                    headers=[('Access-Control-Allow-Origin', '*')]
                )
        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Authentication error: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Fetch admission data
        try:
            admissions = request.env['op.admission.register'].sudo().search([])

            if admissions:
                data = [
                    {
                        "id": admission.id,
                        "name": admission.name or "",
                        "course": admission.course_id.name or "",
                        "maximum_admission": admission.max_count or "",
                        "minimum_admission": admission.min_count or "",
                        "required_age": admission.minimum_age_criteria or "",
                        "academic_years_id": admission.academic_years_id.name or "",
                        "start_date": admission.start_date.isoformat() if admission.start_date else "",
                        "end_date": admission.end_date.isoformat() if admission.end_date else "",
                        "applications": [
                            {
                                "id": app.id or "",
                                "application_number": app.application_number or "",
                                "name": app.name or "",
                                "admission_date": app.admission_date.isoformat() if app.admission_date else "",
                                "application_date": app.application_date.isoformat() if app.application_date else "",
                                "course_id": app.course_id.name or "",
                            }
                            for app in admission.admission_ids
                        ]
                    }
                    for admission in admissions
                ]

                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "admission data fetched successfully.",
                    "data": data
                }

            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "admission data not Found.",
                    "data": {},
                }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )


        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error fetching admission data: {str(e)}",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

    # @http.route(['/create_admission'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    # def create_admission(self, **kw):
    #     # Handle CORS Preflight
    #     if request.httprequest.method == 'OPTIONS':
    #         headers = [
    #             ('Access-Control-Allow-Origin', '*'),
    #             ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
    #             ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
    #             ('Content-Length', '0'),
    #             ('Content-Type', 'text/plain'),
    #         ]
    #         return Response("", status=204, headers=headers)

    #     try:
    #         # Parse raw JSON
    #         body_data = request.httprequest.data
    #         json_data = json.loads(body_data.decode('utf-8'))

    #         db = request.env.cr.dbname

    #         # Extract fields from JSON
    #         name = json_data.get("name")
    #         course_id = json_data.get("course_id")
    #         min_count = json_data.get("minimum_admission")
    #         max_count = json_data.get("maximum_admission")
    #         minimum_age_criteria = json_data.get("required_age")
    #         academic_years_id = json_data.get("academic_years_id")
    #         start_date = json_data.get("start_date")
    #         end_date = json_data.get("end_date")

    #         # Required fields check

    #         if not name or not course_id:
    #             raise ValueError("Required fields: 'name' and 'course_id'.")

    #         # Create record
    #         academic_years_id = request.env['op.academic.year'].sudo().search([('id','=',academic_years_id)])
    #         print(">...",academic_years_id)
    #         admission = request.env['op.admission.register'].sudo().create({
    #             "name": name,
    #             "course_id": course_id,
    #             "min_count": min_count,
    #             "max_count": max_count,
    #             "minimum_age_criteria": minimum_age_criteria,
    #             "academic_years_id": academic_years_id.id or 1,
    #             "start_date": start_date,
    #             "end_date": end_date,
    #             "product_id":1,
    #         })

    #         print(">>>>>>>>>",admission)
    #         response = {
    #             "code": 200,
    #             "status": "Success",
    #             "message": "Admission created successfully.",
    #             "data": {
    #                 "id": admission.id,
    #                 "name": admission.name
    #             }
    #         }

    #     except Exception as e:
    #         response = {
    #             "code": 500,
    #             "status": "Failed",
    #             "message": f"Error creating admission: {str(e)}",
    #             "data": {}
    #         }

    #     return Response(json.dumps(response), content_type='application/json', status=200,
    #                     headers=[('Access-Control-Allow-Origin', '*')])

    @http.route(['/admission_master'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def get_admission_master(self, **kw):

        register_data = []
        course_data = []
        fees_term_data = []
        academic_term_data = []
        academic_year_data = []
        department_data = []
        country_data = []

        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        try:

            admission_register = request.env['op.admission.register'].sudo().search([])
            course_ids = request.env['op.course'].sudo().search([])
            batch_ids = request.env['op.batch'].sudo().search([])
            fees_term_ids = request.env['op.fees.terms'].sudo().search([])
            academic_year_ids = request.env['op.academic.year'].sudo().search([])
            academic_term_ids = request.env['op.academic.term'].sudo().search([])
            department_ids = request.env['op.department'].sudo().search([])
            country_ids = request.env['res.country'].sudo().search([('code', '!=', False)])

            if department_ids:
                department_data = [
                    {
                        "id": department.id,
                        "name": department.name or "",
                    }
                    for department in department_ids
                ]

            if country_ids:
                country_data = [
                    {
                        "id": country.id,
                        "name": country.name or "",
                    }
                    for country in country_ids
                ]

            if admission_register:
                register_data = [
                    {
                        "id": admission.id,
                        "name": admission.name or "",
                    }
                    for admission in admission_register
                ]

            if academic_year_ids:
                academic_year_data = [
                    {
                        "id": ay.id,
                        "name": ay.name or "",
                    }
                    for ay in academic_year_ids
                ]

            if academic_term_ids:
                academic_term_data = [
                    {
                        "id": at.id,
                        "name": at.name or "",
                    }
                    for at in academic_term_ids
                ]

            if course_ids:
                course_data = [
                    {
                        "id": course.id,
                        "name": course.name or "",
                    }
                    for course in course_ids
                ]

            if batch_ids:
                batch_data = [
                    {
                        "id": batch.id,
                        "name": batch.name or "",
                    }
                    for batch in batch_ids
                ]

            if fees_term_ids:
                fees_term_data = [
                    {
                        "id": fees_term.id,
                        "name": fees_term.name or "",
                    }
                    for fees_term in fees_term_ids
                ]


            else:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "admission data not Found.",
                    "data": {},
                }

            data = {
                'register_data': register_data,
                'course_data': course_data,
                'batch_data': batch_data,
                'fees_term_data': fees_term_data,
                'academic_term_data': academic_term_data,
                'academic_year_data': academic_year_data,
                'department_data': department_data,
                'nationality_data': country_data,
            }

            response = {
                "code": 200,
                "status": "Success",
                "message": "admission data fetched successfully.",
                "data": data
            }

            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )


        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error  admission master: {str(e)}",
                "data": {}
            }

        return Response(
            json.dumps(response),
            content_type='application/json',
            status=200,
            headers=[('Access-Control-Allow-Origin', '*')]
        )

    @http.route(['/create_admission'], type='http', auth='none', methods=['POST', 'OPTIONS'], csrf=False)
    def create_admission(self, **kw):
        # Handle CORS Preflight
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        try:
            # Parse JSON
            json_data = json.loads(request.httprequest.data.decode('utf-8'))

            # Validate required fields
            required_fields = [
                'first_name', 'last_name', 'birth_date', 'gender',
                'email', 'phone', 'street', 'course_id', 'batch_id',
                'primary_contact_phone', 'register_id',
            ]
            missing_fields = [field for field in required_fields if not json_data.get(field)]
            if missing_fields:
                raise ValueError("Missing required fields: " + ", ".join(missing_fields))

            # Validate birth_date format
            if json_data.get('birth_date'):
                try:
                    fields.Date.from_string(json_data['birth_date'])
                except ValueError:
                    raise ValueError("Invalid birth date format")

            # Handle file uploads from base64 strings
            file_mapping = {
                'id_picture': ('id_picture', 'id_picture_filename'),
                'passport_copy': ('passport_picture', 'passport_picture_filename'),
                'birth_certificate': ('birth_certificate_copy', 'birth_certificate_filename'),
                'vaccination_record': ('vaccination_record', 'vaccination_filename'),
                'report_card': ('last_report_card', 'report_card_filename')
            }

            file_data = {}
            required_docs = ['id_picture', 'passport_copy', 'birth_certificate']

            # file_path = "/home/chirag/Music/unnamed.jpg"

            # Read file and encode as Base64
            # with open(file_path, "rb") as file:
            #     encoded_string = base64.b64encode(file.read()).decode("utf-8")

            # print(">>>>>.",encoded_string)

            # for doc in required_docs:
            #     if not json_data.get(doc):
            #         raise ValueError("Please upload all required documents")

            for form_field, (model_binary_field, model_filename_field) in file_mapping.items():
                if json_data.get(form_field):
                    try:
                        file_data[model_binary_field] = base64.b64encode(base64.b64decode(json_data[form_field]))
                        file_data[model_filename_field] = json_data.get(model_filename_field)

                    except Exception:
                        raise ValueError(f"Invalid base64 encoding for {form_field}")
                    file_data[model_filename_field] = json_data.get(f"{form_field}_filename", f"{form_field}.file")

            # Prepare values for creation
            admission_vals = {
                'name': json_data.get('first_name', '').strip() + " " + json_data.get('last_name', '').strip(),
                'first_name': json_data.get('first_name', '').strip(),
                'middle_name': json_data.get('middle_name', '').strip(),
                'last_name': json_data.get('last_name', '').strip(),
                'birth_date': fields.Date.from_string(json_data['birth_date']) if json_data.get('birth_date') else None,
                'gender': json_data.get('gender'),
                'religion': json_data.get('religion'),
                'blood_group': json_data.get('blood_group'),
                'nationality': int(json_data.get('nationality', 0)) if json_data.get('nationality') else None,
                'register_id': int(json_data.get('register_id', 0)) if json_data.get('register_id') else None,
                'email': json_data.get('email', '').strip(),
                'phone': json_data.get('phone', '').strip(),
                'mobile': json_data.get('mobile', '').strip() or json_data.get('phone', '').strip(),
                'street': json_data.get('street', '').strip(),
                'city': json_data.get('city', '').strip(),
                'zip': json_data.get('zip', '').strip(),
                'country_id': int(json_data.get('country_id', 0)) if json_data.get('country_id') else None,

                'course_id': int(json_data.get('course_id', 0)) if json_data.get('course_id') else None,
                'batch_id': int(json_data.get('batch_id', 0)) if json_data.get('batch_id') else None,
                'previous_school': json_data.get('previous_school', '').strip(),
                'previous_grade': json_data.get('previous_grade', '').strip(),
                'leaving_reason_previous': json_data.get('leaving_reason', '').strip(),
                'native_language': json_data.get('native_language', '').strip(),
                'english_proficiency': json_data.get('english_proficiency'),

                'allergies': json_data.get('allergies', '').strip(),
                'chronic_conditions': json_data.get('chronic_conditions', '').strip(),
                'emergency_contact_name': json_data.get('emergency_contact_name', '').strip(),
                'emergency_contact_relation': json_data.get('emergency_contact_relation', '').strip(),
                'emergency_contact_phone': json_data.get('emergency_contact_phone', '').strip(),

                'primary_contact_forename': json_data.get('primary_contact_forename', '').strip(),
                'primary_contact_surname': json_data.get('primary_contact_surname', '').strip(),
                'primary_contact_phone': json_data.get('primary_contact_phone', '').strip(),
                'primary_contact_email': json_data.get('primary_contact_email', '').strip(),
                'secondary_contact_forename': json_data.get('secondary_contact_forename', '').strip(),
                'secondary_contact_surname': json_data.get('secondary_contact_surname', '').strip(),
                'secondary_contact_email': json_data.get('secondary_contact_email', '').strip(),

                'data_protection_consent': bool(json_data.get('data_consent')),
                'photo_consent': bool(json_data.get('photo_consent')),
                'medical_consent': bool(json_data.get('medical_consent')),
                'fees_term_id': int(json_data.get('fees_term_id', 0)) if json_data.get('fees_term_id') else None,

                'state': 'submit',
                'company_id': json_data.get('company_id', request.env.company.id),
            }

            admission_vals.update(file_data)

            # Create Admission
            admission = request.env['op.admission'].sudo().create(admission_vals)

            response = {
                "code": 200,
                "status": "Success",
                "message": "Admission created successfully.",
                "data": {
                    "id": admission.id,
                    "application_number": admission.application_number,
                    "name": admission.name
                }
            }

        except Exception as e:
            response = {
                "code": 500,
                "status": "Failed",
                "message": f"Error creating admission: {str(e)}",
                "data": {}
            }

        return Response(
            json.dumps(response),
            content_type='application/json',
            status=200,
            headers=[('Access-Control-Allow-Origin', '*')]
        )

    @http.route(['/odoo_logout'], type='http', auth='none', csrf=False, methods=['POST', 'OPTIONS'])
    def odoo_logout(self, **kw):
        # Handle CORS Preflight Request
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'POST, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        api_key = kw.get('api-key')

        if not api_key:
            response = {
                "code": 400,
                "status": "Failed",
                "message": "API Key missing",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        print(">....", api_key)

        auth_api = self.auth_api_key(api_key)
        if not auth_api:
            response = {
                "code": 401,
                "status": "Failed",
                "message": "Invalid API Key.",
                "data": {}
            }
            return Response(
                json.dumps(response),
                content_type='application/json',
                status=200,
                headers=[('Access-Control-Allow-Origin', '*')]
            )

        # Delete API Key
        user = request.env['res.users'].sudo().search([
            ('api_key', 'ilike', api_key)
        ], limit=1)

        if user:
            user.sudo().write({'api_key': ''})

        # Logout session
        request.session.logout()
        request.session.clear()

        response = {
            "code": 200,
            "status": "Success",
            "message": "User logged out successfully and token deleted",
            "data": {}
        }

        return Response(
            json.dumps(response),
            content_type='application/json',
            status=200,
            headers=[('Access-Control-Allow-Origin', '*')]
        )

    @http.route('/payment/invoice', type='http', auth='none', methods=['GET'], csrf=False)
    def download_invoice(self, **kw):
        """
        API endpoint to download invoice PDF for a school.payment.installment.
        Example URL:
          /school/payment/invoice/download?id=45&api-key=XXXX
        """
        api_key = kw.get('api-key')
        record_id = kw.get('id')
        payment_type = kw.get('type')

        # --- Validate API Key ---
        if not api_key:
            return request.make_response(
                json.dumps({
                    "code": 400,
                    "status": "failed",
                    "message": "API Key missing",
                    "data": {}
                }),
                headers=[('Content-Type', 'application/json')]
            )

        if not self.auth_api_key(api_key):
            return request.make_response(
                json.dumps({
                    "code": 401,
                    "status": "failed",
                    "message": "Invalid API Key"
                }),
                headers=[('Content-Type', 'application/json')]
            )

        try:

            if not record_id or not payment_type:
                response = {"code": 400, "status": "Failed",
                            "message": "Missing required parameters (id or type ['registration','subscription','installment']).",
                            "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            # ✅ Model mapping
            model_mapping = {
                'registration': 'school.registration.fee',
                'subscription': 'school.subscription.charge',
                'installment': 'school.payment.installment'
            }

            model_name = model_mapping.get(payment_type)
            if not model_name:
                response = {"code": 400, "status": "Failed", "message": "Invalid payment type.", "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            # ✅ Fetch record
            record = request.env[model_name].sudo().browse(int(record_id))

            if payment_type == 'subscription':
                if not record.exists() or not record.move_id:
                    return request.make_response(
                        json.dumps({
                            "code": 404,
                            "status": "failed",
                            "message": "No invoice linked to this Payment"
                        }),
                        headers=[('Content-Type', 'application/json')]
                    )

                invoice = record.move_id.sudo()
            else:
                if not record.exists() or not record.invoice_id:
                    return request.make_response(
                        json.dumps({
                            "code": 404,
                            "status": "failed",
                            "message": "No invoice linked to this Payment"
                        }),
                        headers=[('Content-Type', 'application/json')]
                    )

                invoice = record.invoice_id.sudo()

            # ✅ Correct report for Odoo 16 invoices
            pdf, _ = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
                'account.report_invoice_with_payments', [invoice.id]
            )

            # --- Prepare and return PDF ---
            pdfhttpheaders = [
                ('Content-Type', 'application/pdf'),
                ('Content-Length', len(pdf)),
                ('Content-Disposition', f'attachment; filename=invoice_{invoice.name}.pdf'),
                ('Access-Control-Allow-Origin', '*'),
            ]
            return request.make_response(pdf, headers=pdfhttpheaders)

        except Exception as e:
            return request.make_response(
                json.dumps({
                    "code": 500,
                    "status": "failed",
                    "message": f"Server Error: {str(e)}"
                }),
                headers=[('Content-Type', 'application/json')]
            )

    # @http.route(['/get_receipt_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    # def get_receipt_data(self, **kw):
    #     """Fetch payment data by student_id with API key."""
    #     # --- Handle CORS Preflight ---
    #     if request.httprequest.method == 'OPTIONS':
    #         headers = [
    #             ('Access-Control-Allow-Origin', '*'),
    #             ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
    #             ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
    #             ('Content-Length', '0'),
    #             ('Content-Type', 'text/plain'),
    #         ]
    #         return Response("", status=204, headers=headers)

    #     # --- Get Parameters ---
    #     api_key = kw.get('api-key')
    #     student_id = kw.get('student_id')

    #     # --- Validate API Key ---
    #     if not self.auth_api_key(api_key):
    #         return Response(
    #             json.dumps({
    #                 "code": 401,
    #                 "status": "Failed",
    #                 "message": "Invalid or missing API Key.",
    #                 "data": {}
    #             }),
    #             content_type='application/json',
    #             status=200,
    #             headers=[('Access-Control-Allow-Origin', '*')]
    #         )

    #     # --- Validate student_id ---
    #     if not student_id:
    #         return Response(
    #             json.dumps({
    #                 "code": 400,
    #                 "status": "Failed",
    #                 "message": "student_id is required.",
    #                 "data": {}
    #             }),
    #             content_type='application/json',
    #             status=200,
    #             headers=[('Access-Control-Allow-Origin', '*')]
    #         )

    #     # --- Search payments ---
    #     payment_ids = request.env['account.payment'].sudo().search(
    #         [('student_id', '=', int(student_id))])

    #     if not payment_ids:
    #         return Response(
    #             json.dumps({
    #                 "code": 404,
    #                 "status": "Failed",
    #                 "message": "No Receipt found for this student.",
    #                 "data": {}
    #             }),
    #             content_type='application/json',
    #             status=200,
    #             headers=[('Access-Control-Allow-Origin', '*')]
    #         )

    #     # --- Build Response Data ---
    #     data_list = []
    #     for pay in payment_ids:
    #         data_list.append({
    #             "Payment Number": pay.name if pay.name else "",
    #             "type": 'Receipt' if pay.payment_id else 'Payments',
    #             "paymentid": pay.payment_id.id if pay.payment_id else pay.id,
    #             "student_id": pay.student_id.id,
    #             "student_name": pay.student_id.name,
    #             "amount": pay.amount_total,
    #             "currency": pay.currency_id.name,
    #             "payment_date": str(pay.date),
    #             "journal": pay.journal_id.name,
    #             "state": pay.state,

    #         })

    #     # --- Success Response ---
    #     return Response(
    #         json.dumps({
    #             "code": 200,
    #             "status": "Success",
    #             "message": "Receipt data fetched successfully.",
    #             "data": data_list
    #         }),
    #         content_type='application/json',
    #         status=200,
    #         headers=[('Access-Control-Allow-Origin', '*')]
    #     )

    @http.route(['/get_receipt_data'], type='http', auth='none', methods=['GET', 'OPTIONS'], csrf=False)
    def get_receipt_data(self, **kw):
        """Fetch payment receipt data by student_id with API key."""

        # --- Handle CORS Preflight ---
        if request.httprequest.method == 'OPTIONS':
            headers = [
                ('Access-Control-Allow-Origin', '*'),
                ('Access-Control-Allow-Methods', 'GET, OPTIONS'),
                ('Access-Control-Allow-Headers', 'Origin, Content-Type, Accept, Authorization'),
                ('Content-Length', '0'),
                ('Content-Type', 'text/plain'),
            ]
            return Response("", status=204, headers=headers)

        # --- Parameters ---
        api_key = kw.get('api-key')
        student_id = kw.get('student_id')

        # --- Validate API Key ---
        if not self.auth_api_key(api_key):
            return Response(json.dumps({
                "code": 401,
                "status": "Failed",
                "message": "Invalid or missing API Key.",
                "data": {}
            }), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        # --- Validate student_id ---
        if not student_id:
            return Response(json.dumps({
                "code": 400,
                "status": "Failed",
                "message": "student_id is required.",
                "data": {}
            }), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        try:
            student_id = int(student_id)

            # ============================================================
            # STEP 1 → Get Installments → Get Invoice Records
            # ============================================================

            installments = request.env['school.payment.installment'].sudo().search([
                ('student_id', '=', student_id)
            ])
            invoice_moves = installments.mapped('invoice_id')

            if not invoice_moves:
                response = {
                    "code": 404,
                    "status": "Failed",
                    "message": "No invoices found for this student.",
                    "data": []
                }
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            invoice_names = invoice_moves.mapped('name')

            # --- Search Payments ---
            payment_ids = False
            if invoice_names:
                payment_ids = request.env['account.payment'].sudo().search(
                    [('ref', 'in', invoice_names)], limit=50, order="date desc"
                )

            # --- Build Data List ---
            data_list = []
            _logger.info(f"Ottu Sandbox Payment----------------------: {invoice_moves}")

            for invoice in invoice_moves:
                payment_ids=invoice._get_reconciled_payments()
                _logger.info(f"Ottu Sandbox Payment------------------........----: {payment_ids}")
                for pay in payment_ids:

                    # SAFETY → Ensure all numeric fields NEVER return bool
                    amount_value = float(pay.amount or 0.0)

                    data_list.append({
                        "Payment Number": pay.name or "",
                        "type": "Receipt" if pay.payment_id else "Payment",
                        "paymentid": pay.payment_id.id if pay.payment_id else pay.id,
                        "student_id": pay.student_id.id or 0,
                        "student_name": pay.student_id.name or "",
                        "amount": amount_value,  # FIXED
                        "currency": pay.currency_id.name or "",
                        "payment_date": str(pay.date) if pay.date else "",
                        "journal": pay.journal_id.name or "",
                        "state": (pay.state or "").capitalize(),
                    })

                _logger.info(f"Ottu Sandbox Payment: {data_list}")

            response = {
                "code": 200,
                "status": "Success",
                "message": "Receipt data fetched successfully.",
                "data": data_list
            }
            if len(data_list)==0:
                response = {
                    "code": 200,
                    "status": "Success",
                    "message": "Receipt data Not Found.",
                    "data": []
                }

            return Response(json.dumps(response), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])

        except Exception as e:
            _logger.exception("Error in /get_receipt_data")
            return Response(json.dumps({
                "code": 500,
                "status": "Failed",
                "message": f"Server error: {str(e)}",
                "data": {}
            }), content_type='application/json', status=200,
                            headers=[('Access-Control-Allow-Origin', '*')])



    @http.route('/download/receipt', type='http', auth='none', methods=['GET'], csrf=False)
    def download_receipt(self, **kw):
        """
        API endpoint to download invoice PDF for a school.payment.installment.
        Example URL:
          /school/payment/invoice/download?id=45&api-key=XXXX
        """
        api_key = kw.get('api-key')
        payment_id = kw.get('payment_id')

        # --- Validate API Key ---
        if not api_key:
            return request.make_response(
                json.dumps({
                    "code": 400,
                    "status": "failed",
                    "message": "API Key missing",
                    "data": {}
                }),
                headers=[('Content-Type', 'application/json')]
            )

        if not self.auth_api_key(api_key):
            return request.make_response(
                json.dumps({
                    "code": 401,
                    "status": "failed",
                    "message": "Invalid API Key"
                }),
                headers=[('Content-Type', 'application/json')]
            )

        try:

            if not payment_id:
                response = {"code": 400, "status": "Failed", "message": "Missing required parameters Payment Id.",
                            "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            record = request.env['account.payment'].sudo().browse(int(payment_id))

            if not record.exists():
                return request.make_response(
                    json.dumps({
                        "code": 404,
                        "status": "failed",
                        "message": "No  Payment Receipt Found"
                    }),
                    headers=[('Content-Type', 'application/json')]
                )

            pdf, _ = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
                'accounting_pdf_reports.action_report_account_payment_receipt', [record.id]
            )

            # --- Prepare and return PDF ---
            pdfhttpheaders = [
                ('Content-Type', 'application/pdf'),
                ('Content-Length', len(pdf)),
                ('Content-Disposition', f'attachment; filename=receipt_{record.name}.pdf'),
                ('Access-Control-Allow-Origin', '*'),
            ]
            return request.make_response(pdf, headers=pdfhttpheaders)

        except Exception as e:
            return request.make_response(
                json.dumps({
                    "code": 500,
                    "status": "failed",
                    "message": f"Server Error: {str(e)}"
                }),
                headers=[('Content-Type', 'application/json')]
            )


    @http.route('/download/statement', type='http', auth='none', methods=['GET'], csrf=False)
    def download_statement(self, **kw):
        """
        API endpoint to download invoice PDF for a school.payment.installment.
        Example URL:
          /school/payment/invoice/download?id=45&api-key=XXXX
        """
        api_key = kw.get('api-key')
        parent_id = kw.get('parent_id')

        # --- Validate API Key ---
        if not api_key:
            return request.make_response(
                json.dumps({
                    "code": 400,
                    "status": "failed",
                    "message": "API Key missing",
                    "data": {}
                }),
                headers=[('Content-Type', 'application/json')]
            )

        if not self.auth_api_key(api_key):
            return request.make_response(
                json.dumps({
                    "code": 401,
                    "status": "failed",
                    "message": "Invalid API Key"
                }),
                headers=[('Content-Type', 'application/json')]
            )

        try:

            if not parent_id:
                response = {"code": 400, "status": "Failed", "message": "Missing required parameters parent_id.",
                            "data": {}}
                return Response(json.dumps(response), content_type='application/json', status=200,
                                headers=[('Access-Control-Allow-Origin', '*')])

            record = request.env['op.parent'].sudo().search([('user_id','=',int(parent_id))])

            if not record.exists():
                return request.make_response(
                    json.dumps({
                        "code": 404,
                        "status": "failed",
                        "message": "No  parent Record Found"
                    }),
                    headers=[('Content-Type', 'application/json')]
                )

            pdf, _ = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
                'uus_parent_extension.action_report_parent_statement', [record.id]
            )

            # --- Prepare and return PDF ---
            pdfhttpheaders = [
                ('Content-Type', 'application/pdf'),
                ('Content-Length', len(pdf)),
                ('Content-Disposition', f'attachment; filename=receipt_{record.name}.pdf'),
                ('Access-Control-Allow-Origin', '*'),
            ]
            return request.make_response(pdf, headers=pdfhttpheaders)

        except Exception as e:
            return request.make_response(
                json.dumps({
                    "code": 500,
                    "status": "failed",
                    "message": f"Server Error: {str(e)}"
                }),
                headers=[('Content-Type', 'application/json')]
            )
