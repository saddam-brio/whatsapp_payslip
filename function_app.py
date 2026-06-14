import azure.functions as func
import logging
import os
from json import loads, dumps
from requests import post, get
from azure.servicebus import ServiceBusClient, ServiceBusMessage
import re

app = func.FunctionApp()

@app.service_bus_topic_trigger(arg_name="azservicebus", subscription_name="whatsappNotifier", topic_name="whatsapppayslipnotification",
                               connection="SERVICE_BUS_CONNECTION_STRING") 
def sendPayslip(azservicebus: func.ServiceBusMessage):
    logging.info('Whatsapp messenger process started.')
    data = azservicebus.get_body().decode('utf-8')
    if data:
        data = loads(data)
        statuscode = None
        statuscode, response = send_message(data)
        to = data.get("to")
        if statuscode:
            publish_response(statuscode, response, data)
            if statuscode in range(200,299):
                logging.info(f'Whatsapp message send successfully to {to}')
                return None
            else:
                logging.info(f'Whatsapp message not send successfully to {to}')
                return None
    else:
        logging.log(f"Data not found")
        return None
    
def send_message(data):
    try:
        whatsappid = os.getenv("WhatsappId")
        payslip_template_id = os.getenv("payslip_template_id")
        url = f"https://graph.facebook.com/v18.0/{whatsappid}/messages"
        access_token = os.getenv("AccessToken")
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        logging.info(f'Loaded Data: {data}')
        template_id = data.get("template_id")
        payslip_template_name = os.getenv("payslip_template_name")
        to = data.get("to")
        message_type = data.get("message_type")
        json_data = data.get("json_data")
        if template_id == payslip_template_id:
            logging.info(f"Paysilp process")
            employee_name = json_data.get("full_name")
            filename = json_data.get("file_name")
            file_path = json_data.get("file_path")
            company_name = json_data.get("company_name")
            payslip_month_year = json_data.get("payslip_month_year")
            payload = {
                "messaging_product": "whatsapp",
                "to": to,
                "type": "template",
                "template": {
                    "name": payslip_template_name,
                    "language": {
                        "code": "en_US"
                    },
                    "components": [{
                            "type": "header",
                            "parameters": [{
                                "type": "document",
                                "document": {
                                    "filename": filename,
                                    "link": file_path
                                }
                            }]
                        },
                        {
                            "type": "body",
                            "parameters": [{
                                "type": "text",
                                "text": employee_name
                                },
                                {
                                "type": "text",
                                "text": payslip_month_year
                                },
                                {
                                "type": "text",
                                "text": company_name
                            }]
                        }
                    ]
                }
            }
        else:
            message = json_data.message("message", "hellow world")
            payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "template",
                "template": {
                    "name": message,
                    "language": {"code": "en_US"}
                }
            }
        response = post(url, headers=headers, json=payload)
        logging.info(f'response: {response.text}')
        return response.status_code, response.json()
    except Exception as e:
        return 404, {}


def publish_response(status_code, response, data):
    try:
        connection_str = os.environ['SERVICE_BUS_CONNECTION_STRING']
        topic_name = os.environ['SERVICE_BUS_LOGS_TOPIC']
        if status_code in range(200,299):
            message_body = {
                "status": "success",
                "message": "Whatsapp message sent successfully.",
                "request_body": data
            }
        else:
            error_message = response.get("error").get("message")
            error_code = response.get("error").get("code")
            message_body = {
                "status": "failed",
                "message": error_message,
                "error_code": error_code,
                "request_body": data
            }
        servicebus_client = ServiceBusClient.from_connection_string(conn_str=connection_str)
        sender = servicebus_client.get_topic_sender(topic_name=topic_name)
        with sender:
            message = ServiceBusMessage(dumps(message_body))
            sender.send_messages(message)
            logging.info("Sent a single message to the topic: {}".format(topic_name))
        servicebus_client.close()
        return True
    except Exception as e:
        logging.info(f"Exception: {e}")
        return False

