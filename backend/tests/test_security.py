"""Day 4: only genuine, fresh, signed requests from registered devices get in."""
import secrets
from datetime import datetime, timedelta, timezone

from app.security import sign
from tests.helpers import incident, iso, now_iso, signed_post


def test_valid_signed_event_is_accepted(client, device):
    assert signed_post(client, device, "/events", incident()).status_code == 200


def test_tampered_body_is_rejected(client, device):
    r = signed_post(client, device, "/events", incident(), tamper=True)
    assert r.status_code == 401


def test_wrong_key_is_rejected(client, device):
    r = signed_post(client, device, "/events", incident(), key="11" * 32)
    assert r.status_code == 401


def test_missing_headers_are_rejected(client, device):
    r = client.post("/events", json=incident(), headers={"X-Device-Id": device["device_id"]})
    assert r.status_code == 401


def test_unknown_device_is_rejected(client, device):
    fake = {"device_id": "dev-nope0000", "device_key": device["device_key"]}
    assert signed_post(client, fake, "/events", incident()).status_code == 401


def test_old_send_time_is_rejected(client, device):
    r = signed_post(client, device, "/events", incident(), sent_at=now_iso(-600))
    assert r.status_code == 401


def test_replayed_nonce_is_rejected(client, device):
    body = incident()
    assert signed_post(client, device, "/events", body).status_code == 200
    assert signed_post(client, device, "/events", body).status_code == 409


def test_queued_event_from_an_hour_ago_is_accepted(client, device):
    """Offline queue: event happened earlier, but it is SENT now -> fine."""
    old = iso(datetime.now(timezone.utc) - timedelta(hours=1))
    assert signed_post(client, device, "/events", incident(timestamp=old)).status_code == 200


def test_event_too_far_in_future_is_rejected(client, device):
    assert signed_post(client, device, "/events", incident(timestamp=now_iso(3600))).status_code == 422


def test_enrol_code_required_when_set(client, monkeypatch):
    monkeypatch.setenv("ENROLL_CODE", "unsw-2026")
    assert client.post("/register", json={"email": "x@y.test"}).status_code == 403
    assert client.post("/register", json={"email": "x@y.test", "enroll_code": "unsw-2026"}).status_code == 200


def test_signature_matches_typescript_test_vector():
    """Same inputs as extension/tests/background.test.ts -> same signature.
    This proves the Python and TypeScript sides compute the same HMAC."""
    key = "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"
    sig = sign(key, "2026-12-08T10:15:00Z", b'{"type":"visit"}')
    assert sig == VECTOR


VECTOR = "6165254eeb82e789c2df7f0c6938cdaae65745ea8abb1fa1681dd520f442a5de"
