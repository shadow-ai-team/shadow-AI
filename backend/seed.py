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
from app.models import Device, Event, ExtensionSeen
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
        s.commit()
    print("Seeded 8 devices, 113 visits, 80 incidents, AI extensions on 4 devices.")


if __name__ == "__main__":
    main()