@app.route(route='whatsappfunctions', auth_level=func.AuthLevel.ANONYMOUS)
def whatsappfunctions(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('HTTP trigger function processed a request.')
    response = whatsapp_options(req)
    return func.HttpResponse(response, mimetype="application/json")

def whatsapp_options(request):
    try:
        logging.info('whatsapp webhook.........')
        logging.info(dir(request))
        data = loads(request.get_body()) if request.get_body() else {}
        #TODO Initial Call for one time for hub.challenge config
        data = request.params
        # challenge = data.get('hub.challenge')
        # logging.info(f"Post data: {challenge}")
        # if challenge:
        #     return challenge
        # else:
        #     return ""
        logging.info(f"Post data: {data}")
        if 'entry' in data and isinstance(data['entry'], list) and len(data['entry']) > 0:
            entry = data['entry'][0]
            logging.info(entry)
            changes = entry.get('changes', [])
            logging.info(changes)
            for change in changes:
                value = change.get('value', {})
                if 'messaging_product' in value and value['messaging_product'] == 'whatsapp':
                    if change.get('field') == 'messages':
                        messages = value.get('messages', [])[0]
                        logging.info(f"Messages: {messages}")
                        sender = messages.get('from')
                        logging.info(f"Sender: {sender}")
                        message_type = messages.get('type')

                        if message_type == 'text':
                            access_token = get_access_token(sender)
                            message_text = messages.get('text', {}).get('body', '').lower()
                            print('Text Message:', message_text)

                            if message_text:
                                if re.search(r'\bopt[-\s]?out\b', message_text, re.IGNORECASE):
                                    send_confirmation_message(sender, 'opt-out')
                                elif re.search(r'\bopt[-\s]?in\b', message_text, re.IGNORECASE):
                                    send_confirmation_message(sender, 'opt-in')
                                else:
                                    send_select_options(sender, "Sorry, I didn't understand your request. Please choose an option from below:")
                                    
                        elif message_type == 'interactive':
                                interactive = messages.get('interactive', {})
                                interactive_type = interactive.get('type')
                                if interactive_type == 'button_reply':
                                    button_payload = interactive.get('button_reply', {}).get('id', '').lower()
                                    button_text = interactive.get('button_reply', {}).get('title', '').lower()
                                    if button_payload.endswith('_yes'):
                                        request_type = button_payload.replace('_yes', '')
                                        if request_type == 'opt-out':
                                            send_success_message(sender, "You have successfully opted out.")
                                        elif request_type == 'opt-in':
                                            send_success_message(sender, "You have successfully opted in.")
                                    elif button_payload.endswith('_no'):
                                        request_type = button_payload.replace('_no', '')
                                        send_error_message(sender, f"You have declined the {request_type} request.")
                                elif interactive_type == 'list_reply':
                                    selected_option = interactive.get('list_reply', {}).get('id', '').lower()
                                    if re.search(r'\bopt[-\s]?out\b', selected_option, re.IGNORECASE):
                                        send_confirmation_message(sender, 'opt-out')
                                    elif re.search(r'\bopt[-\s]?in\b', selected_option, re.IGNORECASE):
                                        send_confirmation_message(sender, 'opt-in')
            return dumps({'status': 'success'})
        else:
            return dumps({'error': 'Invalid account ID'})
    except Exception as e:
        return dumps(f'{e}')
    

def get_access_token(phone_number):
    api_key = os.environ['APIKEY']
    url = os.environ["TokenGenerateURL"] + phone_number
    logging.info(f"URL: "+url)
    headers= {
        "apiKey": api_key
    }
    try:
        response = get(url, headers=headers)
        if response.status_code == 200:
            access_token = response.get("access_token")
            return access_token
        else:
            return ""
    except Exception as e:
        return ""
            

def perform_actions(phone_number, option, access_token):
    try:
        action_url = os.environ["ActionsSubmitURL"] + phone_number
        headers = {
            "access_token": access_token
        }
        resp = post(action_url, headers=headers)
        if resp.status_code == 200:
            return True
        else:
            return False
    except Exception as e:
        logging.info(f"Something went wrong. Exception: "+ e)
        return False
    
def send_confirmation_message(sender, type_of_request):
    access_token = get_access_token(sender)
    if access_token:
        facebook_url = os.getenv("FacebookURL")
        facebook_access_token = os.getenv("AccessToken")
        headers = {
            "Authorization": f"Bearer {facebook_access_token}",
            "Content-Type": "application/json"
        }

        if type_of_request == 'opt-out':
            message_text_req = 'Are you sure you want to stop receiving payslip messages? Click "Yes" to stop or "No" to continue.'
        elif type_of_request == 'opt-in':
            message_text_req = 'Are you sure you want to continue receiving payslip messages? Click "Yes" to continue or "No" to stop.'
        else:
            logging.error("Invalid request type")
            return

        json_data = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": "interactive",
            "interactive": {
                "type": "button",
                "header": {
                    "type": "text",
                    "text": "Confirmation"
                },
                "body": {
                    "text": message_text_req
                },
                "action": {
                    "buttons": [
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"{type_of_request}_yes",
                                "title": "Yes"
                            }
                        },
                        {
                            "type": "reply",
                            "reply": {
                                "id": f"{type_of_request}_no",
                                "title": "No"
                            }
                        }
                    ]
                }
            }
        }

        try:
            response = post(facebook_url, headers=headers, json=json_data)
            logging.info(f'response: {response.text}')
            return response.status_code, response.json()
        except Exception as e:
            logging.error(f"Error sending message: {e}")
    else:
        logging.error("Failed to retrieve access token.")
    
