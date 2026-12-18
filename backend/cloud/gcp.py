"""GCP: Vertex AI endpoints and agents (reasoning engines) and their service accounts.

from_fixture(data): endpoints + IAM bindings, in the shapes the Google REST APIs return.
live(): the same data read LIVE, read-only, with `gcloud auth application-default login`
credentials (Viewer role is enough). Project from GCP_PROJECT or the gcloud default.
"""
import os
from datetime import datetime, timezone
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


def _auth():                                         # pragma: no cover - needs gcloud login
    import google.auth
    from google.auth.transport.requests import Request
    creds, project = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds.refresh(Request())
    return creds.token, os.getenv("GCP_PROJECT") or project


def _call(url: str, token: str, method: str = "GET") -> dict:   # pragma: no cover - real network
    import httpx
    r = httpx.request(method, url, headers={"Authorization": f"Bearer {token}"}, json={} if method == "POST" else None,
                      timeout=30)
    if r.status_code in (401, 403):
        raise PermissionError(f"{r.status_code} {r.json().get('error', {}).get('status', '')}")
    r.raise_for_status()
    return r.json()


BQ_ROLE = {"READER": "roles/bigquery.dataViewer", "WRITER": "roles/bigquery.dataEditor",
           "OWNER": "roles/bigquery.dataOwner"}


def live(notes=None) -> list[RawAgent]:
    """Read-only GCP discovery: Vertex AI endpoints + reasoning engines, project IAM,
    BigQuery dataset access and Cloud Storage bucket IAM."""
    token, project = _auth()
    if not project:
        raise ValueError("No GCP project: set GCP_PROJECT or run `gcloud config set project <id>`")

    def call(what, url, method="GET", default=None):
        try:
            return _call(url, token, method)
        except Exception as e:
            if notes is not None:
                notes.append(f"gcp: skipped {what} ({e})")
            return default if default is not None else {}

    bindings = [{"role": b["role"], "members": b.get("members", []), "resource": f"projects/{project}"}
                for b in call("project IAM", f"https://cloudresourcemanager.googleapis.com/v1/projects/{project}:getIamPolicy",
                              "POST").get("bindings", [])]
    stores = []
    for d in call("BigQuery datasets", f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}/datasets").get("datasets", []):
        ds = d["datasetReference"]["datasetId"]
        full = call(f"BigQuery dataset {ds}", f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}/datasets/{ds}")
        stores.append({"type": "bigquery_dataset", "name": ds, "labels": full.get("labels") or d.get("labels") or {}})
        for a in full.get("access", []):
            who = a.get("userByEmail")
            if who and a.get("role") in BQ_ROLE:
                bindings.append({"role": BQ_ROLE[a["role"]], "members": [f"serviceAccount:{who}"],
                                 "resource": f"projects/{project}/datasets/{ds}"})
    for b in call("Cloud Storage buckets", f"https://storage.googleapis.com/storage/v1/b?project={project}").get("items", []):
        stores.append({"type": "gcs_bucket", "name": b["name"], "labels": b.get("labels") or {}})
        pol = call(f"bucket IAM {b['name']}", f"https://storage.googleapis.com/storage/v1/b/{b['name']}/iam")
        for bd in pol.get("bindings", []):
            bindings.append({"role": bd["role"], "members": bd.get("members", []), "resource": f"buckets/{b['name']}"})

    endpoints = []
    for region in os.getenv("GCP_REGIONS", "us-central1,asia-south1").split(","):
        region = region.strip()
        host = f"https://{region}-aiplatform.googleapis.com/v1/projects/{project}/locations/{region}"
        for e in call(f"Vertex endpoints in {region}", f"{host}/endpoints").get("endpoints", []):
            dm = (e.get("deployedModels") or [{}])[0]
            endpoints.append({"displayName": e.get("displayName", e["name"].split("/")[-1]), "kind": "vertex_endpoint",
                              "region": region, "labels": e.get("labels") or {},
                              "model": (dm.get("model") or "").split("/")[-1] or None,
                              "serviceAccount": dm.get("serviceAccount") or "(default compute service account)",
                              "invokers": []})
        for g in call(f"Vertex agents in {region}", f"{host}/reasoningEngines").get("reasoningEngines", []):
            endpoints.append({"displayName": g.get("displayName", g["name"].split("/")[-1]), "kind": "vertex_agent",
                              "region": region, "labels": g.get("labels") or {}, "model": None,
                              "serviceAccount": (g.get("spec") or {}).get("serviceAccount") or "(default service agent)",
                              "invokers": []})
    data = {"project": project, "scanned_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "data_stores": stores, "endpoints": endpoints, "iamBindings": bindings}
    return from_fixture(data)
