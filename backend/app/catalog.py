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