def send_select_options(sender, error_message):
    access_token = get_access_token(sender)
    if access_token:
        facebook_url = os.getenv("FacebookURL")
        facebook_access_token = os.getenv("AccessToken")
        headers = {
            "Authorization": f"Bearer {facebook_access_token}",
            "Content-Type": "application/json"
        }
        json_data = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": "interactive",
            "interactive": {
                "type": "list",
                "body": {
                    "text": error_message
                },
                "action": {
                    "button": "Choose an option",
                    "sections": [
                        {
                            "title": "Options",
                            "rows": [
                                {"id": "opt-out", "title": "Payslip Opt-Out"},
                                {"id": "opt-in", "title": "Payslip Opt-In"}
                            ]
                        }
                    ]
                }
            }
        }

        try:
            response = post(facebook_url, headers=headers, json=json_data)
            logging.info(f'response: {response.text}')
            return response.status_code, response.json()
        except Exception as e:
            logging.error(f"Failed to send select options message: {e}")
            return False
        
def send_success_message(sender, message):
    access_token = get_access_token(sender)
    if access_token:
        facebook_url = os.getenv("FacebookURL")
        facebook_access_token = os.getenv("AccessToken")
        headers = {
            "Authorization": f"Bearer {facebook_access_token}",
            "Content-Type": "application/json"
        }
        json_data = {
            'messaging_product': 'whatsapp',
            'to': sender,
            'text': {
                'body': message
            }
        }
        try:
            response = post(facebook_url, headers=headers, json=json_data)
            logging.info(f'response: {response.text}')
            return response.status_code, response.json()
        except Exception as e:
            logging.error(f"Failed to send select success message: {e}")
            return False
def send_error_message(sender, error_message):
    access_token = get_access_token(sender)
    if access_token:
        facebook_url = os.getenv("FacebookURL")
        facebook_access_token = os.getenv("AccessToken")
        headers = {
            "Authorization": f"Bearer {facebook_access_token}",
            "Content-Type": "application/json"
        }
        json_data = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": sender,
            "type": "text",
            "text": {
                "body": error_message
            }
        }
        try:
            response = post(facebook_url, headers=headers, json=json_data)
            logging.info(f'response: {response.text}')
            return response.status_code, response.json()
        except Exception as e:
            logging.error(f"Failed to send error message: {e}")
            return False

