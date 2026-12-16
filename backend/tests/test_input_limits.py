"""Red-team findings from Sweethe (Dec 2026): size limits, strict fields, ai_tool shape."""
from tests.helpers import signed_post


def _event(**extra):
    from datetime import datetime, timezone
    import secrets
    body = {"type": "visit", "ai_tool": "chatgpt.com", "tool_status": "approved",
            "timestamp": datetime.now(timezone.utc).isoformat(), "nonce": secrets.token_hex(16)}
    body.update(extra)
    return body


def _device(client):
    return client.post("/register", json={"email": "limits@company.test"}).json()


def test_2mb_event_is_rejected_413(client):
    dev = _device(client)
    r = signed_post(client, dev, "/events", _event(extension_version="A" * 2_000_000))
    assert r.status_code == 413


def test_long_version_under_cap_is_422(client):
    dev = _device(client)
    assert signed_post(client, dev, "/events", _event(extension_version="A" * 33)).status_code == 422


def test_unknown_field_is_rejected(client):
    dev = _device(client)
    assert signed_post(client, dev, "/events", _event(prompt="secret text")).status_code == 422


def test_ai_tool_must_look_like_a_domain(client):
    dev = _device(client)
    assert signed_post(client, dev, "/events", _event(ai_tool="not a domain")).status_code == 422
    assert signed_post(client, dev, "/events", _event(ai_tool="chat.mistral.ai")).status_code == 200


def test_register_rejects_unknown_field(client):
    r = client.post("/register", json={"email": "a@b.test", "is_admin": True})
    assert r.status_code == 422


def test_normal_event_still_ok(client):
    dev = _device(client)
    assert signed_post(client, dev, "/events", _event()).status_code == 200
