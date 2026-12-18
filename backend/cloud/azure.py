"""Azure: Azure OpenAI / Azure AI services and Azure ML workspaces, with their managed identity.

from_fixture(data): resources + role assignments, in the shapes the Azure REST API returns.
live(): the same data read LIVE, read-only (GET only), with the identity from `az login`
(azure-identity's DefaultAzureCredential). Reader role is enough. Nothing is stored except
the scan result; the token stays in memory.
"""
import os
from cloud.model import Grant, RawAgent

ADMIN_ROLES = {"Owner", "Contributor", "User Access Administrator"}
WRITE_ROLES = {"Storage Blob Data Contributor", "Storage Blob Data Owner", "Cosmos DB Built-in Data Contributor"}
READ_ROLES = {"Storage Blob Data Reader", "Cosmos DB Built-in Data Reader", "Reader"}
SECRET_ROLES = {"Key Vault Secrets User", "Key Vault Secrets Officer", "Key Vault Administrator"}


def _store(scope: str) -> tuple[str, str]:
    name = scope.rstrip("/").split("/")[-1]
    if "/storageAccounts/" in scope:
        return "storage_account", name
    if "/vaults/" in scope:
        return "key_vault", name
    if "/databaseAccounts/" in scope:
        return "cosmos_db", name
    return "resource", name


def grants_for(principal: str, assignments: list[dict]) -> list[Grant]:
    out = []
    for a in assignments:
        if a["principalId"] != principal:
            continue
        role, scope = a["roleDefinitionName"], a["scope"]
        at_top = scope.count("/") <= 4          # /subscriptions/<id> or .../resourceGroups/<rg>
        rtype, name = _store(scope)
        if role in ADMIN_ROLES and at_top:
            out.append(Grant(permission=role, resource=scope, effect="admin"))
        elif role in ADMIN_ROLES or role in WRITE_ROLES:
            out.append(Grant(permission=role, resource=name, effect="write", resource_type=rtype))
        elif role in SECRET_ROLES:
            out.append(Grant(permission=role, resource=name, effect="secrets", resource_type=rtype))
        elif role in READ_ROLES:
            out.append(Grant(permission=role, resource=name, effect="read", resource_type=rtype))
        else:
            out.append(Grant(permission=role, resource=name, effect="other", resource_type=rtype))
    return out


def _kind(resource_kind: str, rtype: str) -> str:
    if rtype == "ml":
        return "azure_ml"
    return "azure_openai" if (resource_kind or "").lower() == "openai" else "azure_ai_services"


def from_fixture(data: dict) -> list[RawAgent]:
    sub = data["subscription"]
    sensitive = [d["name"] for d in data.get("data_stores", [])
                 if d.get("tags", {}).get("sensitivity") == "high"]
    out = []
    for r in data["resources"]:
        principal = r.get("identity", {}).get("principalId")
        tags = {k.lower(): v for k, v in (r.get("tags") or {}).items()}
        out.append(RawAgent(
            id=f"azure:{sub}:{r['kind'].replace('_', '-')}:{r['name']}", cloud="azure",
            account=sub, region=r.get("location", "centralindia"), name=r["name"], kind=r["kind"],
            identity=f"managed-identity:{principal}", model=r.get("model"), owner=tags.get("owner"),
            last_seen=data.get("scanned_at", ""),
            grants=grants_for(principal, data.get("roleAssignments", [])) if principal else [],
            public=r.get("properties", {}).get("publicNetworkAccess") == "Enabled",
            sensitive_stores=sensitive))
    return out


ARM = "https://management.azure.com"


def _token() -> str:                                 # pragma: no cover - needs az login
    from azure.identity import DefaultAzureCredential
    return DefaultAzureCredential(exclude_interactive_browser_credential=True).get_token(
        "https://management.azure.com/.default").token


def _get(url: str, token: str) -> dict:              # pragma: no cover - real network
    import httpx
    out, items = None, []
    while url:
        r = httpx.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=30)
        if r.status_code in (401, 403):
            raise PermissionError(f"{r.status_code} {r.json().get('error', {}).get('code', '')}")
        r.raise_for_status()
        out = r.json()
        items += out.get("value", [])
        url = out.get("nextLink")
    return {"value": items} if "value" in (out or {}) else (out or {})


def live(notes=None) -> list[RawAgent]:
    """Read-only Azure discovery (GET only)."""
    token = _token()

    def get(what, path, version):
        try:
            sep = "&" if "?" in path else "?"
            return _get(f"{ARM}{path}{sep}api-version={version}", token).get("value", [])
        except Exception as e:
            if notes is not None:
                notes.append(f"azure: skipped {what} ({e})")
            return []

    sub = os.getenv("AZURE_SUBSCRIPTION_ID")
    if not sub:
        subs = get("subscriptions", "/subscriptions", "2022-12-01")
        if not subs:
            return []
        sub = subs[0]["subscriptionId"]
    base = f"/subscriptions/{sub}"
    resources = []
    for r in get("Azure AI services", f"{base}/providers/Microsoft.CognitiveServices/accounts", "2023-05-01"):
        resources.append((r, "cognitive"))
    for r in get("Azure ML workspaces", f"{base}/providers/Microsoft.MachineLearningServices/workspaces", "2024-04-01"):
        resources.append((r, "ml"))
    roles = {d["id"].lower(): d["properties"]["roleName"]
             for d in get("role definitions", f"{base}/providers/Microsoft.Authorization/roleDefinitions", "2022-04-01")}
    assignments = [{"principalId": a["properties"]["principalId"],
                    "roleDefinitionName": roles.get(a["properties"]["roleDefinitionId"].lower(), "unknown role"),
                    "scope": a["properties"]["scope"]}
                   for a in get("role assignments", f"{base}/providers/Microsoft.Authorization/roleAssignments", "2022-04-01")]
    stores = [{"type": "storage_account", "name": s["name"], "tags": s.get("tags") or {}}
              for s in get("storage accounts", f"{base}/providers/Microsoft.Storage/storageAccounts", "2023-01-01")]
    from datetime import datetime, timezone
    data = {"subscription": sub, "scanned_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "data_stores": stores, "roleAssignments": assignments, "resources": [
                {"name": r["name"], "kind": _kind(r.get("kind"), t), "location": r.get("location", ""),
                 "tags": r.get("tags") or {}, "identity": {"principalId": (r.get("identity") or {}).get("principalId")},
                 "properties": {"publicNetworkAccess": (r.get("properties") or {}).get("publicNetworkAccess", "Enabled")},
                 "model": None}
                for r, t in resources]}
    return from_fixture(data)
