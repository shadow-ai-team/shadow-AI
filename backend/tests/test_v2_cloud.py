"""v2 (C12/C13): cloud AI-agent discovery, overview and graph."""
import json
from pathlib import Path

from cloud.analyze import analyze
from cloud.model import Grant, RawAgent
from cloud.risk import score
from cloud.scan import run
from tests.conftest import ADMIN
from tests.helpers import incident, signed_post

ADMIN_H = {"Authorization": f"Bearer {ADMIN}"}
KEY = json.loads((Path(__file__).resolve().parents[2] / "data" / "cloud_fixtures" /
                  "expected_findings.json").read_text())


def raw(**kw):
    base = dict(id="aws:1:x:1", cloud="aws", account="111122223333", region="ap-south-1", name="x",
                kind="bedrock_agent", identity="role", owner="team", last_seen="")
    base.update(kw)
    return RawAgent(**base)


def codes(r):
    return sorted(f.code for f in analyze(r)[2])


def test_rules_one_by_one():
    assert codes(raw(grants=[Grant(permission="s3:*", resource="logs", effect="wildcard",
                                   resource_type="s3_bucket")])) == ["DATA_WRITE", "WILDCARD_ACTION"]
    assert codes(raw(grants=[Grant(permission="AdministratorAccess", effect="admin")])) == ["ADMIN_ROLE"]
    assert codes(raw(grants=[Grant(permission="s3:GetObject", resource="customer-kyc", effect="read",
                                   resource_type="s3_bucket")])) == ["SENSITIVE_DATA_ACCESS"]
    assert codes(raw(grants=[Grant(permission="iam:PassRole", effect="passrole")])) == ["PASSROLE"]
    assert codes(raw(grants=[Grant(permission="secretsmanager:GetSecretValue", effect="secrets")])) == ["SECRETS_ACCESS"]
    assert codes(raw(trust_principals=["arn:aws:iam::444455556666:root"])) == ["CROSS_ACCOUNT_TRUST"]
    assert codes(raw(trust_principals=["*"])) == ["CROSS_ACCOUNT_TRUST"]
    assert codes(raw(public=True)) == ["PUBLIC_EXPOSURE"]
    assert codes(raw(owner=None)) == ["NO_OWNER_TAG"]
    assert codes(raw(grants=[Grant(permission="s3:GetObject", resource="company-policies",
                                   effect="read", resource_type="s3_bucket")])) == []


def test_risk_score_and_cap():
    assert score([]) == (1, [])
    assert score(["NO_OWNER_TAG"])[0] == 2
    assert score(["DATA_WRITE", "SENSITIVE_DATA_ACCESS"])[0] == 2       # same group counts once
    assert score(["ADMIN_ROLE", "WILDCARD_ACTION", "PUBLIC_EXPOSURE", "NO_OWNER_TAG"])[0] == 5   # capped


def test_fixtures_match_answer_key():
    records = run("fixtures")
    assert len(records) == 12
    assert {r.id: sorted(f.code for f in r.findings) for r in records} == KEY
    top = records[0]
    assert top.risk == 5
    kyc = next(r for r in records if r.name == "support-bot")
    assert kyc.data_access[0].name == "customer-kyc-docs" and kyc.data_access[0].sensitive
    assert all(r.name != "image-thumbnailer" for r in records)          # not an AI function


def test_scan_api_admin_only_and_replaces(client):
    body = {"mode": "fixtures", "clouds": ["aws", "azure", "gcp"]}
    assert client.post("/cloud/scan", json=body).status_code == 403            # viewer
    assert client.post("/cloud/scan", json=body, headers={"Authorization": ""}).status_code == 401
    r = client.post("/cloud/scan", json=body, headers=ADMIN_H).json()
    assert r == {"scanned": 12, "by_cloud": {"aws": 5, "azure": 4, "gcp": 3}, "notes": []}
    client.post("/cloud/scan", json={"clouds": ["aws"]}, headers=ADMIN_H)       # rescan one cloud
    assert len(client.get("/agents").json()) == 12                              # replaced, not doubled
    high = client.get("/agents?min_risk=5").json()
    assert {a["name"] for a in high} == {"support-bot", "contoso-gpt", "demand-forecast"}
    one = client.get("/agents/" + high[0]["id"]).json()
    assert one["risk"] == 5 and one["risk_reasons"]
    assert client.get("/agents/aws:nope").status_code == 404
    assert client.get("/audit/verify").json()["ok"] is True


def test_live_scan_without_cloud_login_fails_cleanly(client, monkeypatch):
    from cloud import azure

    def no_login():
        raise RuntimeError("no credential")
    monkeypatch.setattr(azure, "_token", no_login)
    r = client.post("/cloud/scan", json={"mode": "live", "clouds": ["azure"]}, headers=ADMIN_H)
    assert r.status_code == 502 and "cloud login" in r.json()["detail"]


def test_overview_and_graph(client, device):
    client.post("/cloud/scan", json={}, headers=ADMIN_H)
    signed_post(client, device, "/events", incident())
    signed_post(client, device, "/events", incident(surface="gateway", channel="image"))
    o = client.get("/overview").json()
    assert o["cloud_agents"] == 12 and o["audit_ok"] is True
    assert o["incidents_7d"]["browser"] == 1 and o["incidents_7d"]["gateway"] == 1
    assert o["high_risk"][0]["risk"] == 5 and len(o["high_risk"]) <= 8
    g = client.get("/graph").json()
    types = {n["type"] for n in g["nodes"]}
    assert {"device", "data", "ai_tool", "cloud_agent"} <= types
    assert not any("@" in n["label"] for n in g["nodes"] if n["type"] == "device")
    assert any(e["source"].startswith("cloud:") and e["label"] in ("read", "write") for e in g["edges"])
