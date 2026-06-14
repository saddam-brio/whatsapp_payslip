# WhatsApp Payslip Notifier (Azure Functions, Python)

An Azure Functions (Python v2 programming model) app that delivers payslip
PDFs to employees over **WhatsApp** using the Meta / Facebook Graph API,
and exposes a webhook for handling **opt-in / opt-out** replies.

## Features

- **Service Bus topic trigger** (`sendPayslip`) — consumes payslip
  notification messages from `whatsapppayslipnotification` and sends the
  configured WhatsApp template message to the employee.
- **HTTP webhook** (`whatsappfunctions`) — receives inbound WhatsApp
  messages and replies, handles opt-in / opt-out flows with interactive
  buttons and list replies.
- Publishes success / failure status back to a `whatsapppaysliplogs`
  Service Bus topic for downstream audit / logging.

## Tech stack

- Python 3.9+ / Azure Functions Runtime v4
- `azure-functions`, `azure-servicebus`, `requests`

## Project structure

```
function_app.py              # All Azure Functions (Service Bus + HTTP)
demo.py                      # Django-style reference of the same webhook flow (not deployed)
host.json                    # Azure Functions host config
requirements.txt             # Python dependencies
local.settings.sample.json   # Template — copy to local.settings.json and fill in
```

## Prerequisites

- [Python 3.9+](https://www.python.org/)
- [Azure Functions Core Tools v4](https://learn.microsoft.com/azure/azure-functions/functions-run-local)
- An Azure subscription with:
  - An Azure Service Bus namespace + the two topics referenced in settings
  - A Meta / Facebook Developer App configured for the WhatsApp Business
    Cloud API (phone-number ID, system-user access token, message templates)

## Setup

```bash
# 1. Clone
git clone https://github.com/<your-username>/WhatsappPayslip.git
cd WhatsappPayslip

# 2. Create a virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure local secrets (NEVER commit local.settings.json)
cp local.settings.sample.json local.settings.json
# then edit local.settings.json and fill in real values

# 5. Run the function host
func start
```

## Configuration

All credentials are read from environment variables / `local.settings.json`.
See [local.settings.sample.json](local.settings.sample.json) for the full
list. Key entries:

| Setting | Purpose |
| --- | --- |
| `SERVICE_BUS_CONNECTION_STRING` | Azure Service Bus namespace connection string |
| `SERVICE_BUS_PAYSLIP_NOTIFICATION_TOPIC` | Topic the function subscribes to |
| `SERVICE_BUS_LOGS_TOPIC` | Topic the function publishes status logs to |
| `WhatsappId` | WhatsApp Business phone-number ID |
| `AccessToken` | Meta Graph API access token |
| `payslip_template_name` / `payslip_template_id` | Approved WhatsApp template |
| `TokenGenerateURL` | Internal auth service endpoint used by the webhook |
| `ActionsSubmitURL` | Internal payroll service endpoint for opt-out actions |
| `APIKEY` | Internal API key for the auth service |

## Deployment

Use the [Azure Functions extension for VS Code](https://marketplace.visualstudio.com/items?itemName=ms-azuretools.vscode-azurefunctions)
or the Core Tools CLI:

```bash
func azure functionapp publish <your-function-app-name>
```

After deploying, configure the same settings as **Application settings**
on the Function App in the Azure portal.

## Security notes

- `local.settings.json` is git-ignored — do not commit it.
- Never paste live tokens into source code; always read them from
  environment variables.
- Rotate any token that has been committed or shared.

## License

This project is provided as-is for educational and reference purposes.
