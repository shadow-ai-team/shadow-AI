"""Shadow AI backend: all endpoints from contract C8.

Day 3: storage + read endpoints, nonce replay check.
Day 4: every device POST must be signed (app/security.py: verified_device).
"""
import hmac
import json
import os
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from app import audit
from app.auth import check_tokens, require_admin, require_viewer
from app import settings as settings_store
from app.bodylimit import BodySizeLimit
from app.catalog import desktop_risk, find_tool, load_catalog, load_desktop_apps, risk_for
from app.db import get_session, init_db
from app.models import CloudAgent, DesktopAppSeen, Device, Event, ExtensionSeen, LocalAgentSeen, UsedNonce
from app.schemas import CloudScanIn, EventIn, HeartbeatIn, RegisterIn, SettingsIn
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
    if body.kind == "gateway":
        # A gateway may say WHO sent a request, so only a real gateway may register as one.
        expected = os.getenv("GATEWAY_CODE", "")
        if len(expected) < 32 or not hmac.compare_digest((body.gateway_code or "").encode(),
                                                         expected.encode()):
            raise HTTPException(status_code=403, detail="gateway registration not allowed")
    device_id, device_key = new_device_credentials()
    session.add(Device(device_id=device_id, user_id=user_id_for(body.email),
                       device_key=device_key, registered_at=utcnow(),
                       extension_version=body.extension_version, kind=body.kind))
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
    if body.ai_tool and body.ai_tool.startswith("desktop:"):
        if body.surface != "desktop" or body.ai_tool[8:] not in load_desktop_apps():
            raise HTTPException(status_code=422, detail="unknown desktop app")
    if body.type == "app_inventory":
        unknown = [a.id for a in body.apps if a.id not in load_desktop_apps()]
        if unknown:
            raise HTTPException(status_code=422, detail="unknown desktop app id")
    if body.type == "agent_call" and (not body.ai_tool or not body.agent or not body.action):
        raise HTTPException(status_code=422, detail="agent_call needs ai_tool, agent and action")

    user_id = device.user_id
    if body.user_email:
        # v2 (C19): only a gateway may name the person; the email is hashed at once, never stored
        if device.kind != "gateway":
            raise HTTPException(status_code=403, detail="only a gateway may send user_email")
        user_id = user_id_for(body.user_email)
    event = Event(device_id=device.device_id, user_id=user_id, type=body.type,
                  ai_tool=body.ai_tool, tool_status=body.tool_status,
                  categories=json.dumps(body.categories),
                  sensitivity_score=body.sensitivity_score, action=body.action,
                  reason_code=body.reason_code if body.action == "overridden" else None,
                  needs_review=body.needs_review, extension_version=body.extension_version,
                  surface=body.surface, channel=body.channel,
                  agent=body.agent, model=body.model,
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

    if body.type == "app_inventory":          # v2 (C11): replaces this device's list
        for old in session.exec(select(DesktopAppSeen).where(
                DesktopAppSeen.device_id == device.device_id)).all():
            session.delete(old)
        for a in body.apps:
            session.add(DesktopAppSeen(device_id=device.device_id, app_id=a.id, name=a.name,
                                       running=a.running, seen_at=now))
    if body.type == "agent_inventory":
        for old in session.exec(select(LocalAgentSeen).where(
                LocalAgentSeen.device_id == device.device_id)).all():
            session.delete(old)
        for a in body.agents:
            session.add(LocalAgentSeen(device_id=device.device_id, source=a.source, kind=a.kind,
                                       name=a.name, command=a.command, seen_at=now))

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

    policy = settings_store.get_policy(session)
    result = []
    for tool, r in rows.items():
        if tool.startswith("desktop:"):
            app_entry = load_desktop_apps().get(tool[8:])
            risk, reasons = desktop_risk(app_entry)
            entry = {"name": app_entry["name"], "vendor": app_entry["vendor"],
                     "status": "approved" if app_entry["approved"] else "unapproved"} if app_entry else None
        else:
            entry = find_tool(tool)
            risk, reasons = risk_for(entry)
        override = settings_store.tool_status_override(policy, tool)
        result.append({
            "ai_tool": tool,
            "name": entry["name"] if entry else tool,
            "vendor": entry["vendor"] if entry else "unknown",
            "status": override or (entry["status"] if entry else "unknown"),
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
        "surface": e.surface or "browser", "channel": e.channel,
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


# ---------- v2 (C17): settings (admin changes, everyone else reads) ----------

@app.get("/settings", dependencies=[VIEWER])
def read_settings(session: Session = Depends(get_session)) -> dict:
    return settings_store.get_policy(session)


@app.put("/settings")
def change_settings(body: SettingsIn, role: str = Depends(require_admin),
                    session: Session = Depends(get_session)) -> dict:
    """Admin only (viewer -> 403). The change itself goes into the audit chain."""
    policy, changed = settings_store.save_policy(session, body.model_dump(exclude_unset=True))
    if changed:
        now = utcnow()
        event = Event(device_id="console", user_id="role:admin", type="settings_change",
                      categories=json.dumps(changed[:50]), timestamp=now, received_at=now)
        session.add(event)
        session.flush()
        audit.append(session, event)
    session.commit()
    return {"ok": True, "changed": changed, "settings": policy}


@app.get("/settings/history", dependencies=[VIEWER])
def settings_history(session: Session = Depends(get_session)) -> list[dict]:
    """Who changed what, when (from the audit-chained settings_change events)."""
    q = select(Event).where(Event.type == "settings_change").order_by(Event.timestamp.desc())
    return [{"timestamp": iso(e.timestamp), "by": e.user_id,
             "changed": json.loads(e.categories)} for e in session.exec(q).all()]


@app.get("/device/policy")
def device_policy(device: Device = Depends(verified_device),
                  session: Session = Depends(get_session)) -> dict:
    """The gateway and the extension fetch the current rules here (signed request,
    empty body). So an admin change reaches every enforcement point."""
    return settings_store.get_policy(session)


# ---------- v2 (C18): AI agents seen at the gateway ----------

# AI APIs belong to a vendor that is in the catalog (same list as gateway/engine.py)
API_VENDOR_TOOL = {"api.openai.com": "chatgpt.com", "api.anthropic.com": "claude.ai",
                   "generativelanguage.googleapis.com": "gemini.google.com",
                   "aiplatform.googleapis.com": "gemini.google.com",
                   "api.mistral.ai": "mistral.ai", "api.groq.com": "groq.com",
                   "api.deepseek.com": "deepseek.com", "api.perplexity.ai": "perplexity.ai",
                   "openrouter.ai": "openrouter.ai", "api.x.ai": "grok.com"}


def known_api(host: str) -> bool:
    return (find_tool(API_VENDOR_TOOL.get(host, host)) is not None
            or host.startswith("bedrock-runtime.") or host.endswith(".openai.azure.com"))


SECRET_TYPES = {"AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT",
                "PRIVATE_KEY", "HIGH_ENTROPY_SECRET"}


@app.get("/ai-agents", dependencies=[VIEWER])
def ai_agents(session: Session = Depends(get_session)) -> list[dict]:
    """Every AI agent (script, bot, LangChain app ...) the gateway saw calling an AI API:
    which APIs and models it uses, what kinds of company data it sends, what we did."""
    agents: dict[str, dict] = {}
    for e in session.exec(select(Event).where(Event.type == "agent_call")).all():
        a = agents.setdefault(e.agent, {"agent": e.agent, "calls": 0, "apis": set(),
                                        "models": set(), "data": Counter(), "redacted": 0,
                                        "blocked": 0, "last_seen": None})
        a["calls"] += 1
        a["apis"].add(e.ai_tool)
        if e.model:
            a["models"].add(e.model)
        a["data"].update(json.loads(e.categories))
        if e.action in ("redacted", "blocked"):
            a[e.action] += 1
        ts = as_utc(e.timestamp)
        if a["last_seen"] is None or ts > a["last_seen"]:
            a["last_seen"] = ts
    out = []
    for a in agents.values():
        risk, reasons = 1, []
        if set(a["data"]) & SECRET_TYPES:
            risk += 2
            reasons.append("sends secrets or keys to an AI API +2")
        if set(a["data"]) - SECRET_TYPES:
            risk += 1
            reasons.append("sends personal data to an AI API +1")
        unknown = [api for api in a["apis"] if not known_api(api)]
        if unknown:
            risk += 1
            reasons.append("uses an AI API not in our catalog +1")
        out.append({"agent": a["agent"], "calls": a["calls"], "apis": sorted(a["apis"]),
                    "models": sorted(a["models"]), "data_types": dict(a["data"].most_common()),
                    "redacted": a["redacted"], "blocked": a["blocked"],
                    "risk": min(risk, 5), "risk_reasons": reasons,
                    "last_seen": iso(a["last_seen"])})
    return sorted(out, key=lambda x: (-x["risk"], -x["calls"]))


# ---------- v2 (C13): every endpoint with what is on it ----------

@app.get("/endpoints", dependencies=[VIEWER])
def endpoints(session: Session = Depends(get_session)) -> list[dict]:
    """Each laptop: heartbeat status, desktop AI apps, local AI agents, AI browser extensions."""
    now = utcnow()
    apps, agents, exts = defaultdict(list), defaultdict(list), defaultdict(list)
    catalog = load_desktop_apps()
    for a in session.exec(select(DesktopAppSeen)).all():
        risk, reasons = desktop_risk(catalog.get(a.app_id))
        apps[a.device_id].append({"id": a.app_id, "name": a.name, "running": a.running,
                                  "risk": risk, "risk_reasons": reasons})
    for a in session.exec(select(LocalAgentSeen)).all():
        agents[a.device_id].append({"source": a.source, "kind": a.kind, "name": a.name,
                                    "command": a.command})
    for e in session.exec(select(ExtensionSeen)).all():
        exts[e.device_id].append({"id": e.ext_id, "name": e.name})
    out = []
    for d in session.exec(select(Device)).all():
        online = d.last_seen is not None and now - as_utc(d.last_seen) <= OFFLINE_AFTER
        out.append({"device_id": d.device_id, "user_id": d.user_id,
                    "status": "online" if online else "possibly_disabled",
                    "last_heartbeat": iso(d.last_seen), "apps": apps[d.device_id],
                    "agents": agents[d.device_id], "extensions": exts[d.device_id]})
    return out


# ---------- v2 (C12/C13): cloud AI agents ----------

def agent_out(a: CloudAgent) -> dict:
    return {"id": a.id, "cloud": a.cloud, "account": a.account, "region": a.region,
            "name": a.name, "kind": a.kind, "identity": a.identity, "model": a.model,
            "permissions": json.loads(a.permissions), "data_access": json.loads(a.data_access),
            "findings": json.loads(a.findings), "owner": a.owner, "last_seen": a.last_seen,
            "risk": a.risk, "risk_reasons": json.loads(a.risk_reasons)}


@app.post("/cloud/scan")
def cloud_scan(body: CloudScanIn, role: str = Depends(require_admin),
               session: Session = Depends(get_session)) -> dict:
    """Admin only. Replaces the records of the scanned clouds; the scan summary
    (counts only) goes into the audit chain."""
    from cloud import scan as cloud_scanner
    try:
        records, notes = cloud_scanner.run_with_notes(body.mode, body.clouds)
    except NotImplementedError as e:
        raise HTTPException(status_code=501, detail=str(e))
    except Exception as e:
        # no login / no SDK: say which, never echo credentials
        raise HTTPException(status_code=502, detail=f"cloud scan failed: {type(e).__name__} "
                            "(check the cloud login for the backend window and the read-only role)")
    for old in session.exec(select(CloudAgent).where(CloudAgent.cloud.in_(body.clouds))).all():
        session.delete(old)
    session.flush()
    by_cloud = Counter()
    for r in records:
        by_cloud[r.cloud] += 1
        session.add(CloudAgent(id=r.id, cloud=r.cloud, account=r.account, region=r.region,
                               name=r.name, kind=r.kind, identity=r.identity, model=r.model,
                               permissions=r.permissions.model_dump_json(),
                               data_access=json.dumps([d.model_dump() for d in r.data_access]),
                               findings=json.dumps([f.model_dump() for f in r.findings]),
                               owner=r.owner, last_seen=r.last_seen, risk=r.risk,
                               risk_reasons=json.dumps(r.risk_reasons)))
    now = utcnow()
    summary = [f"{cloud}:{n}" for cloud, n in sorted(by_cloud.items())] + [f"mode:{body.mode}"]
    event = Event(device_id="console", user_id="role:admin", type="cloud_scan",
                  categories=json.dumps(summary), timestamp=now, received_at=now)
    session.add(event)
    session.flush()
    audit.append(session, event)
    session.commit()
    return {"scanned": len(records), "by_cloud": dict(by_cloud), "notes": notes[:50]}


@app.get("/agents", dependencies=[VIEWER])
def cloud_agents(cloud: Optional[str] = None, min_risk: int = 1,
                 session: Session = Depends(get_session)) -> list[dict]:
    q = select(CloudAgent).where(CloudAgent.risk >= min_risk)
    if cloud:
        q = q.where(CloudAgent.cloud == cloud)
    return sorted((agent_out(a) for a in session.exec(q).all()), key=lambda x: (-x["risk"], x["name"]))


@app.get("/agents/{agent_id:path}", dependencies=[VIEWER])
def cloud_agent(agent_id: str, session: Session = Depends(get_session)) -> dict:
    a = session.get(CloudAgent, agent_id)
    if a is None:
        raise HTTPException(status_code=404, detail="no such agent")
    return agent_out(a)


# ---------- v2 (C13): the single pane ----------

@app.get("/overview", dependencies=[VIEWER])
def overview(session: Session = Depends(get_session)) -> dict:
    """Everything AI in the company on one screen: browser, desktop, gateway, agents, cloud."""
    now = utcnow()
    week = now - timedelta(days=7)
    inv = inventory(session)
    browser_tools = [r for r in inv if not r["ai_tool"].startswith("desktop:")]
    desktop_apps = {a.app_id for a in session.exec(select(DesktopAppSeen)).all()}
    local_agents = session.exec(select(LocalAgentSeen)).all()
    clouds = session.exec(select(CloudAgent)).all()
    gateway_agents = ai_agents(session)
    incidents_7d = Counter()
    for e in session.exec(select(Event).where(Event.type == "incident")).all():
        if as_utc(e.timestamp) >= week:
            incidents_7d[e.surface or "browser"] += 1
    devs = devices(session)

    high = []
    for a in clouds:
        if a.risk >= 4:
            codes = [f["code"] for f in json.loads(a.findings)]
            high.append({"kind": "cloud_agent", "id": a.id, "name": f"{a.name} ({a.cloud})",
                         "risk": a.risk, "why": ", ".join(codes[:3]).lower().replace("_", " ")})
    for r in inv:
        if r["risk"] >= 4 and (r["visits"] or r["incidents"]):
            kind = "desktop_app" if r["ai_tool"].startswith("desktop:") else "ai_tool"
            high.append({"kind": kind, "id": r["ai_tool"], "name": r["name"], "risk": r["risk"],
                         "why": "; ".join(r["risk_reasons"][:2])})
    for g in gateway_agents:
        if g["risk"] >= 4:
            high.append({"kind": "ai_agent", "id": g["agent"], "name": g["agent"], "risk": g["risk"],
                         "why": "; ".join(g["risk_reasons"][:2])})
    high.sort(key=lambda x: -x["risk"])
    return {
        "browser_tools": len(browser_tools),
        "desktop_apps": len(desktop_apps),
        "local_agents": len(local_agents),
        "gateway_agents": len(gateway_agents),
        "cloud_agents": len(clouds),
        "incidents_7d": {"browser": incidents_7d["browser"], "desktop": incidents_7d["desktop"],
                         "gateway": incidents_7d["gateway"]},
        "high_risk": high[:8],
        "devices": {"online": sum(d["status"] == "online" for d in devs),
                    "possibly_disabled": sum(d["status"] != "online" for d in devs)},
        "audit_ok": audit.verify(session)["ok"],
    }


MAX_NODES = 150


@app.get("/graph", dependencies=[VIEWER])
def graph(days: int = 14, session: Session = Depends(get_session)) -> dict:
    """Who sends what data to which AI. Device nodes use the keyed user id, never an email."""
    days = max(1, min(days, 90))
    since = utcnow() - timedelta(days=days)
    nodes: dict[str, dict] = {}
    edges: Counter = Counter()

    gateway_users = {d.user_id for d in session.exec(select(Device).where(Device.kind == "gateway")).all()}

    def node(nid, label, ntype, risk=None):
        nodes.setdefault(nid, {"id": nid, "label": label, "type": ntype, "risk": risk})

    for e in session.exec(select(Event).where(Event.type.in_(["incident", "agent_call"]))).all():
        if as_utc(e.timestamp) < since or not e.ai_tool:
            continue
        if e.type == "agent_call":
            src = f"agent:{e.agent}"
            node(src, e.agent, "ai_agent")
        elif e.surface == "gateway" and e.user_id in gateway_users:
            src = "gateway"
            node(src, "gateway (no login)", "device")
        else:
            src = f"user:{e.user_id}"
            node(src, e.user_id[:8] + "…", "device")
        tool = f"tool:{e.ai_tool}"
        node(tool, e.ai_tool, "ai_tool")
        for cat in json.loads(e.categories):
            data = f"data:{cat}"
            node(data, cat, "data")
            edges[(src, data, cat)] += 1
            edges[(data, tool, e.action or "")] += 1
    for a in session.exec(select(CloudAgent)).all():
        aid = f"cloud:{a.id}"
        node(aid, f"{a.name} ({a.cloud})", "cloud_agent", a.risk)
        for d in json.loads(a.data_access):
            did = f"store:{d['name']}"
            node(did, d["name"], "data", 5 if d["sensitive"] else None)
            edges[(aid, did, d["access"])] += 1
        if a.model:
            mid = f"tool:{a.model}"
            node(mid, a.model, "ai_tool")
            edges[(aid, mid, "model")] += 1

    edge_list = [{"source": s, "target": t, "label": l, "weight": w}
                 for (s, t, l), w in edges.items()]
    if len(nodes) > MAX_NODES:      # keep the heaviest edges and the nodes they touch
        edge_list.sort(key=lambda e: -e["weight"])
        keep, kept_edges = set(), []
        for e in edge_list:
            new = {e["source"], e["target"]} - keep
            if len(keep) + len(new) > MAX_NODES:
                continue
            keep |= new
            kept_edges.append(e)
        nodes = {k: v for k, v in nodes.items() if k in keep}
        edge_list = kept_edges
    return {"nodes": list(nodes.values()), "edges": edge_list}
