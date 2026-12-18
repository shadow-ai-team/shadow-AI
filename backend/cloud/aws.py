"""AWS: Bedrock agents, Lambda functions that call Bedrock, SageMaker endpoints.

from_fixture(data) reads a saved inventory (same shapes the AWS APIs return).
live(session) calls the real APIs, READ-ONLY (List*/Get* only; see
docs/cloud_readonly_policy.json). Credentials come from the user's own AWS
profile via boto3; Jasmora never stores them.
"""
import fnmatch
import json
from datetime import datetime, timezone

from cloud.model import Grant, RawAgent

READ_PREFIXES = ("Get", "List", "Describe", "Query", "Scan", "Select", "BatchGet")
WRITE_PREFIXES = ("Put", "Delete", "Update", "Create", "BatchWrite", "Write", "Restore", "Copy")
SECRET_ACTIONS = {"secretsmanager:getsecretvalue", "ssm:getparameter", "ssm:getparameters",
                  "kms:decrypt"}
ADMIN_POLICIES = {"AdministratorAccess", "PowerUserAccess", "IAMFullAccess"}


def _list(x):
    return x if isinstance(x, list) else [x]


def resource_of(arn: str) -> tuple[str, str]:
    """ARN -> (resource type, short name). '*' stays '*'."""
    if arn == "*":
        return "resource", "*"
    parts = arn.split(":", 5)
    service = parts[2] if len(parts) > 2 else ""
    rest = parts[5] if len(parts) > 5 else ""
    if service == "s3":
        return "s3_bucket", rest.split("/")[0]
    if service == "dynamodb":
        return "dynamodb_table", rest.split("/")[1] if "/" in rest else rest
    if service == "secretsmanager":
        return "secret", rest.split(":")[-1]
    if service == "rds":
        return "rds_database", rest.split(":")[-1]
    return "resource", rest or arn


def classify(action: str) -> str:
    a = action.lower()
    if a == "*" or a.endswith(":*"):
        return "wildcard"
    if a == "iam:passrole":
        return "passrole"
    if a in SECRET_ACTIONS:
        return "secrets"
    if a.startswith("bedrock:invoke") or a.startswith("sagemaker:invokeendpoint"):
        return "invoke"
    verb = action.split(":", 1)[-1]
    if verb.startswith(WRITE_PREFIXES):
        return "write"
    if verb.startswith(READ_PREFIXES):
        return "read"
    return "other"


def grants_of(role: dict) -> list[Grant]:
    grants = []
    for p in role.get("AttachedPolicies", []):
        if p["PolicyName"] in ADMIN_POLICIES:
            grants.append(Grant(permission=p["PolicyName"], resource="*", effect="admin"))
    for doc in role.get("PolicyDocuments", []):
        for st in _list(doc.get("Statement", [])):
            if st.get("Effect") != "Allow":
                continue
            for action in _list(st.get("Action", [])):
                for arn in _list(st.get("Resource", "*")):
                    rtype, name = resource_of(arn)
                    grants.append(Grant(permission=action, resource=name,
                                        effect=classify(action), resource_type=rtype))
    return grants


def trust_of(role: dict) -> list[str]:
    out = []
    for st in _list(role.get("AssumeRolePolicyDocument", {}).get("Statement", [])):
        principal = st.get("Principal", {})
        if principal == "*":
            out.append("*")
            continue
        for v in _list(principal.get("AWS", [])):
            out.append(v)
    return out


def owner_of(role: dict):
    for t in role.get("Tags", []):
        if t.get("Key", "").lower() == "owner" and t.get("Value"):
            return t["Value"]
    return None


def allows_bedrock(grants) -> bool:
    return any(fnmatch.fnmatch("bedrock:invokemodel", g.permission.lower()) or g.effect == "admin"
               for g in grants)


def from_fixture(data: dict) -> list[RawAgent]:
    account, region = data["account"], data["region"]
    seen = data.get("scanned_at") or datetime.now(timezone.utc).isoformat()
    roles = data["roles"]
    sensitive = [d["name"] for d in data.get("data_stores", [])
                 if d.get("tags", {}).get("sensitivity") == "high"]

    def build(kind, rid, name, role_arn, model=None, public=False):
        role = roles[role_arn.split("/")[-1]]
        return RawAgent(id=f"aws:{account}:{kind.replace('_', '-')}:{rid}", cloud="aws",
                        account=account, region=region, name=name, kind=kind, identity=role_arn,
                        model=model, owner=owner_of(role), last_seen=seen, grants=grants_of(role),
                        trust_principals=trust_of(role), public=public, sensitive_stores=sensitive)

    out = [build("bedrock_agent", a["agentId"], a["agentName"], a["agentResourceRoleArn"],
                 a.get("foundationModel")) for a in data.get("bedrock_agents", [])]
    for f in data.get("lambda_functions", []):
        role = roles[f["Role"].split("/")[-1]]
        if allows_bedrock(grants_of(role)):           # only Lambdas that call AI
            out.append(build("lambda_ai", f["FunctionName"], f["FunctionName"], f["Role"],
                             f.get("model")))
    for e in data.get("sagemaker_endpoints", []):
        out.append(build("sagemaker_endpoint", e["EndpointName"], e["EndpointName"],
                         e["ExecutionRoleArn"], e.get("model"), e.get("public", False)))
    return out


