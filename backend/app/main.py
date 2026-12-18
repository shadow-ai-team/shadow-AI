"""Shadow AI backend: all endpoints from contract C8.

Day 3: storage + read endpoints, nonce replay check.
Day 4: every device POST must be signed (app/security.py: verified_device).
"""
import json
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from app import audit
from app.auth import check_tokens, require_viewer
from app.bodylimit import BodySizeLimit
from app.catalog import find_tool, load_catalog, risk_for
from app.db import get_session, init_db
from app.models import Device, Event, ExtensionSeen, UsedNonce
from app.schemas import EventIn, HeartbeatIn, RegisterIn
from app.security import enroll_code, new_device_credentials, user_id_for, verified_device

OFFLINE_AFTER = timedelta(minutes=3)
MAX_EVENT_AGE = timedelta(days=7)        # queued events older than this are dropped
MAX_FUTURE = timedelta(minutes=5)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(ts: Optional[datetime]) -> Optional[datetime]:
    """All times are stored and compared in UTC with time-zone info."""
    if ts is None:
        return None
    return ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    check_tokens()   # v2 (C14): refuse to start without ADMIN_TOKEN / VIEWER_TOKEN
    init_db()
    yield


app = FastAPI(title="Shadow AI backend", version="0.4.0", lifespan=lifespan)
app.add_middleware(BodySizeLimit)  # > 64 KB -> 413 before anything is parsed


# ---------- helpers ----------

def use_nonce(session: Session, nonce: str, device_id: str) -> None:
    """Reject a nonce we have seen before (replay attack)."""
    if session.get(UsedNonce, nonce) is not None:
        raise HTTPException(status_code=409, detail="nonce already used")
    session.add(UsedNonce(nonce=nonce, device_id=device_id, seen_at=utcnow()))


# ---------- write endpoints ----------

@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/register")
def register(body: RegisterIn, session: Session = Depends(get_session)) -> dict:
    """Creates a device. The email is turned into a keyed user id and NOT stored."""
    code = enroll_code()
    if code and body.enroll_code != code:
        raise HTTPException(status_code=403, detail="wrong enrolment code")
    device_id, device_key = new_device_credentials()
    session.add(Device(device_id=device_id, user_id=user_id_for(body.email),
                       device_key=device_key, registered_at=utcnow(),
                       extension_version=body.extension_version))
    session.commit()
    return {"device_id": device_id, "device_key": device_key}


@app.post("/events")
def post_event(body: EventIn,
               device: Device = Depends(verified_device),
               session: Session = Depends(get_session)) -> dict:
    device = session.merge(device)
    use_nonce(session, body.nonce, device.device_id)
    now = utcnow()
    event_time = as_utc(body.timestamp)
    if event_time > now + MAX_FUTURE or event_time < now - MAX_EVENT_AGE:
        raise HTTPException(status_code=422, detail="event timestamp out of range")

    if body.type == "incident" and (not body.ai_tool or not body.action):
        raise HTTPException(status_code=422, detail="incident needs ai_tool and action")
    if body.type == "visit" and not body.ai_tool:
        raise HTTPException(status_code=422, detail="visit needs ai_tool")

    event = Event(device_id=device.device_id, user_id=device.user_id, type=body.type,
                  ai_tool=body.ai_tool, tool_status=body.tool_status,
                  categories=json.dumps(body.categories),
                  sensitivity_score=body.sensitivity_score, action=body.action,
                  reason_code=body.reason_code if body.action == "overridden" else None,
                  needs_review=body.needs_review, extension_version=body.extension_version,
                  timestamp=event_time, received_at=now)
    session.add(event)

    if body.type == "ext_inventory":
        # The report is the full current list: replace what we knew for this device,
        # so an extension that was uninstalled disappears.
        for old in session.exec(select(ExtensionSeen).where(
                ExtensionSeen.device_id == device.device_id)).all():
            session.delete(old)
        for ext in body.extensions:
            session.add(ExtensionSeen(device_id=device.device_id, ext_id=ext.id,
                                      name=ext.name, last_reported=now))

    session.flush()                 # gives the event its id
    audit.append(session, event)    # Day 7: add it to the hash chain
    device.last_seen = now
    device.extension_version = body.extension_version
    session.commit()
    session.refresh(event)
    return {"ok": True, "id": event.id}


@app.post("/heartbeat")
def heartbeat(body: HeartbeatIn,
               device: Device = Depends(verified_device),
               session: Session = Depends(get_session)) -> dict:
    device = session.merge(device)
    use_nonce(session, body.nonce, device.device_id)
    device.last_seen = utcnow()
    device.extension_version = body.extension_version
    session.commit()
    return {"ok": True}


# ---------- read endpoints (for the dashboard) ----------
# v2 (C14): every read endpoint needs a console token (viewer or admin).

VIEWER = Depends(require_viewer)

def iso(ts: Optional[datetime]) -> Optional[str]:
    ts = as_utc(ts)
    return ts.replace(microsecond=0).isoformat().replace("+00:00", "Z") if ts else None


