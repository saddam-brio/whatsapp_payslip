"""
Reference / scratch Django webhook handler for the WhatsApp Cloud API.

NOTE: This file is NOT used by the Azure Functions app (`function_app.py`).
It is kept only as a Django-style reference implementation of the same
opt-in / opt-out flow.

All credentials are read from environment variables — never hard-code tokens:

    WHATSAPP_ACCESS_TOKEN   Facebook/Meta Graph API access token
    WHATSAPP_PHONE_ID       WhatsApp Business phone-number ID
    WHATSAPP_API_VERSION    Graph API version (default: v18.0)
"""
import json
import os
import re

from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from requests import post

ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN", "")
PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
API_VERSION = os.environ.get("WHATSAPP_API_VERSION", "v18.0")
GRAPH_URL = f"https://graph.facebook.com/{API_VERSION}/{PHONE_ID}/messages"
HEADERS = {"Authorization": f"Bearer {ACCESS_TOKEN}"}


@csrf_exempt
def webhook_view(request):
    try:
        if request.method == "POST":
            data = json.loads(request.body.decode("utf-8"))
            if "entry" in data and isinstance(data["entry"], list) and len(data["entry"]) > 0:
                entry = data["entry"][0]
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    if value.get("messaging_product") == "whatsapp" and change.get("field") == "messages":
                        messages = value.get("messages", [])[0]
                        sender = messages.get("from")
                        message_type = messages.get("type")

                        if message_type == "text":
                            message_text = messages.get("text", {}).get("body", "").lower()
                            if message_text:
                                if re.search(r"\bopt[-\s]?out\b", message_text, re.IGNORECASE):
                                    send_confirmation_message(sender, "opt-out")
                                elif re.search(r"\bopt[-\s]?in\b", message_text, re.IGNORECASE):
                                    send_confirmation_message(sender, "opt-in")
                                else:
                                    send_select_options(
                                        sender,
                                        "Sorry, I didn't understand your request. Please choose an option from below:",
                                    )
                        elif message_type == "interactive":
                            interactive = messages.get("interactive", {})
                            interactive_type = interactive.get("type")
                            if interactive_type == "button_reply":
                                button_payload = interactive.get("button_reply", {}).get("id", "").lower()
                                if button_payload.endswith("_yes"):
                                    request_type = button_payload.replace("_yes", "")
                                    if request_type == "opt-out":
                                        send_success_message(sender, "You have successfully opted out.")
                                    elif request_type == "opt-in":
                                        send_success_message(sender, "You have successfully opted in.")
                                elif button_payload.endswith("_no"):
                                    request_type = button_payload.replace("_no", "")
                                    send_error_message(sender, f"You have declined the {request_type} request.")
                            elif interactive_type == "list_reply":
                                selected_option = interactive.get("list_reply", {}).get("id", "").lower()
                                if re.search(r"\bopt[-\s]?out\b", selected_option, re.IGNORECASE):
                                    send_confirmation_message(sender, "opt-out")
                                elif re.search(r"\bopt[-\s]?in\b", selected_option, re.IGNORECASE):
                                    send_confirmation_message(sender, "opt-in")
                        return JsonResponse({"status": "success"})
                return JsonResponse({"status": "no messages found"})
            return JsonResponse({"error": "Invalid account ID"}, status=400)

        if request.method == "GET":
            challenge = request.GET.get("hub.challenge")
            return HttpResponse(challenge or "Missing challenge parameter")

        return HttpResponse("Unsupported method")
    except Exception as e:  # pragma: no cover - reference code
        return HttpResponse(f"Error: {e}", status=500)


def _send(json_data):
    return post(GRAPH_URL, headers=HEADERS, json=json_data)


def send_payslip_template(sender):
    json_data = {
        "messaging_product": "whatsapp",
        "to": sender,
        "type": "template",
        "template": {"name": "payslip_msg", "language": {"code": "en_US"}},
    }
    _send(json_data)


def send_confirmation_message(sender, type_of_request):
    if type_of_request == "opt-out":
        message_text_req = (
            'Are you sure you want to stop receiving payslip messages? '
            'Click "Yes" to stop or "No" to continue.'
        )
    elif type_of_request == "opt-in":
        message_text_req = (
            'Are you sure you want to continue receiving payslip messages? '
            'Click "Yes" to continue or "No" to stop.'
        )
    else:
        return

    json_data = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": sender,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "header": {"type": "text", "text": "Confirmation"},
            "body": {"text": message_text_req},
            "action": {
                "buttons": [
                    {"type": "reply", "reply": {"id": f"{type_of_request}_yes", "title": "Yes"}},
                    {"type": "reply", "reply": {"id": f"{type_of_request}_no", "title": "No"}},
                ]
            },
        },
    }
    _send(json_data)


def send_error_message(sender, error_message):
    _send({
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": sender,
        "type": "text",
        "text": {"body": error_message},
    })


def send_select_options(sender, error_message):
    _send({
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": sender,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": error_message},
            "action": {
                "button": "Choose an option",
                "sections": [{
                    "title": "Options",
                    "rows": [
                        {"id": "opt-out", "title": "Payslip Opt-Out"},
                        {"id": "opt-in", "title": "Payslip Opt-In"},
                    ],
                }],
            },
        },
    })


def send_success_message(sender, message):
    _send({
        "messaging_product": "whatsapp",
        "to": sender,
        "text": {"body": message},
    })
