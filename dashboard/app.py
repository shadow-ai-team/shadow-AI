"""Shadow AI admin dashboard (Manishka, role C). Day 1 skeleton.

Run from the repo root:   streamlit run dashboard/app.py

Every page reads data through load(), which today reads the mock JSON files in
dashboard/mock/. They are shaped EXACTLY like the C8 API responses, so on Day 3
only load() changes (it will call http://localhost:8000 with requests).

By design the dashboard never shows prompt text: the backend never receives it.
"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

MOCK_DIR = Path(__file__).resolve().parent / "mock"
API_BASE = "http://localhost:8000"  # used from Day 3

st.set_page_config(page_title="Shadow AI Dashboard", layout="wide")


def load(name: str):
    """Return the parsed JSON for a C8 endpoint: inventory, incidents, stats, devices.

    Day 3: add a sidebar toggle 'Use mock data'. When it is off, do
        requests.get(f"{API_BASE}/{name}", timeout=5).json()
    and fall back to the mock file if the call fails.
    """
    with open(MOCK_DIR / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


def page_inventory():
    st.header("AI tool inventory")
    df = pd.DataFrame(load("inventory"))
    c1, c2, c3 = st.columns(3)
    c1.metric("Tools seen", len(df))
    c2.metric("Unapproved", int((df["status"] == "unapproved").sum()))
    c3.metric("Need review", int(df["needs_review"].sum()))
    st.dataframe(
        df[["name", "ai_tool", "vendor", "status", "risk", "visits", "users",
            "incidents", "needs_review", "last_seen"]],
        use_container_width=True, hide_index=True,
    )


def page_incidents():
    st.header("Incidents")
    st.caption("Metadata only. The prompt text never leaves the employee's browser.")
    df = pd.DataFrame(load("incidents"))
    df["categories"] = df["categories"].apply(lambda cats: ", ".join(cats))
    st.dataframe(
        df[["timestamp", "ai_tool", "tool_status", "categories", "sensitivity_score",
            "action", "reason_code", "user_id", "device_id"]],
        use_container_width=True, hide_index=True,
    )


def page_trends():
    st.header("Trends")
    stats = load("stats")
    st.metric("Total incidents", stats["total_incidents"])
    left, right = st.columns(2)
    by_day = pd.DataFrame(stats["by_day"])
    left.plotly_chart(px.line(by_day, x="day", y="incidents", markers=True,
                              title="Incidents per day"), use_container_width=True)
    by_action = pd.DataFrame(list(stats["by_action"].items()), columns=["action", "count"])
    right.plotly_chart(px.bar(by_action, x="action", y="count", title="Incidents by action"),
                       use_container_width=True)
    by_cat = pd.DataFrame(list(stats["by_category"].items()), columns=["category", "count"])
    st.plotly_chart(px.bar(by_cat.sort_values("count"), x="count", y="category",
                           orientation="h", title="Incidents by category"),
                    use_container_width=True)


def page_devices():
    st.header("Devices")
    df = pd.DataFrame(load("devices"))
    st.caption("A device is 'possibly_disabled' when it has been silent for more than 3 minutes.")
    st.dataframe(df, use_container_width=True, hide_index=True)


PAGES = {
    "Inventory": page_inventory,
    "Incidents": page_incidents,
    "Trends": page_trends,
    "Devices": page_devices,
}

st.sidebar.title("Shadow AI")
choice = st.sidebar.radio("Page", list(PAGES))
PAGES[choice]()
