"""Loads data/ai_catalog.json (contract C5) and matches domains to it."""
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "ai_catalog.json"


@lru_cache
def load_catalog() -> list[dict]:
    path = Path(os.getenv("CATALOG_PATH", DEFAULT_PATH))
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def find_tool(domain: Optional[str]) -> Optional[dict]:
    """Exact match first, then parent domains: 'chat.mistral.ai' -> 'mistral.ai'."""
    if not domain:
        return None
    domain = domain.lower().strip(".")
    by_domain = {entry["domain"]: entry for entry in load_catalog()}
    parts = domain.split(".")
    for i in range(len(parts) - 1):
        candidate = ".".join(parts[i:])
        if candidate in by_domain:
            return by_domain[candidate]
    return None


# ---------- Day 7: vendor risk score ----------
# Simple, explainable rule (documented in docs/risk_score.md):
#   start at 1
#   training:   yes +2  | opt-out +1 | unknown +1 | no +0
#   retention:  long +1 | unknown +1 | short +0      (retention_class in the catalog)
#   status:     unapproved or not in catalog +1
#   capped at 5
TRAINING_POINTS = {"yes": 2, "opt-out": 1, "unknown": 1, "no": 0}
TRAINING_REASON = {"yes": "trains on your data with no opt-out",
                   "opt-out": "trains on your data unless switched off",
                   "unknown": "training policy unknown"}
RETENTION_POINTS = {"long": 1, "unknown": 1, "short": 0}
RETENTION_REASON = {"long": "keeps data more than 30 days or until deleted",
                    "unknown": "retention period unknown"}


def risk_for(entry: Optional[dict]) -> tuple[int, list[str]]:
    """Returns (score 1-5, reasons). A tool not in the catalog is treated as
    unknown training, unknown retention and not approved -> 4."""
    if entry is None:
        return 4, ["not in our catalog (unknown tool)", TRAINING_REASON["unknown"],
                   RETENTION_REASON["unknown"]]
    score, reasons = 1, []
    training = entry.get("trains_on_data", "unknown")
    retention = entry.get("retention_class", "unknown")
    score += TRAINING_POINTS.get(training, 1)
    if training in TRAINING_REASON:
        reasons.append(TRAINING_REASON[training])
    score += RETENTION_POINTS.get(retention, 1)
    if retention in RETENTION_REASON:
        reasons.append(RETENTION_REASON[retention])
    if entry.get("status") != "approved":
        score += 1
        reasons.append("not approved by the company")
    return min(score, 5), reasons