def _try(notes, what, fn, default=None):
    """Run one read-only call; if we are not allowed (or the service is missing in this
    region), note it and carry on instead of failing the whole scan."""
    try:
        return fn()
    except Exception as e:                      # botocore ClientError, EndpointConnectionError ...
        code = getattr(e, "response", {}).get("Error", {}).get("Code", type(e).__name__)
        if notes is not None:
            notes.append(f"aws: skipped {what} ({code})")
        return default


def _pages(client, op, key, **kw):
    """All pages of a List* call."""
    if client.can_paginate(op):
        for page in client.get_paginator(op).paginate(**kw):
            yield from page.get(key, [])
    else:
        yield from getattr(client, op)(**kw).get(key, [])


def live(session=None, notes=None) -> list[RawAgent]:     # pragma: no cover - needs a real AWS account
    """Read-only discovery with boto3. Uses the profile in AWS_PROFILE (e.g. "jasmora") and
    the region in AWS_REGION / AWS_DEFAULT_REGION. Only List/Get/Describe calls
    (see docs/cloud_readonly_policy.json). Credentials stay in your AWS profile, never here."""
    import boto3
    session = session or boto3.Session()
    region = session.region_name or "us-east-1"
    account = session.client("sts").get_caller_identity()["Account"]
    iam = session.client("iam")
    roles: dict = {}

    def role_doc(arn):
        name = arn.split("/")[-1]
        if name in roles:
            return name
        r = _try(notes, f"IAM role {name}", lambda: iam.get_role(RoleName=name)["Role"])
        if r is None:
            roles[name] = {"Arn": arn, "AssumeRolePolicyDocument": {}, "Tags": [],
                           "AttachedPolicies": [], "PolicyDocuments": []}
            return name
        role = {"Arn": arn, "AssumeRolePolicyDocument": r.get("AssumeRolePolicyDocument", {}),
                "Tags": r.get("Tags", []), "AttachedPolicies": [], "PolicyDocuments": []}
        for p in _try(notes, f"policies of {name}",
                      lambda: list(_pages(iam, "list_attached_role_policies", "AttachedPolicies",
                                          RoleName=name)), []):
            role["AttachedPolicies"].append({"PolicyName": p["PolicyName"]})
            doc = _try(notes, f"policy {p['PolicyName']}", lambda: iam.get_policy_version(
                PolicyArn=p["PolicyArn"],
                VersionId=iam.get_policy(PolicyArn=p["PolicyArn"])["Policy"]["DefaultVersionId"]
            )["PolicyVersion"]["Document"])
            if doc:
                role["PolicyDocuments"].append(doc)
        for pname in _try(notes, f"inline policies of {name}",
                          lambda: list(_pages(iam, "list_role_policies", "PolicyNames", RoleName=name)), []):
            doc = _try(notes, f"inline policy {pname}",
                       lambda: iam.get_role_policy(RoleName=name, PolicyName=pname)["PolicyDocument"])
            if doc:
                role["PolicyDocuments"].append(doc)
        roles[name] = role
        return name

    data = {"account": account, "region": region, "roles": roles, "bedrock_agents": [],
            "lambda_functions": [], "sagemaker_endpoints": [], "data_stores": [],
            "scanned_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat()}

    ba = session.client("bedrock-agent")
    for s in _try(notes, "Bedrock agents", lambda: list(_pages(ba, "list_agents", "agentSummaries")), []):
        a = _try(notes, f"Bedrock agent {s.get('agentName')}", lambda: ba.get_agent(agentId=s["agentId"])["agent"])
        if a and a.get("agentResourceRoleArn"):
            role_doc(a["agentResourceRoleArn"])
            data["bedrock_agents"].append({"agentId": a["agentId"], "agentName": a["agentName"],
                                           "foundationModel": a.get("foundationModel"),
                                           "agentResourceRoleArn": a["agentResourceRoleArn"]})

    lam = session.client("lambda")
    for f in _try(notes, "Lambda functions", lambda: list(_pages(lam, "list_functions", "Functions")), []):
        role_doc(f["Role"])
        data["lambda_functions"].append({"FunctionName": f["FunctionName"], "Role": f["Role"]})

    sm = session.client("sagemaker")
    for e in _try(notes, "SageMaker endpoints", lambda: list(_pages(sm, "list_endpoints", "Endpoints")), []):
        def details(e=e):
            cfg = sm.describe_endpoint(EndpointName=e["EndpointName"])
            conf = sm.describe_endpoint_config(EndpointConfigName=cfg["EndpointConfigName"])
            model = conf["ProductionVariants"][0]["ModelName"]
            return model, sm.describe_model(ModelName=model)["ExecutionRoleArn"]
        got = _try(notes, f"SageMaker endpoint {e['EndpointName']}", details)
        if got:
            role_doc(got[1])
            data["sagemaker_endpoints"].append({"EndpointName": e["EndpointName"],
                                                "ExecutionRoleArn": got[1], "model": got[0]})

    s3 = session.client("s3")
    for b in _try(notes, "S3 buckets", lambda: s3.list_buckets().get("Buckets", []), []):
        try:
            tags = {t["Key"]: t["Value"] for t in s3.get_bucket_tagging(Bucket=b["Name"])["TagSet"]}
        except Exception:
            tags = {}                     # no tags is normal
        data["data_stores"].append({"type": "s3_bucket", "name": b["Name"], "tags": tags})
    return from_fixture(json.loads(json.dumps(data, default=str)))
