"""Test helper: sends requests exactly like the extension does (signed)."""
import json
import secrets
from datetime import datetime, timedelta, timezone

from app.security import sign


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def now_iso(offset_seconds: int = 0) -> str:
    return iso(datetime.now(timezone.utc) + timedelta(seconds=offset_seconds))


def incident(**extra) -> dict:
    body = {"type": "incident", "ai_tool": "chatgpt.com", "tool_status": "approved",
            "categories": ["PAN", "AWS_KEY"], "sensitivity_score": 0.87, "action": "redacted",
            "extension_version": "0.3.0", "timestamp": now_iso(), "nonce": secrets.token_hex(16)}
    body.update(extra)
    return body


def signed_post(client, device, path, body, *, key=None, sent_at=None, tamper=False):
    raw = json.dumps(body, separators=(",", ":"))
    sent_at = sent_at or now_iso()
    signature = sign(key or device["device_key"], sent_at, raw.encode())
    if tamper:
        raw = raw.replace("redacted", "allowed")
    return client.post(path, content=raw, headers={
        "Content-Type": "application/json", "X-Device-Id": device["device_id"],
        "X-Sent-At": sent_at, "X-Signature": signature})
