"""Small data helpers for the dashboard (Manishka, role C).

There is NO Streamlit code in this file on purpose: plain functions that take
and return pandas tables are easy to test (see test_helpers.py).

An incident record follows contract C8 (GET /incidents):
    {id, timestamp, user_id, device_id, ai_tool, tool_status, categories,
     sensitivity_score, action, reason_code}
It never contains prompt text, because the backend never receives it.
"""
from __future__ import annotations

import pandas as pd
from datetime import timedelta, timezone

# The backend stores and sends every time in UTC (the "Z" in 2026-12-08T08:17:00Z).
# The dashboard only changes how times are SHOWN: Indian Standard Time, UTC+05:30
# (India has no daylight saving, so a fixed offset is always correct).
IST = timezone(timedelta(hours=5, minutes=30), "IST")


def to_ist(values) -> pd.Series:
    """UTC timestamps (text or datetimes) -> timezone-aware datetimes in IST."""
    return pd.Series(pd.to_datetime(values, utc=True, errors="coerce")).dt.tz_convert(IST)


def ist_text(values) -> pd.Series:
    """UTC timestamps -> text like '2026-12-08 13:47 IST' (empty if missing)."""
    return to_ist(values).dt.strftime("%Y-%m-%d %H:%M IST").fillna("")


INCIDENT_COLUMNS = [
    "id", "timestamp", "user_id", "device_id", "ai_tool", "tool_status",
    "categories", "sensitivity_score", "action", "reason_code", "surface", "channel",
]

SURFACES = ["browser", "gateway", "desktop"]   # C16: where it was caught
CHANNELS = ["text", "image", "clipboard"]      # C16: how the data got there


def short_id(value, keep: int = 6) -> str:
    """'u-8c1e4b...' (32 hex) -> 'u-8c1e4b…'. Users are never shown in full."""
    if not isinstance(value, str) or not value:
        return ""
    return value if len(value) <= keep + 2 else value[: keep] + "…"


def incidents_frame(records: list[dict]) -> pd.DataFrame:
    """Turn the list from /incidents into a table with two helper columns:
    'time' (a real datetime in IST), 'time_ist' (text for display) and 'day' (the IST date, for filtering)."""
    df = pd.DataFrame(records, columns=INCIDENT_COLUMNS) if not records else pd.DataFrame(records)
    for col in INCIDENT_COLUMNS:          # tolerate a missing column
        if col not in df.columns:
            df[col] = None
    df["surface"] = df["surface"].fillna("browser")          # old records = browser (C16)
    df["channel"] = df["channel"].fillna("")
    df["user_short"] = df["user_id"].apply(short_id)
    df["time"] = to_ist(df["timestamp"])      # shown in IST; the stored value stays UTC
    df["time_ist"] = ist_text(df["timestamp"])
    df["day"] = df["time"].dt.date            # the IST calendar day, so late-night IST
                                              # incidents are not filed under the day before
    df["categories_text"] = df["categories"].apply(
        lambda cats: ", ".join(cats) if isinstance(cats, list) else ""
    )
    return df


def apply_filters(df, tools=None, categories=None, actions=None, start=None, end=None,
                  surfaces=None, channels=None):
    """Keep only the rows that match every filter that is set.

    An empty or None filter means 'no filter'. For categories, a row stays if it
    has AT LEAST ONE of the chosen categories. start and end are datetime.date
    values and both are inclusive.
    """
    out = df
    if tools:
        out = out[out["ai_tool"].isin(tools)]
    if actions:
        out = out[out["action"].isin(actions)]
    if surfaces:
        out = out[out["surface"].isin(surfaces)]
    if channels:
        out = out[out["channel"].isin(channels)]
    if categories:
        wanted = set(categories)
        out = out[out["categories"].apply(lambda c: bool(wanted & set(c or [])))]
    if start is not None:
        out = out[out["day"] >= start]
    if end is not None:
        out = out[out["day"] <= end]
    return out.copy()


def all_categories(df) -> list[str]:
    """Sorted list of every category that appears in the table."""
    found = set()
    for cats in df["categories"]:
        found.update(cats or [])
    return sorted(found)


def category_counts(df) -> pd.DataFrame:
    """How many incidents mention each category (one incident can count for several)."""
    rows = [c for cats in df["categories"] for c in (cats or [])]
    counts = pd.Series(rows, dtype="object").value_counts()
    return counts.rename_axis("category").reset_index(name="count")


def tool_counts(df) -> pd.DataFrame:
    """Incidents per AI tool, biggest first."""
    counts = df["ai_tool"].value_counts()
    return counts.rename_axis("ai_tool").reset_index(name="incidents")


def per_day_by_action(df) -> pd.DataFrame:
    """Incidents per day, split by action (for a stacked bar chart)."""
    if df.empty:
        return pd.DataFrame(columns=["day", "action", "incidents"])
    return (
        df.groupby(["day", "action"]).size().reset_index(name="incidents").sort_values("day")
    )


