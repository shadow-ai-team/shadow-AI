"""v2: live cloud scans, tested against FAKE clouds (moto for AWS, canned REST replies
for Azure and GCP). Nothing here touches a real account."""
import json
import zipfile
import io

import pytest

from cloud.analyze import analyze
from cloud.scan import to_record

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")

TRUST = json.dumps({"Version": "2012-10-17", "Statement": [
    {"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]})


def _zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("app.py", "def handler(e, c):\n    return 1\n")
    return buf.getvalue()


@moto.mock_aws
def test_aws_live_finds_ai_lambda_and_flags_it(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")          # moto's fake credentials
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    s = boto3.Session(region_name="us-east-1")
    iam, lam, s3 = s.client("iam"), s.client("lambda"), s.client("s3")
    s3.create_bucket(Bucket="customer-kyc-docs")
    s3.put_bucket_tagging(Bucket="customer-kyc-docs", Tagging={"TagSet": [{"Key": "sensitivity", "Value": "high"}]})
    s3.create_bucket(Bucket="public-docs")
    # an over-permitted AI Lambda with no owner tag
    role = iam.create_role(RoleName="ai-bot-role", AssumeRolePolicyDocument=TRUST)["Role"]
    iam.put_role_policy(RoleName="ai-bot-role", PolicyName="p", PolicyDocument=json.dumps({
        "Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Action": "bedrock:InvokeModel", "Resource": "*"},
            {"Effect": "Allow", "Action": "s3:*", "Resource": "arn:aws:s3:::customer-kyc-docs/*"}]}))
    lam.create_function(FunctionName="ai-support-bot", Runtime="python3.12", Role=role["Arn"],
                        Handler="app.handler", Code={"ZipFile": _zip()})
    # a normal Lambda that does not use AI: must NOT be listed
    role2 = iam.create_role(RoleName="thumb-role", AssumeRolePolicyDocument=TRUST,
                            Tags=[{"Key": "owner", "Value": "web"}])["Role"]
    iam.put_role_policy(RoleName="thumb-role", PolicyName="p", PolicyDocument=json.dumps({
        "Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "s3:GetObject",
                                                "Resource": "arn:aws:s3:::public-docs/*"}]}))
    lam.create_function(FunctionName="thumbnailer", Runtime="python3.12", Role=role2["Arn"],
                        Handler="app.handler", Code={"ZipFile": _zip()})

    from cloud import aws
    notes = []
    raws = aws.live(session=s, notes=notes)
    records = [to_record(r) for r in raws]
    assert [r.name for r in records] == ["ai-support-bot"]
    bot = records[0]
    codes = {f.code for f in bot.findings}
    assert {"WILDCARD_ACTION", "SENSITIVE_DATA_ACCESS", "DATA_WRITE", "NO_OWNER_TAG"} <= codes
    assert bot.risk == 5 and bot.account == "123456789012"
    assert bot.data_access[0].name == "customer-kyc-docs" and bot.data_access[0].sensitive
    assert all(n.startswith("aws: skipped") for n in notes)      # e.g. Bedrock not in moto: noted, not fatal


# ---------- Azure (REST shapes, canned) ----------

SUB = "00000000-1111-2222-3333-444444444444"


def azure_replies():
    rg = f"/subscriptions/{SUB}/resourceGroups/rg-ai/providers"
    return {
        "Microsoft.CognitiveServices/accounts": {"value": [
            {"id": f"{rg}/Microsoft.CognitiveServices/accounts/jas-lang", "name": "jas-lang",
             "kind": "TextAnalytics", "location": "centralindia", "tags": {},
             "identity": {"principalId": "pid-1"}, "properties": {"publicNetworkAccess": "Enabled"}}]},
        "Microsoft.MachineLearningServices/workspaces": {"value": []},
        "Microsoft.Storage/storageAccounts": {"value": [
            {"name": "jascustomerdata", "tags": {"sensitivity": "high"}}]},
        "roleDefinitions": {"value": [
            {"id": f"/subscriptions/{SUB}/providers/Microsoft.Authorization/roleDefinitions/rd-1",
             "name": "rd-1", "properties": {"roleName": "Storage Blob Data Contributor"}}]},
        "roleAssignments": {"value": [
            {"properties": {"principalId": "pid-1",
                            "roleDefinitionId": f"/subscriptions/{SUB}/providers/Microsoft.Authorization/roleDefinitions/rd-1",
                            "scope": f"{rg}/Microsoft.Storage/storageAccounts/jascustomerdata"}}]},
    }


def test_azure_live_with_canned_replies(monkeypatch):
    from cloud import azure
    replies = azure_replies()

    def fake_get(url, token):
        for key, body in replies.items():
            if key in url:
                return body
        raise AssertionError(url)
    monkeypatch.setattr(azure, "_token", lambda: "fake")
    monkeypatch.setattr(azure, "_get", fake_get)
    monkeypatch.setenv("AZURE_SUBSCRIPTION_ID", SUB)
    records = [to_record(r) for r in azure.live(notes=[])]
    assert len(records) == 1
    r = records[0]
    assert r.kind == "azure_ai_services" and r.name == "jas-lang"
    assert {"DATA_WRITE", "SENSITIVE_DATA_ACCESS", "PUBLIC_EXPOSURE", "NO_OWNER_TAG"} <= {f.code for f in r.findings}


def test_azure_live_skips_what_it_cannot_read(monkeypatch):
    from cloud import azure

    def fake_get(url, token):
        if "roleAssignments" in url:
            raise PermissionError("403 AuthorizationFailed")
        return azure_replies()[next(k for k in azure_replies() if k in url)]
    monkeypatch.setattr(azure, "_token", lambda: "fake")
    monkeypatch.setattr(azure, "_get", fake_get)
    monkeypatch.setenv("AZURE_SUBSCRIPTION_ID", SUB)
    notes = []
    records = azure.live(notes=notes)
    assert len(records) == 1 and any("role assignments" in n for n in notes)


# ---------- GCP (REST shapes, canned) ----------

def test_gcp_live_with_canned_replies(monkeypatch):
    from cloud import gcp
    P = "jasmora-demo"
    sa = f"vertex-bot@{P}.iam.gserviceaccount.com"
    replies = {
        "/datasets/customers": {"access": [{"role": "READER", "userByEmail": sa}],
                                "labels": {"sensitivity": "high"}},
        f"{P}:getIamPolicy": {"bindings": [{"role": "roles/editor", "members": [f"serviceAccount:{sa}"]}]},
        "/endpoints": {"endpoints": [{"name": f"projects/1/locations/us-central1/endpoints/9",
                                      "displayName": "jas-endpoint", "labels": {},
                                      "deployedModels": [{"serviceAccount": sa, "model": "projects/1/models/gemma"}]}]},
        "/reasoningEngines": {},
        "bigquery/v2/projects": {"datasets": [{"datasetReference": {"datasetId": "customers"},
                                               "labels": {"sensitivity": "high"}}]},
        "storage/v1/b?project": {"items": []},
    }

    def fake(url, token, method="GET"):
        for key, body in replies.items():
            if key in url:
                return body
        raise AssertionError(url)
    monkeypatch.setattr(gcp, "_auth", lambda: ("fake", P))
    monkeypatch.setattr(gcp, "_call", fake)
    monkeypatch.setenv("GCP_REGIONS", "us-central1")
    records = [to_record(r) for r in gcp.live(notes=[])]
    assert len(records) == 1
    r = records[0]
    assert r.name == "jas-endpoint" and r.model == "gemma"
    codes = {f.code for f in r.findings}
    assert {"ADMIN_ROLE", "SENSITIVE_DATA_ACCESS", "NO_OWNER_TAG"} <= codes and r.risk == 5
