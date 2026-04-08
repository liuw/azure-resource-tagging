# Azure Resource Tagging — CreatedBy

Automatically tags Azure resources with a `CreatedBy` tag containing the email/UPN of the account that created them.

## How It Works

1. An **Azure Event Grid subscription** at the subscription level listens for `Microsoft.Resources.ResourceWriteSuccess` events.
2. Events trigger a **Python Azure Function** that extracts the caller's UPN/email from the event claims.
3. The function applies a `CreatedBy` tag to the resource using the Azure Tags API (merge operation), preserving any existing tags.

## Architecture

```
Resource Created
       │
       ▼
 Event Grid (subscription-level)
       │
       ▼
 Azure Function (TagCreatedBy)
       │
       ├─ Extract caller UPN/email from event claims
       ├─ Skip if tag already exists
       └─ Apply "CreatedBy" tag via Tags API
```

## Prerequisites

- Azure CLI (`az`) installed and authenticated
- An Azure subscription with Owner or Contributor + User Access Administrator permissions
- Python 3.11+ (for local development)

## Deployment

### 1. Deploy infrastructure

```bash
az deployment sub create \
  --location eastus \
  --template-file infra/main.bicep \
  --parameters baseName=createdby-tagger
```

### 2. Deploy the Function App code

```bash
cd function_app
func azure functionapp publish func-createdby-tagger
```

## Local Development

```bash
cd function_app
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
func start
```

## Configuration

| Setting | Description | Default |
|---------|-------------|---------|
| `TAG_NAME` | The tag key to apply | `CreatedBy` |
| `UNTAGGABLE_TYPES` | Resource types to skip | Deployments, template specs |

## Notes

- The function's managed identity is assigned **Tag Contributor** at the subscription scope, which is the minimum role needed to manage tags.
- If the `CreatedBy` tag already exists on a resource, it will **not** be overwritten.
- For service principals, the `appid` claim is used as a fallback when UPN is unavailable.
