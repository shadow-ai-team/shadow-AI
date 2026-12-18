"""Fill the database with realistic FAKE data for the dashboard (Manishka).

Writes straight into the database, so it keeps working after Day 4 turns on
signatures. Usage (from backend/):
    python seed.py            # add data
    python seed.py --reset    # wipe the database first
"""
import json
import random
import secrets
import sys
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, SQLModel

from app import audit
from app.catalog import find_tool, load_catalog
from app.db import engine, init_db
from app.models import CloudAgent, DesktopAppSeen, Device, Event, ExtensionSeen, LocalAgentSeen
from app.security import new_device_credentials, user_id_for

random.seed(7)
NOW = datetime.now(timezone.utc)
CATS = {
    "pii": ["AADHAAR", "PAN", "CREDIT_CARD", "EMAIL", "PHONE_IN", "IFSC", "BANK_ACCOUNT", "PASSPORT_IN"],
    "secret": ["AWS_KEY", "GOOGLE_API_KEY", "OPENAI_KEY", "GITHUB_TOKEN", "JWT", "PRIVATE_KEY",
               "HIGH_ENTROPY_SECRET"],
    "other": ["SOURCE_CODE", "CONFIDENTIAL_MARKER"],
}
UNKNOWN_TOOLS = ["askgpt-helper.example", "llmchat.example", "copilotpro-free.example"]
AI_EXTENSIONS = [("ext-aiwriter", "AI Writer Pro"), ("ext-chatsidebar", "ChatGPT Sidebar"),
                 ("ext-summarize", "Summarize AI")]


def pick_categories():
    group = random.choices(["pii", "secret", "other", "mix"], weights=[45, 25, 15, 15])[0]
    if group == "mix":
        return sorted({random.choice(CATS["pii"]), random.choice(CATS["secret"])})
    return sorted(set(random.sample(CATS[group], k=random.choice([1, 1, 2]))))


def action_for(categories, status):
    if any(c in CATS["secret"][:6] for c in categories) or status == "unapproved":
        return random.choices(["blocked", "overridden"], weights=[85, 15])[0]
    if any(c in ["AADHAAR", "PAN", "CREDIT_CARD", "BANK_ACCOUNT", "PASSPORT_IN"] for c in categories):
        return random.choices(["redacted", "overridden"], weights=[85, 15])[0]
    return random.choices(["warned", "allowed"], weights=[80, 20])[0]