# ---------- Day 6: compliance report ---------------------------------------

MAPPING_COLUMNS = ["#", "Feature", "LLM02", "NIST", "DPDP", "Evidence"]


def parse_mapping(markdown_text: str) -> pd.DataFrame:
    """Read the feature table out of docs/compliance_mapping.md.

    A feature row looks like:  | 7 | **Policy engine** ... | ... | ... | ... | `path` |
    Only lines whose first cell is a number are used, so headings and the other
    tables in the file are skipped. The doc stays the single source of truth.
    """
    rows = []
    for line in markdown_text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) == len(MAPPING_COLUMNS) and cells[0].isdigit():
            cells = [c.replace("**", "") for c in cells]
            rows.append(cells)
    return pd.DataFrame(rows, columns=MAPPING_COLUMNS)


def report_summary(df) -> dict:
    """Headline numbers for one set of incidents (already cut to a date range)."""
    if df.empty:
        return {"total": 0, "by_action": {}, "top_categories": [], "top_tools": [],
                "users": 0, "devices": 0, "unapproved_tool_incidents": 0}
    return {
        "total": int(len(df)),
        "by_action": {k: int(v) for k, v in df["action"].value_counts().items()},
        "top_categories": [(r.category, int(r.count)) for r in category_counts(df).head(5).itertuples()],
        "top_tools": [(r.ai_tool, int(r.incidents)) for r in tool_counts(df).head(5).itertuples()],
        "users": int(df["user_id"].nunique()),
        "devices": int(df["device_id"].nunique()),
        "unapproved_tool_incidents": int((df["tool_status"] != "approved").sum()),
    }


def report_markdown(summary: dict, mapping: pd.DataFrame, start, end) -> str:
    """A downloadable report: the numbers for the date range, then the mapping table."""
    def pairs(items):
        return "\n".join(f"- {name}: {n}" for name, n in items) or "- none"
    actions = "\n".join(f"- {k}: {v}" for k, v in summary["by_action"].items()) or "- none"
    lines = [
        "# Shadow AI compliance report",
        "",
        f"Period: {start} to {end}",
        "",
        "Metadata only. Prompt text is never sent to or stored by the backend.",
        "Not legal advice; see docs/compliance_mapping.md for limits.",
        "",
        "## Summary",
        "",
        f"- Incidents: {summary['total']}",
        f"- Users involved (keyed IDs): {summary['users']}",
        f"- Devices: {summary['devices']}",
        f"- Incidents on tools that are not approved: {summary['unapproved_tool_incidents']}",
        "",
        "### By action", "", actions, "",
        "### Top categories", "", pairs(summary["top_categories"]), "",
        "### Top AI tools", "", pairs(summary["top_tools"]), "",
        "## Control mapping", "",
        "| " + " | ".join(MAPPING_COLUMNS) + " |",
        "| " + " | ".join("---" for _ in MAPPING_COLUMNS) + " |",
    ]
    for row in mapping.itertuples(index=False):
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines) + "\n"


# ---------- v2.1: Jasmora console pages ------------------------------------

def agents_frame(records: list[dict]) -> pd.DataFrame:
    """GET /agents (cloud AI agents) -> table. Adds 'sensitive_data' = how many sensitive stores it can reach."""
    df = pd.DataFrame(records)
    if df.empty:
        return pd.DataFrame(columns=["id", "name", "cloud", "kind", "model", "risk", "sensitive_data"])
    df["sensitive_data"] = df["data_access"].apply(lambda d: sum(1 for x in (d or []) if x.get("sensitive")))
    return df


def filter_agents(df: pd.DataFrame, clouds=None, min_risk: int = 0) -> pd.DataFrame:
    out = df
    if clouds:
        out = out[out["cloud"].isin(clouds)]
    return out[out["risk"] >= min_risk].sort_values("risk", ascending=False)


def settings_rows(settings: dict) -> pd.DataFrame:
    """One row per data type (brief 6.2)."""
    rules = settings.get("rules", {})
    return pd.DataFrame({"data type": list(rules), "action": list(rules.values())})


def tool_rows(catalog: list[dict], inventory: list[dict], overrides: dict) -> pd.DataFrame:
    """AI tools for the Settings table: catalog + anything seen in /inventory, with the admin's
    override on top. 'status' is what is in force now."""
    rows = {c["domain"]: {"domain": c["domain"], "name": c.get("name", c["domain"]),
                          "status": c.get("status", "unapproved")} for c in catalog}
    for i in inventory:
        rows.setdefault(i["ai_tool"], {"domain": i["ai_tool"], "name": i.get("name", i["ai_tool"]),
                                       "status": i.get("status", "unapproved")})
    for d, st_ in (overrides or {}).items():
        rows.setdefault(d, {"domain": d, "name": d, "status": st_})["status"] = st_
    out = pd.DataFrame(list(rows.values()))
    return out.sort_values("domain").reset_index(drop=True) if not out.empty else out
