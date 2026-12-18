"""v2 (C17): settings that only the admin can change.

What can be changed:
  rules        : for each data type (PAN, AWS_KEY ...) what to do: allow | warn | redact | block
  unapproved_tool_with_any_sensitive : what to do when sensitive data goes to an unapproved tool
  tool_status  : mark an AI tool approved, unapproved or blocked (overrides the catalog)

Who reads them:
  the dashboard (GET /settings, viewer or admin)
  the gateway and the extension (GET /device/policy, signed by the device)

Every change is written into the audit chain, so nobody can quietly loosen the rules.
"""
import json
from datetime import datetime, timezone

from sqlmodel import Session

from app.models import Setting

# Same defaults as contract C4 (extension/config/policy.json)
DEFAULT_POLICY = {
    "rules": {
        "AWS_KEY": "block", "OPENAI_KEY": "block", "GITHUB_TOKEN": "block",
        "GOOGLE_API_KEY": "block", "PRIVATE_KEY": "block", "JWT": "redact",
        "HIGH_ENTROPY_SECRET": "warn",
        "AADHAAR": "redact", "PAN": "redact", "CREDIT_CARD": "redact",
        "BANK_ACCOUNT": "redact", "PASSPORT_IN": "redact", "IFSC": "warn",
        "PHONE_IN": "warn", "EMAIL": "warn",
        "SOURCE_CODE": "warn", "CONFIDENTIAL_MARKER": "warn",
    },
    "unapproved_tool_with_any_sensitive": "block",
    "default": "allow",
    "tool_status": {},
}

KEY = "policy"


def get_policy(session: Session) -> dict:
    row = session.get(Setting, KEY)
    policy = json.loads(json.dumps(DEFAULT_POLICY))      # deep copy
    if row is not None:
        saved = json.loads(row.value)
        policy["rules"].update(saved.get("rules", {}))
        policy["unapproved_tool_with_any_sensitive"] = saved.get(
            "unapproved_tool_with_any_sensitive", policy["unapproved_tool_with_any_sensitive"])
        policy["tool_status"] = saved.get("tool_status", {})
        policy["updated_at"] = row.updated_at.replace(tzinfo=timezone.utc).isoformat() \
            if row.updated_at.tzinfo is None else row.updated_at.isoformat()
    return policy


def save_policy(session: Session, new: dict) -> tuple[dict, list[str]]:
    """Merges the admin's change into the current policy. Returns (policy, changed keys)."""
    old = get_policy(session)
    merged = {
        "rules": {**old["rules"], **new.get("rules", {})},
        "unapproved_tool_with_any_sensitive": new.get(
            "unapproved_tool_with_any_sensitive", old["unapproved_tool_with_any_sensitive"]),
        "tool_status": new.get("tool_status", old["tool_status"]),
    }
    changed = sorted(
        [f"rule:{k}" for k, v in merged["rules"].items() if old["rules"].get(k) != v]
        + (["unapproved_tool_with_any_sensitive"]
           if merged["unapproved_tool_with_any_sensitive"] != old["unapproved_tool_with_any_sensitive"] else [])
        + [f"tool:{d}" for d in set(merged["tool_status"]) | set(old["tool_status"])
           if merged["tool_status"].get(d) != old["tool_status"].get(d)])
    now = datetime.now(timezone.utc)
    row = session.get(Setting, KEY)
    if row is None:
        row = Setting(key=KEY, value="{}", updated_at=now)
    row.value = json.dumps(merged, sort_keys=True)
    row.updated_at = now
    session.add(row)
    return get_policy_from(merged, now), changed


def get_policy_from(merged: dict, now: datetime) -> dict:
    return {**DEFAULT_POLICY, **merged, "default": "allow", "updated_at": now.isoformat()}


def tool_status_override(policy: dict, domain: str):
    """'blocked' / 'approved' / 'unapproved' if the admin set one for this domain (or a parent)."""
    if not domain:
        return None
    parts = domain.lower().split(".")
    for i in range(len(parts) - 1):
        hit = policy["tool_status"].get(".".join(parts[i:]))
        if hit:
            return hit
    return None
