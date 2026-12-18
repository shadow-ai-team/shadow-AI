"""Azure: Azure OpenAI and Azure ML resources with a managed identity.

from_fixture(data): resources + role assignments, in the shapes `az resource list`
and `az role assignment list` return. live() is not built yet (fixtures only for the
demo): it would use azure-identity + azure-mgmt-authorization with Reader rights.
"""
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


def live(*_args, **_kw):
    raise NotImplementedError("Azure live mode is future work; the demo uses fixtures.")
