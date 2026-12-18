"""v2 (C19): per-person identity at the gateway (proxy login -> keyed user id)."""
import pytest

from app.security import user_id_for
from tests.helpers import incident, signed_post

GW_CODE = "test-gateway-code-0123456789abcdefghijk"


@pytest.fixture
def gateway(client, monkeypatch):
    monkeypatch.setenv("GATEWAY_CODE", GW_CODE)
    r = client.post("/register", json={"email": "gateway@jasmora.local", "kind": "gateway",
                                       "gateway_code": GW_CODE})
    assert r.status_code == 200
    return r.json()


def test_gateway_needs_the_code(client, monkeypatch):
    monkeypatch.setenv("GATEWAY_CODE", GW_CODE)
    for body in [{"email": "g@x.test", "kind": "gateway"},
                 {"email": "g@x.test", "kind": "gateway", "gateway_code": "wrong"}]:
        assert client.post("/register", json=body).status_code == 403


def test_gateway_refused_when_no_code_configured(client, monkeypatch):
    monkeypatch.delenv("GATEWAY_CODE", raising=False)
    r = client.post("/register", json={"email": "g@x.test", "kind": "gateway", "gateway_code": ""})
    assert r.status_code == 403


def test_gateway_event_gets_the_persons_keyed_id(client, gateway):
    r = signed_post(client, gateway, "/events",
                    incident(surface="gateway", user_email="Ravi.Kumar@Company.test"))
    assert r.status_code == 200
    row = client.get("/incidents").json()[0]
    assert row["user_id"] == user_id_for("ravi.kumar@company.test")   # same id as his extension would get
    assert "ravi" not in str(client.get("/incidents").json()).lower()  # the email itself is nowhere


def test_extension_cannot_claim_to_be_someone_else(client, device):
    r = signed_post(client, device, "/events", incident(user_email="ceo@company.test"))
    assert r.status_code == 403


def test_gateway_without_login_still_works(client, gateway):
    assert signed_post(client, gateway, "/events", incident(surface="gateway")).status_code == 200
    g = client.get("/graph").json()
    assert any(n["id"] == "gateway" for n in g["nodes"])


def test_logged_in_user_is_own_node_in_graph(client, gateway):
    signed_post(client, gateway, "/events", incident(surface="gateway", user_email="ravi@company.test"))
    labels = [n["label"] for n in client.get("/graph").json()["nodes"] if n["type"] == "device"]
    assert any(l.startswith("u-") for l in labels) and not any("@" in l for l in labels)


def test_bad_email_rejected(client, gateway):
    r = signed_post(client, gateway, "/events", incident(surface="gateway", user_email="not an email"))
    assert r.status_code == 422
