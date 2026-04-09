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

- [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) (`az`) installed
- [Azure Functions Core Tools v4](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local#install-the-azure-functions-core-tools) (`func`) installed
- Python 3.11+
- An Azure subscription where you have **Owner** role (or **Contributor** + **User Access Administrator**, since the deployment creates a role assignment)

## Deploying to an Existing Subscription

### Step 1 — Log in and select your subscription

```bash
az login
```

If you have multiple subscriptions, set the one you want to target:

```bash
# List available subscriptions
az account list --output table

# Set the active subscription
az account set --subscription "<subscription-name-or-id>"
```

Verify you're on the right subscription:

```bash
az account show --output table
```

### Step 2 — Deploy the infrastructure

This creates a resource group (`rg-createdby-tagger`) containing the Function App, Storage Account, Application Insights, and App Service Plan. It also creates a subscription-level Event Grid subscription and a Tag Contributor role assignment for the Function App's managed identity.

```bash
az deployment sub create \
  --location eastus \
  --template-file infra/main.bicep \
  --parameters baseName=createdby-tagger
```

You can customize the deployment with parameters:

| Parameter | Description | Default |
|---|---|---|
| `location` | Azure region for all resources | `eastus` |
| `baseName` | Prefix used for naming all resources | `createdby-tagger` |
| `resourceGroupName` | Resource group name | `rg-<baseName>` |

Example with custom values:

```bash
az deployment sub create \
  --location westus2 \
  --template-file infra/main.bicep \
  --parameters baseName=my-tagger location=westus2 resourceGroupName=rg-my-tagging
```

### Step 3 — Deploy the Function App code

```bash
cd function_app
func azure functionapp publish func-createdby-tagger
```

If you used a custom `baseName`, replace `func-createdby-tagger` with `func-<your-baseName>`.

### Step 4 — Verify the deployment

Check that the Event Grid subscription was created:

```bash
az eventgrid event-subscription list \
  --source-resource-id /subscriptions/$(az account show --query id -o tsv) \
  --output table
```

Check the Function App is running:

```bash
az functionapp show \
  --name func-createdby-tagger \
  --resource-group rg-createdby-tagger \
  --query "state" -o tsv
```

### Step 5 — Test it

Create any resource (e.g. a resource group) and confirm the tag appears:

```bash
az group create --name rg-tag-test --location eastus
# Wait ~30 seconds for the event to process, then check
az group show --name rg-tag-test --query "tags"
```

You should see:

```json
{
  "CreatedBy": "your.email@example.com"
}
```

Clean up the test resource:

```bash
az group delete --name rg-tag-test --yes --no-wait
```

## Uninstalling

Remove everything created by this deployment:

```bash
# Delete the Event Grid subscription
az eventgrid event-subscription delete \
  --name sub-resource-tagging \
  --source-resource-id /subscriptions/$(az account show --query id -o tsv)

# Delete the resource group (Function App, Storage, App Insights, etc.)
az group delete --name rg-createdby-tagger --yes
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

- The function's managed identity is assigned **Tag Contributor** and **Reader** at the subscription scope. Reader is required so Azure Policy can evaluate resources during tag writes.
- If the `CreatedBy` tag already exists on a resource, it will **not** be overwritten.
- For service principals, the `appid` claim is used as a fallback when UPN is unavailable.