def main():
    if "--reset" in sys.argv:
        SQLModel.metadata.drop_all(engine)
    init_db()
    catalog = load_catalog()
    popular = [e["domain"] for e in catalog[:12]]
    with Session(engine) as s:
        devices = []
        for i in range(8):
            device_id, key = new_device_credentials()
            d = Device(device_id=device_id, user_id=user_id_for(f"employee{i}@company.test"),
                       device_key=key, registered_at=NOW - timedelta(days=15),
                       last_seen=NOW - timedelta(minutes=random.choice([0, 1, 1, 2, 30, 600])),
                       extension_version="0.3.0")
            s.add(d)
            devices.append(d)

        def add(dev, **kw):
            ts = NOW - timedelta(days=random.randint(0, 13), minutes=random.randint(0, 1439))
            event = Event(device_id=dev.device_id, user_id=dev.user_id, timestamp=ts,
                          received_at=ts, extension_version="0.3.0", **kw)
            s.add(event)
            s.flush()
            audit.append(s, event)   # keep the hash chain complete

        for _ in range(110):
            dev = random.choice(devices)
            tool = random.choice(popular + UNKNOWN_TOOLS[:1])
            entry = find_tool(tool)
            add(dev, type="visit", ai_tool=tool,
                tool_status=entry["status"] if entry else "unknown", needs_review=entry is None)
        for tool in UNKNOWN_TOOLS:
            add(random.choice(devices), type="visit", ai_tool=tool, tool_status="unknown",
                needs_review=True)
        for _ in range(80):
            dev = random.choice(devices)
            tool = random.choice(popular)
            status = find_tool(tool)["status"]
            cats = pick_categories()
            action = action_for(cats, status)
            add(dev, type="incident", ai_tool=tool, tool_status=status,
                categories=json.dumps(cats),
                sensitivity_score=round(random.uniform(0.3, 0.98), 2), action=action,
                reason_code=random.choice(["business_need", "false_positive", "other"])
                if action == "overridden" else None)
        for dev in random.sample(devices, 4):
            for ext_id, name in random.sample(AI_EXTENSIONS, random.randint(1, 2)):
                s.add(ExtensionSeen(device_id=dev.device_id, ext_id=ext_id, name=name,
                                    last_reported=NOW))
        # ---- v2: gateway, desktop agent, AI agents at the gateway ----
        gw_id, gw_key = new_device_credentials()
        gateway = Device(device_id=gw_id, user_id=user_id_for("gateway@jasmora.local"), device_key=gw_key,
                         registered_at=NOW - timedelta(days=3), last_seen=NOW, extension_version="gateway-0.1")
        s.add(gateway)
        for _ in range(25):
            tool = random.choice(["chatgpt.com", "gemini.google.com", "claude.ai"])
            channel = random.choices(["text", "image"], weights=[60, 40])[0]
            cats = pick_categories()
            add(gateway, type="incident", surface="gateway", channel=channel, ai_tool=tool,
                tool_status="approved", categories=json.dumps(cats),
                sensitivity_score=round(random.uniform(0.4, 0.98), 2),
                action="redacted" if channel == "image" else action_for(cats, "approved"))
        agents = [("OpenAI-python @ 10.20.4.17", "api.openai.com", "gpt-4o-mini", ["PAN", "EMAIL"]),
                  ("langchain @ 10.20.6.40", "api.anthropic.com", "claude-sonnet-4", ["AWS_KEY"]),
                  ("Boto3 @ 10.20.8.11", "bedrock-runtime.ap-south-1.amazonaws.com",
                   "anthropic.claude-3-haiku", ["CREDIT_CARD"]),
                  ("node @ 10.20.2.9", "api.deepseek.com", "deepseek-chat", ["AADHAAR", "PHONE_IN"])]
        for agent, api, model, cats in agents:
            for _ in range(random.randint(4, 12)):
                used = sorted(set(random.sample(cats, random.randint(0, len(cats)))))
                pol = action_for(used, "approved") if used else "allowed"
                add(gateway, type="agent_call", surface="gateway", channel="text", ai_tool=api,
                    agent=agent, model=model, categories=json.dumps(used),
                    action={"warned": "allowed", "overridden": "blocked"}.get(pol, pol))
        desktop = [("chatgpt", "ChatGPT"), ("claude", "Claude"), ("cursor", "Cursor"),
                   ("ollama", "Ollama (local models)"), ("copilot", "Microsoft Copilot (Windows)")]
        mcp = [("claude_desktop_mcp", "mcp_server", "filesystem", "npx"),
               ("claude_desktop_mcp", "mcp_server", "github", "docker"),
               ("cursor_mcp", "mcp_server", "postgres", "uvx"),
               ("ollama", "local_model", "llama3.2:3b", "llama3.2:3b")]
        for dev in devices[:6]:
            for app_id, name in random.sample(desktop, random.randint(1, 3)):
                s.add(DesktopAppSeen(device_id=dev.device_id, app_id=app_id, name=name,
                                     running=random.random() < 0.6, seen_at=NOW))
            for src, kind, name, cmd in random.sample(mcp, random.randint(0, 2)):
                s.add(LocalAgentSeen(device_id=dev.device_id, source=src, kind=kind, name=name,
                                     command=cmd, seen_at=NOW))
        for _ in range(10):
            dev = random.choice(devices[:6])
            app_id = random.choice(["chatgpt", "claude", "cursor"])
            cats = pick_categories()
            add(dev, type="incident", surface="desktop", channel="clipboard", ai_tool=f"desktop:{app_id}",
                tool_status="approved" if app_id != "cursor" else "unapproved",
                categories=json.dumps(cats), sensitivity_score=round(random.uniform(0.4, 0.95), 2),
                action=action_for(cats, "approved"))

        # ---- v2: cloud scan on the fixture inventories ----
        from cloud.scan import run
        for r in run("fixtures"):
            s.add(CloudAgent(id=r.id, cloud=r.cloud, account=r.account, region=r.region, name=r.name,
                             kind=r.kind, identity=r.identity, model=r.model,
                             permissions=r.permissions.model_dump_json(),
                             data_access=json.dumps([d.model_dump() for d in r.data_access]),
                             findings=json.dumps([f.model_dump() for f in r.findings]), owner=r.owner,
                             last_seen=r.last_seen, risk=r.risk, risk_reasons=json.dumps(r.risk_reasons)))
        s.commit()
    print("Seeded 8 devices + gateway, 113 visits, 80 browser incidents, 25 gateway incidents,")
    print("AI agent calls from 4 agents, desktop apps + local agents on 6 devices, 12 cloud AI agents.")


if __name__ == "__main__":
    main()
