"""Red-team the RUNNING backend (Day 8). Each attack should be rejected.

Usage (backend running on localhost:8000):
    python redteam.py
Writes the results table to ../docs/redteam_backend.md
"""
import json
import secrets
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import os

import httpx
from dotenv import load_dotenv

from app.security import sign

load_dotenv()
VIEWER_TOKEN = os.getenv("VIEWER_TOKEN", "")
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"


def iso(dt):
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


def now(offset=0):
    return iso(datetime.now(timezone.utc) + timedelta(seconds=offset))


def event(**extra):
    body = {"type": "incident", "ai_tool": "chatgpt.com", "tool_status": "approved",
            "categories": ["PAN"], "sensitivity_score": 0.7, "action": "blocked",
            "timestamp": now(), "nonce": secrets.token_hex(16)}
    body.update(extra)
    return body


def post(c, dev, body, *, key=None, sent_at=None, raw_override=None, path="/events"):
    raw = json.dumps(body, separators=(",", ":"))
    sent_at = sent_at or now()
    sig = sign(key or dev["device_key"], sent_at, raw.encode())
    return c.post(path, content=raw_override or raw, headers={
        "Content-Type": "application/json", "X-Device-Id": dev["device_id"],
        "X-Sent-At": sent_at, "X-Signature": sig}).status_code


def main():
    results = []

    def check(name, got, expected):
        ok = got == expected
        results.append((name, expected, got, "PASS" if ok else "FAIL"))

    with httpx.Client(base_url=BASE, timeout=10) as c:
        dev = c.post("/register", json={"email": "redteam@company.test"}).json()
        check("Genuine signed event (control)", post(c, dev, event()), 200)

        body = event()
        raw = json.dumps(body, separators=(",", ":"))
        check("Tamper: change 'blocked' to 'allowed' after signing",
              post(c, dev, body, raw_override=raw.replace("blocked", "allowed")), 401)
        check("Forge: sign with a guessed key", post(c, dev, event(), key="ab" * 32), 401)
        check("Spoof: unknown device id",
              post(c, {"device_id": "dev-00000000", "device_key": dev["device_key"]}, event()), 401)
        check("No signature headers", c.post("/events", json=event()).status_code, 401)
        check("Old message (sent 10 minutes ago)", post(c, dev, event(), sent_at=now(-600)), 401)
        replay = event()
        post(c, dev, replay)
        check("Replay the same message", post(c, dev, replay), 409)
        check("Inject unknown category", post(c, dev, event(categories=["DROP TABLE"])), 422)
        check("Invent an event from next year", post(c, dev, event(timestamp=now(3600 * 24 * 365))), 422)
        check("Oversized: 2 MB extension_version", post(c, dev, event(extension_version="A" * 2_000_000)), 413)
        check("Long field under the size cap (200 chars)", post(c, dev, event(extension_version="A" * 200)), 422)
        check("Smuggle an unknown 'prompt' field", post(c, dev, event(prompt="customer PAN ABCDE1234F")), 422)
        check("ai_tool that is not a domain", post(c, dev, event(ai_tool="<script>alert(1)</script>")), 422)
        check("Too many extensions (201)", post(c, dev, event(type="ext_inventory", extensions=[{"id": f"e{i}", "name": "x"} for i in range(201)])), 422)
        codes = [post(c, dev, event()) for _ in range(70)]
        check("Flood: 70 events in a burst (last one)", codes[-1], 429)
        check("Flood: how many of the 70 got 429 (at least 10)", sum(x == 429 for x in codes) >= 10, True)
        # v2 (C14): console login
        viewer = {"Authorization": f"Bearer {VIEWER_TOKEN}"}
        for path in ["/inventory", "/incidents", "/stats", "/devices", "/audit/verify"]:
            check(f"Read {path} with no token", c.get(path).status_code, 401)
        bad = VIEWER_TOKEN[:-1] + ("x" if VIEWER_TOKEN[-1:] != "x" else "y")
        check("Token with one character changed", c.get("/stats", headers={"Authorization": f"Bearer {bad}"}).status_code, 401)
        # v2: settings, cloud scan, gateway / desktop / agent events
        # (a fresh device: the flood above used up the first device's rate limit)
        dev = c.post("/register", json={"email": "redteam-v2@company.test"}).json()
        admin_only = {"rules": {"PAN": "allow"}}
        check("Viewer tries to loosen settings (PAN -> allow)", c.put("/settings", json=admin_only, headers=viewer).status_code, 403)
        check("No token tries to change settings", c.put("/settings", json=admin_only).status_code, 401)
        check("Viewer tries to run a cloud scan", c.post("/cloud/scan", json={}, headers=viewer).status_code, 403)
        check("Settings with a made-up data type", c.put("/settings", json={"rules": {"EVIL": "allow"}},
              headers={"Authorization": f"Bearer {os.getenv('ADMIN_TOKEN', '')}"}).status_code, 422)
        check("Desktop incident smuggling prompt text", post(c, dev, event(surface="desktop", ai_tool="desktop:chatgpt", text="PAN ABCDE1234F")), 422)
        check("Local agent inventory with env vars (API keys)", post(c, dev, event(type="agent_inventory", surface="desktop", agents=[{"source": "cursor_mcp", "kind": "mcp_server", "name": "db", "command": "npx", "env": {"KEY": "x"}}])), 422)
        check("Local agent command with arguments", post(c, dev, event(type="agent_inventory", surface="desktop", agents=[{"source": "cursor_mcp", "kind": "mcp_server", "name": "db", "command": "npx -y secret"}])), 422)
        check("51 desktop apps", post(c, dev, event(type="app_inventory", surface="desktop", apps=[{"id": "chatgpt", "name": "x"}] * 51)), 422)
        check("Desktop app not in the catalog", post(c, dev, event(surface="desktop", ai_tool="desktop:evil-app")), 422)
        check("Agent name with injection characters", post(c, dev, event(type="agent_call", surface="gateway", ai_tool="api.openai.com", agent="x; DROP TABLE events", action="allowed")), 422)
        check("Audit chain still intact after attacks", c.get("/audit/verify", headers=viewer).json().get("ok"), True)

    lines = ["# Backend red-team results", "",
             f"Run: {now()} against {BASE}", "",
             "| Attack | Expected | Got | Result |", "| --- | --- | --- | --- |"]
    lines += [f"| {n} | {e} | {g} | {r} |" for n, e, g, r in results]
    passed = sum(r == "PASS" for *_, r in results)
    lines += ["", f"**{passed}/{len(results)} attacks handled as expected.**", ""]
    out = Path(__file__).resolve().parents[1] / "docs" / "redteam_backend.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
