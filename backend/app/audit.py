"""Day 7: tamper-evident audit log (a hash chain).

Every accepted event gets an AuditEntry:
    entry_hash = SHA-256(prev_hash + canonical JSON of the event)
The first entry uses prev_hash = 64 zeros. If anyone edits or deletes an old
event, its hash no longer matches, and /audit/verify shows where the chain breaks.
"""
import hashlib
import json
from datetime import timezone

from sqlmodel import Session, select

from app.models import AuditEntry, Event

GENESIS = "0" * 64


def _iso(ts):
    if ts is None:
        return None
    ts = ts.replace(tzinfo=timezone.utc) if ts.tzinfo is None else ts.astimezone(timezone.utc)
    return ts.replace(microsecond=0).isoformat()


def canonical(event: Event) -> str:
    """The exact text we hash: fixed key order, no spaces, times in UTC.
    v2 fields (surface, channel) are added only when they differ from the v1
    default, so chains written before v2 still verify."""
    data = {
        "id": event.id, "device_id": event.device_id, "user_id": event.user_id,
        "type": event.type, "ai_tool": event.ai_tool, "tool_status": event.tool_status,
        "categories": event.categories, "sensitivity_score": event.sensitivity_score,
        "action": event.action, "reason_code": event.reason_code,
        "needs_review": event.needs_review, "timestamp": _iso(event.timestamp),
        "received_at": _iso(event.received_at),
    }
    if getattr(event, "surface", "browser") not in (None, "browser"):
        data["surface"] = event.surface
    for field in ("channel", "agent", "model"):
        if getattr(event, field, None):
            data[field] = getattr(event, field)
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def entry_hash(prev_hash: str, event: Event) -> str:
    return hashlib.sha256((prev_hash + canonical(event)).encode()).hexdigest()


def append(session: Session, event: Event) -> AuditEntry:
    """Call after session.flush() so the event has its id."""
    last = session.exec(select(AuditEntry).order_by(AuditEntry.id.desc())).first()
    prev = last.entry_hash if last else GENESIS
    entry = AuditEntry(event_id=event.id, prev_hash=prev, entry_hash=entry_hash(prev, event))
    session.add(entry)
    return entry


def verify(session: Session) -> dict:
    """Walk the chain from the start and recompute every hash."""
    entries = session.exec(select(AuditEntry).order_by(AuditEntry.id)).all()
    prev = GENESIS
    for entry in entries:
        if entry.prev_hash != prev:
            return {"ok": False, "broken_at": entry.id, "reason": "chain link changed or entry removed"}
        event = session.get(Event, entry.event_id)
        if event is None:
            return {"ok": False, "broken_at": entry.id, "reason": "event was deleted"}
        if entry_hash(prev, event) != entry.entry_hash:
            return {"ok": False, "broken_at": entry.id, "reason": f"event {event.id} was edited"}
        prev = entry.entry_hash
    logged = {e.event_id for e in entries}
    unlogged = [e.id for e in session.exec(select(Event)).all() if e.id not in logged]
    if unlogged:
        return {"ok": False, "broken_at": None,
                "reason": f"{len(unlogged)} event(s) were added outside the audit log"}
    return {"ok": True, "entries": len(entries)}
