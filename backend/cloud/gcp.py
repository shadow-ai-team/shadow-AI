"""GCP: Vertex AI endpoints and agents and their service accounts.

from_fixture(data): endpoints + IAM bindings, in the shapes `gcloud ai endpoints list`
and `gcloud projects get-iam-policy` return. live() is future work (fixtures for the demo).
"""
from cloud.model import Grant, RawAgent

ADMIN = {"roles/owner", "roles/editor", "roles/resourcemanager.projectIamAdmin"}
WRITE = {"roles/bigquery.dataEditor", "roles/bigquery.dataOwner", "roles/storage.objectAdmin",
         "roles/storage.objectCreator", "roles/storage.admin"}
READ = {"roles/bigquery.dataViewer", "roles/storage.objectViewer"}
SECRETS = {"roles/secretmanager.secretAccessor"}
PASS = {"roles/iam.serviceAccountUser", "roles/iam.serviceAccountTokenCreator"}


def _store(resource: str) -> tuple[str, str]:
    name = resource.rstrip("/").split("/")[-1]
    if "/datasets/" in resource:
        return "bigquery_dataset", name
    if resource.startswith("buckets/") or "/buckets/" in resource:
        return "gcs_bucket", name
    if "/secrets/" in resource:
        return "secret", name
    return "resource", name


def grants_for(sa: str, bindings: list[dict]) -> list[Grant]:
    member = f"serviceAccount:{sa}"
    out = []
    for b in bindings:
        if member not in b["members"]:
            continue
        role, res = b["role"], b.get("resource", "project")
        rtype, name = _store(res)
        if role in ADMIN:
            out.append(Grant(permission=role, resource=res, effect="admin"))
        elif role in WRITE:
            out.append(Grant(permission=role, resource=name, effect="write", resource_type=rtype))
        elif role in READ:
            out.append(Grant(permission=role, resource=name, effect="read", resource_type=rtype))
        elif role in SECRETS:
            out.append(Grant(permission=role, resource=name, effect="secrets", resource_type=rtype))
        elif role in PASS:
            out.append(Grant(permission=role, resource=name, effect="passrole"))
        else:
            out.append(Grant(permission=role, resource=name, effect="other", resource_type=rtype))
    return out


def from_fixture(data: dict) -> list[RawAgent]:
    project = data["project"]
    sensitive = [d["name"] for d in data.get("data_stores", [])
                 if d.get("labels", {}).get("sensitivity") == "high"]
    out = []
    for e in data["endpoints"]:
        labels = e.get("labels") or {}
        out.append(RawAgent(
            id=f"gcp:{project}:{e['kind'].replace('_', '-')}:{e['displayName']}", cloud="gcp",
            account=project, region=e.get("region", "asia-south1"), name=e["displayName"],
            kind=e["kind"], identity=e["serviceAccount"], model=e.get("model"),
            owner=labels.get("owner"), last_seen=data.get("scanned_at", ""),
            grants=grants_for(e["serviceAccount"], data.get("iamBindings", [])),
            public="allUsers" in e.get("invokers", []) or "allAuthenticatedUsers" in e.get("invokers", []),
            sensitive_stores=sensitive))
    return out


def live(*_args, **_kw):
    raise NotImplementedError("GCP live mode is future work; the demo uses fixtures.")
