import logging

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.mgmt.resource import ResourceManagementClient

app = func.FunctionApp()

# Resource types that don't support tagging
UNTAGGABLE_TYPES = {
    "microsoft.resources/deployments",
    "microsoft.resources/templatespecs",
}

TAG_NAME = "CreatedBy"


@app.function_name(name="TagCreatedBy")
@app.event_grid_trigger(arg_name="event")
def tag_created_by(event: func.EventGridEvent):
    """
    Triggered by Azure Event Grid when a resource is written.
    Adds a 'CreatedBy' tag with the caller's email/UPN.
    """
    subject = event.subject
    event_type = event.event_type
    data = event.get_json()

    logging.info("Event received: type=%s subject=%s", event_type, subject)

    if event_type != "Microsoft.Resources.ResourceWriteSuccess":
        logging.info("Ignoring event type: %s", event_type)
        return

    operation = data.get("operationName", "")
    if operation.lower() == "microsoft.resources/tags/write":
        logging.info("Ignoring tag-write event to prevent loop")
        return

    resource_id = subject
    caller = data.get("claims", {}).get(
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/upn"
    ) or data.get("claims", {}).get(
        "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name"
    ) or data.get("claims", {}).get("appid", "unknown")

    if not resource_id:
        logging.warning("No resource ID found in event subject")
        return

    resource_type = _extract_resource_type(resource_id)
    if resource_type and resource_type.lower() in UNTAGGABLE_TYPES:
        logging.info("Skipping untaggable resource type: %s", resource_type)
        return

    logging.info(
        "Tagging resource %s with %s=%s", resource_id, TAG_NAME, caller
    )

    try:
        _apply_tag(resource_id, caller)
        logging.info("Successfully tagged resource %s", resource_id)
    except Exception as e:
        logging.error("Failed to tag resource %s: %s", resource_id, e)
        raise


def _extract_resource_type(resource_id: str) -> str | None:
    """Extract the resource type (provider/type) from a resource ID."""
    parts = resource_id.split("/")
    # Format: /subscriptions/.../providers/Microsoft.Foo/barType/name
    try:
        providers_idx = [i for i, p in enumerate(parts) if p.lower() == "providers"]
        if providers_idx:
            idx = providers_idx[-1]
            if idx + 2 < len(parts):
                return f"{parts[idx + 1]}/{parts[idx + 2]}"
    except (IndexError, ValueError):
        pass
    return None


def _apply_tag(resource_id: str, caller: str):
    """Apply the CreatedBy tag to the resource, preserving existing tags."""
    credential = DefaultAzureCredential()
    subscription_id = _extract_subscription_id(resource_id)

    client = ResourceManagementClient(credential, subscription_id)

    # Read existing tags via the Tags API (works with Tag Contributor role)
    try:
        tag_resource = client.tags.get_at_scope(scope=resource_id)
        existing_tags = (tag_resource.properties.tags or {}) if tag_resource.properties else {}
    except Exception:
        existing_tags = {}

    # Don't overwrite if tag already exists
    if TAG_NAME in existing_tags:
        logging.info("Tag '%s' already exists on %s, skipping", TAG_NAME, resource_id)
        return

    # Use the Tags API for a non-destructive merge
    from azure.mgmt.resource.resources.models import TagsPatchResource, Tags

    tags_patch = TagsPatchResource(
        operation="Merge",
        properties=Tags(tags={TAG_NAME: caller}),
    )
    client.tags.begin_update_at_scope(scope=resource_id, parameters=tags_patch).result()


def _extract_subscription_id(resource_id: str) -> str:
    """Extract the subscription ID from a resource ID."""
    parts = resource_id.split("/")
    for i, part in enumerate(parts):
        if part.lower() == "subscriptions" and i + 1 < len(parts):
            return parts[i + 1]
    raise ValueError(f"Could not extract subscription ID from: {resource_id}")