@app.get("/inventory", dependencies=[VIEWER])
def inventory(session: Session = Depends(get_session)) -> list[dict]:
    rows: dict[str, dict] = {}
    users: dict[str, set] = defaultdict(set)
    for e in session.exec(select(Event).where(Event.ai_tool.is_not(None))).all():
        r = rows.setdefault(e.ai_tool, {"visits": 0, "incidents": 0,
                                        "needs_review": False, "last_seen": None})
        if e.type == "visit":
            r["visits"] += 1
        elif e.type == "incident":
            r["incidents"] += 1
        r["needs_review"] = r["needs_review"] or e.needs_review
        users[e.ai_tool].add(e.user_id)
        ts = as_utc(e.timestamp)
        if r["last_seen"] is None or ts > r["last_seen"]:
            r["last_seen"] = ts

    result = []
    for tool, r in rows.items():
        entry = find_tool(tool)
        risk, reasons = risk_for(entry)
        result.append({
            "ai_tool": tool,
            "name": entry["name"] if entry else tool,
            "vendor": entry["vendor"] if entry else "unknown",
            "status": entry["status"] if entry else "unknown",
            "risk": risk, "risk_reasons": reasons,
            "visits": r["visits"], "users": len(users[tool]), "incidents": r["incidents"],
            "needs_review": r["needs_review"] or entry is None,
            "last_seen": iso(r["last_seen"]),
        })
    return sorted(result, key=lambda x: (-x["incidents"], -x["visits"]))


@app.get("/incidents", dependencies=[VIEWER])
def incidents(limit: int = 200, session: Session = Depends(get_session)) -> list[dict]:
    limit = max(1, min(limit, 1000))
    q = select(Event).where(Event.type == "incident").order_by(Event.timestamp.desc()).limit(limit)
    return [{
        "id": e.id, "timestamp": iso(e.timestamp), "user_id": e.user_id,
        "device_id": e.device_id, "ai_tool": e.ai_tool, "tool_status": e.tool_status,
        "categories": json.loads(e.categories), "sensitivity_score": e.sensitivity_score,
        "action": e.action, "reason_code": e.reason_code,
    } for e in session.exec(q).all()]


@app.get("/stats", dependencies=[VIEWER])
def stats(session: Session = Depends(get_session)) -> dict:
    events = session.exec(select(Event).where(Event.type == "incident")).all()
    by_action, by_category, by_day, by_tool = Counter(), Counter(), Counter(), Counter()
    for e in events:
        by_action[e.action] += 1
        by_category.update(json.loads(e.categories))
        by_day[as_utc(e.timestamp).date().isoformat()] += 1
        by_tool[e.ai_tool] += 1
    return {
        "total_incidents": len(events),
        "by_action": dict(by_action),
        "by_category": dict(by_category.most_common()),
        "by_day": [{"day": d, "incidents": n} for d, n in sorted(by_day.items())],
        "top_tools": [{"ai_tool": t, "incidents": n} for t, n in by_tool.most_common(10)],
    }


@app.get("/devices", dependencies=[VIEWER])
def devices(session: Session = Depends(get_session)) -> list[dict]:
    now = utcnow()
    out = []
    for d in session.exec(select(Device)).all():
        online = d.last_seen is not None and now - as_utc(d.last_seen) <= OFFLINE_AFTER
        out.append({"device_id": d.device_id, "user_id": d.user_id,
                    "last_seen": iso(d.last_seen),
                    "status": "online" if online else "possibly_disabled"})
    return out


@app.get("/catalog", dependencies=[VIEWER])
def catalog() -> list[dict]:
    """Every tool in the catalog with its risk score and the reasons for it."""
    out = []
    for entry in load_catalog():
        risk, reasons = risk_for(entry)
        out.append({"domain": entry["domain"], "name": entry["name"], "vendor": entry["vendor"],
                    "category": entry["category"], "status": entry["status"],
                    "trains_on_data": entry.get("trains_on_data"),
                    "retention": entry.get("retention"),
                    "hosting_country": entry.get("hosting_country"),
                    "risk": risk, "risk_reasons": reasons, "source": entry.get("source")})
    return sorted(out, key=lambda x: (-x["risk"], x["name"]))


@app.get("/audit/verify", dependencies=[VIEWER])
def audit_verify(session: Session = Depends(get_session)) -> dict:
    """Recomputes the hash chain. ok=false means someone changed the history."""
    return audit.verify(session)


@app.get("/extensions", dependencies=[VIEWER])
def extensions(session: Session = Depends(get_session)) -> list[dict]:
    grouped: dict[tuple, set] = defaultdict(set)
    for row in session.exec(select(ExtensionSeen)).all():
        grouped[(row.ext_id, row.name)].add(row.device_id)
    return sorted(({"id": i, "name": n, "devices": len(devs)}
                   for (i, n), devs in grouped.items()), key=lambda x: -x["devices"])


@app.get("/auth/whoami")
def whoami(role: str = Depends(require_viewer)) -> dict:
    """The dashboard calls this after login to know which buttons to show."""
    return {"role": role}
