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

INCIDENT_COLUMNS = [
    "id", "timestamp", "user_id", "device_id", "ai_tool", "tool_status",
    "categories", "sensitivity_score", "action", "reason_code",
]


def incidents_frame(records: list[dict]) -> pd.DataFrame:
    """Turn the list from /incidents into a table with two helper columns:
    'time' (a real datetime) and 'day' (just the date, for filtering)."""
    df = pd.DataFrame(records, columns=INCIDENT_COLUMNS) if not records else pd.DataFrame(records)
    for col in INCIDENT_COLUMNS:          # tolerate a missing column
        if col not in df.columns:
            df[col] = None
    df["time"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    df["day"] = df["time"].dt.date
    df["categories_text"] = df["categories"].apply(
        lambda cats: ", ".join(cats) if isinstance(cats, list) else ""
    )
    return df


def apply_filters(df, tools=None, categories=None, actions=None, start=None, end=None):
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
