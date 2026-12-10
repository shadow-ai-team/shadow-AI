"""Day 6 (rate limit, extension inventory) and Day 7 (risk score, audit log)."""
import secrets

from sqlmodel import Session, select

from app.catalog import find_tool, risk_for
from app.main import app
from app.models import Event
from tests.helpers import incident, now_iso, signed_post


def send(client, device, body):
    return signed_post(client, device, "/events", body)


# ---------- Day 6: rate limit ----------

def test_rate_limit_blocks_a_flood(client, device, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "5")
    codes = [send(client, device, incident()).status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_rate_limit_is_per_device(client, device, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "2")
    other = client.post("/register", json={"email": "other@company.test"}).json()
    send(client, device, incident())
    send(client, device, incident())
    assert send(client, device, incident()).status_code == 429
    assert send(client, other, incident()).status_code == 200   # a different laptop is fine


# ---------- Day 6: extension inventory ----------

def test_uninstalled_extension_disappears(client, device):
    def report(exts):
        return send(client, device, {"type": "ext_inventory", "timestamp": now_iso(),
                                     "nonce": secrets.token_hex(16), "extensions": exts})
    report([{"id": "a", "name": "AI Writer"}, {"id": "b", "name": "ChatGPT Sidebar"}])
    assert len(client.get("/extensions").json()) == 2
    report([{"id": "a", "name": "AI Writer"}])          # user removed ChatGPT Sidebar
    assert client.get("/extensions").json() == [{"id": "a", "name": "AI Writer", "devices": 1}]


# ---------- Day 7: vendor risk score ----------

def test_risk_score_examples():
    assert risk_for(find_tool("notebooklm.google.com"))[0] == 2   # approved, no training, long retention
    assert risk_for(find_tool("chatgpt.com"))[0] == 3             # approved, opt-out, long retention
    assert risk_for(find_tool("deepseek.com"))[0] == 4            # unapproved, opt-out, unknown retention
    assert risk_for(find_tool("meta.ai"))[0] == 5                 # unapproved, no opt-out, unknown retention
    assert risk_for(None)[0] == 4                                 # tool not in the catalog


def test_risk_score_never_leaves_1_to_5():
    from app.catalog import load_catalog
    assert all(1 <= risk_for(e)[0] <= 5 for e in load_catalog())


def test_risk_reasons_explain_the_score():
    score, reasons = risk_for(find_tool("meta.ai"))
    assert "trains on your data with no opt-out" in reasons
    assert "not approved by the company" in reasons


def test_inventory_and_catalog_show_risk(client, device):
    send(client, device, {"type": "visit", "ai_tool": "meta.ai", "tool_status": "unapproved",
                          "timestamp": now_iso(), "nonce": secrets.token_hex(16)})
    row = client.get("/inventory").json()[0]
    assert row["risk"] == 5 and row["risk_reasons"]
    cat = client.get("/catalog").json()
    assert len(cat) == 54 and cat[0]["risk"] == 5                # riskiest first


# ---------- Day 7: tamper-evident audit log ----------

def test_audit_chain_is_ok_after_normal_use(client, device):
    for _ in range(3):
        send(client, device, incident())
    assert client.get("/audit/verify").json() == {"ok": True, "entries": 3}


def test_editing_an_old_event_is_detected(client, device):
    for _ in range(3):
        send(client, device, incident())
    with Session(app.state.test_engine) as s:          # an insider edits the database directly
        ev = s.exec(select(Event).order_by(Event.id)).first()
        ev.action = "allowed"
        s.add(ev)
        s.commit()
    result = client.get("/audit/verify").json()
    assert result["ok"] is False and "edited" in result["reason"]


def test_deleting_an_event_is_detected(client, device):
    for _ in range(3):
        send(client, device, incident())
    with Session(app.state.test_engine) as s:
        s.delete(s.exec(select(Event).order_by(Event.id)).all()[1])
        s.commit()
    result = client.get("/audit/verify").json()
    assert result["ok"] is False and "deleted" in result["reason"]


def test_sneaking_in_an_event_is_detected(client, device):
    send(client, device, incident())
    with Session(app.state.test_engine) as s:          # added straight into the DB, bypassing the API
        first = s.exec(select(Event)).first()
        s.add(Event(device_id=first.device_id, user_id=first.user_id, type="incident",
                    ai_tool="chatgpt.com", action="allowed", timestamp=first.timestamp,
                    received_at=first.received_at))
        s.commit()
    result = client.get("/audit/verify").json()
    assert result["ok"] is False and "outside the audit log" in result["reason"]
