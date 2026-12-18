"""What to do with what was found (same rules as contract C4, settings from C17).

Severity: allow < warn < redact < block. The final action is the most severe.
At the gateway nobody sees a pop-up, so "warn" means: let it through and log it.
"""
import json
from pathlib import Path

SEVERITY = {"allow": 0, "warn": 1, "redact": 2, "block": 3}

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

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "ai_catalog.json"


def load_catalog(path=CATALOG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return {e["domain"]: e for e in json.load(f)}


def parent_lookup(table: dict, host: str):
    parts = host.lower().strip(".").split(".")
    for i in range(len(parts) - 1):
        hit = table.get(".".join(parts[i:]))
        if hit is not None:
            return hit
    return None


def tool_status(host: str, catalog: dict, policy: dict) -> str:
    """approved | unapproved | blocked | unknown. The admin's setting wins over the catalog."""
    override = parent_lookup(policy.get("tool_status", {}), host)
    if override:
        return override
    entry = parent_lookup(catalog, host)
    return entry["status"] if entry else "unknown"


def decide(categories, status: str, policy: dict) -> str:
    """Returns allow | warn | redact | block."""
    if status == "blocked":
        return "block"
    action = "allow"
    for c in categories:
        a = policy["rules"].get(c, policy.get("default", "allow"))
        if SEVERITY[a] > SEVERITY[action]:
            action = a
    if categories and status in ("unapproved", "unknown"):
        a = policy.get("unapproved_tool_with_any_sensitive", "block")
        if SEVERITY[a] > SEVERITY[action]:
            action = a
    return action


def hidden_categories(categories, policy: dict) -> set:
    """Categories whose values must be removed (rule says redact or block)."""
    return {c for c in categories if SEVERITY[policy["rules"].get(c, "allow")] >= SEVERITY["redact"]}


REPORTED = {"allow": "allowed", "warn": "allowed", "redact": "redacted", "block": "blocked"}
