"""v2 (C17): settings - admin changes, viewer reads, every change is audited."""
from tests.conftest import ADMIN
from tests.helpers import incident, now_iso, signed_post
from app.security import sign

ADMIN_H = {"Authorization": f"Bearer {ADMIN}"}


def test_viewer_reads_defaults(client):
    s = client.get("/settings").json()
    assert s["rules"]["PAN"] == "redact"
    assert s["rules"]["AWS_KEY"] == "block"
    assert s["tool_status"] == {}


def test_viewer_cannot_change(client):
    r = client.put("/settings", json={"rules": {"PAN": "allow"}})
    assert r.status_code == 403
    assert client.get("/settings").json()["rules"]["PAN"] == "redact"


def test_no_token_cannot_change(client):
    r = client.put("/settings", json={"rules": {"PAN": "allow"}}, headers={"Authorization": ""})
    assert r.status_code == 401


def test_admin_changes_and_it_is_audited(client):
    r = client.put("/settings", headers=ADMIN_H,
                   json={"rules": {"EMAIL": "redact"}, "tool_status": {"deepseek.com": "blocked"}})
    assert r.status_code == 200
    assert r.json()["changed"] == ["rule:EMAIL", "tool:deepseek.com"]
    s = client.get("/settings").json()
    assert s["rules"]["EMAIL"] == "redact" and s["rules"]["PAN"] == "redact"
    assert s["tool_status"] == {"deepseek.com": "blocked"}
    hist = client.get("/settings/history").json()
    assert hist[0]["changed"] == ["rule:EMAIL", "tool:deepseek.com"]
    assert client.get("/audit/verify").json()["ok"] is True


def test_bad_settings_rejected(client):
    for body in [{"rules": {"NOT_A_TYPE": "block"}}, {"rules": {"PAN": "delete-everything"}},
                 {"tool_status": {"<script>": "blocked"}}, {"secret_backdoor": True}]:
        assert client.put("/settings", headers=ADMIN_H, json=body).status_code == 422


def test_inventory_shows_admin_status(client, device):
    signed_post(client, device, "/events", incident(ai_tool="deepseek.com"))
    client.put("/settings", headers=ADMIN_H, json={"tool_status": {"deepseek.com": "blocked"}})
    row = client.get("/inventory").json()[0]
    assert row["status"] == "blocked"


def test_device_policy_needs_signature(client, device):
    client.headers.pop("Authorization")
    assert client.get("/device/policy").status_code == 401
    sent = now_iso()
    r = client.get("/device/policy", headers={
        "X-Device-Id": device["device_id"], "X-Sent-At": sent,
        "X-Signature": sign(device["device_key"], sent, b"")})
    assert r.status_code == 200 and r.json()["rules"]["PAN"] == "redact"


def test_gateway_image_incident(client, device):
    r = signed_post(client, device, "/events",
                    incident(surface="gateway", channel="image", action="redacted"))
    assert r.status_code == 200
    row = client.get("/incidents").json()[0]
    assert row["surface"] == "gateway" and row["channel"] == "image"
    assert client.get("/audit/verify").json()["ok"] is True


def test_unknown_surface_rejected(client, device):
    r = signed_post(client, device, "/events", incident(surface="satellite"))
    assert r.status_code == 422


def test_agent_call_and_ai_agents(client, device):
    body = incident(type="agent_call", surface="gateway", ai_tool="api.openai.com",
                    agent="openai-python @ 10.0.0.12", model="gpt-4o-mini",
                    categories=["AWS_KEY", "PAN"], action="redacted")
    assert signed_post(client, device, "/events", body).status_code == 200
    rows = client.get("/ai-agents").json()
    assert rows[0]["agent"] == "openai-python @ 10.0.0.12"
    assert rows[0]["models"] == ["gpt-4o-mini"] and rows[0]["redacted"] == 1
    assert rows[0]["risk"] >= 4
    assert client.get("/audit/verify").json()["ok"] is True


def test_agent_call_rejects_injection(client, device):
    body = incident(type="agent_call", surface="gateway", ai_tool="api.openai.com",
                    agent="bot; DROP TABLE", action="allowed")
    assert signed_post(client, device, "/events", body).status_code == 422
