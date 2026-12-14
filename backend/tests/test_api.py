import secrets
from datetime import datetime, timedelta, timezone

from tests.helpers import incident, iso, now_iso, signed_post


def send(client, device, body):
    return signed_post(client, device, "/events", body)


def test_register_gives_credentials_and_hides_email(client, device):
    assert device["device_id"].startswith("dev-") and len(device["device_key"]) == 64
    devs = client.get("/devices").json()
    assert devs[0]["user_id"].startswith("u-")
    assert "demo" not in str(devs).lower()            # the email is never stored or returned


def test_same_email_gives_same_user_id(client):
    a = client.post("/register", json={"email": "a@x.test"}).json()
    b = client.post("/register", json={"email": " A@X.test "}).json()
    users = {d["device_id"]: d["user_id"] for d in client.get("/devices").json()}
    assert users[a["device_id"]] == users[b["device_id"]]


def test_incident_is_stored_and_listed(client, device):
    assert send(client, device, incident()).status_code == 200
    rows = client.get("/incidents").json()
    assert len(rows) == 1
    assert rows[0]["categories"] == ["AWS_KEY", "PAN"]
    assert rows[0]["action"] == "redacted"


def test_unknown_category_is_rejected(client, device):
    assert send(client, device, incident(categories=["PASSWORDZ"])).status_code == 422


def test_bad_action_is_rejected(client, device):
    assert send(client, device, incident(action="deleted")).status_code == 422


def test_inventory_counts_and_flags_unknown_tools(client, device):
    send(client, device, {"type": "visit", "ai_tool": "chat.mistral.ai", "tool_status": "unapproved",
                          "timestamp": now_iso(), "nonce": secrets.token_hex(16)})
    send(client, device, {"type": "visit", "ai_tool": "myaichat.example", "tool_status": "unknown",
                          "needs_review": True, "timestamp": now_iso(), "nonce": secrets.token_hex(16)})
    send(client, device, incident())
    inv = {row["ai_tool"]: row for row in client.get("/inventory").json()}
    assert inv["chat.mistral.ai"]["name"] == "Le Chat"          # subdomain matched to catalog
    assert inv["myaichat.example"]["needs_review"] is True
    assert inv["chatgpt.com"]["incidents"] == 1 and inv["chatgpt.com"]["users"] == 1


def test_stats(client, device):
    send(client, device, incident())
    send(client, device, incident(action="blocked", categories=["AWS_KEY"]))
    s = client.get("/stats").json()
    assert s["total_incidents"] == 2
    assert s["by_action"] == {"redacted": 1, "blocked": 1}
    assert s["by_category"]["AWS_KEY"] == 2
    assert s["top_tools"][0] == {"ai_tool": "chatgpt.com", "incidents": 2}


def test_heartbeat_marks_device_online(client, device):
    assert client.get("/devices").json()[0]["status"] == "possibly_disabled"
    r = signed_post(client, device, "/heartbeat",
                    {"extension_version": "0.3.0", "timestamp": now_iso(), "nonce": secrets.token_hex(16)})
    assert r.status_code == 200
    assert client.get("/devices").json()[0]["status"] == "online"


def test_extension_inventory(client, device):
    body = {"type": "ext_inventory", "timestamp": now_iso(), "nonce": secrets.token_hex(16),
            "extensions": [{"id": "abc", "name": "AI Writer"}]}
    assert send(client, device, body).status_code == 200
    assert client.get("/extensions").json() == [{"id": "abc", "name": "AI Writer", "devices": 1}]


def test_override_keeps_reason_code_only(client, device):
    send(client, device, incident(action="overridden", reason_code="business_need"))
    assert client.get("/incidents").json()[0]["reason_code"] == "business_need"
