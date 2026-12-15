"""Shadow AI admin dashboard (Manishka, role C).

Run from the repo root:   streamlit run dashboard/app.py

Data comes from one function, load(). The sidebar checkbox 'Use mock data'
decides where it reads from:
  ticked   -> the JSON files in dashboard/mock/ (shaped exactly like contract C8)
  unticked -> Jhanavi's API (default http://localhost:8000); if a call fails the
              page says so and falls back to the mock file.

By design the dashboard never shows prompt text: the backend never receives it.
"""
import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from theme import ACTION_COLORS, apply_theme, apply_extra, brand, hero
from helpers import (
    all_categories, apply_filters, category_counts, incidents_frame,
    parse_mapping, per_day_by_action, report_markdown, report_summary, tool_counts,
)

MOCK_DIR = Path(__file__).resolve().parent / "mock"
MAPPING_FILE = Path(__file__).resolve().parent.parent / "docs" / "compliance_mapping.md"
# In Docker, docker-compose sets API_BASE=http://backend:8000. Then the dashboard
# starts in live mode; on a laptop (no API_BASE) it starts on mock data.
DEFAULT_API = os.getenv("API_BASE", "http://localhost:8000")
START_WITH_MOCK = "API_BASE" not in os.environ

st.set_page_config(page_title="Shadow AI Dashboard", layout="wide")
apply_theme()
apply_extra()


# ---------- small helpers -------------------------------------------------

def _stretch() -> dict:
    """Streamlit renamed use_container_width=True to width='stretch' (1.50+)."""
    try:
        major, minor = (int(x) for x in st.__version__.split(".")[:2])
    except ValueError:
        return {"use_container_width": True}
    return {"width": "stretch"} if (major, minor) >= (1, 50) else {"use_container_width": True}


PILL = {"redacted": "#FF3EB5", "blocked": "#FF5C8A", "warned": "#FF9FD6",
        "allowed": "#FFD6EE", "overridden": "#E07BC0"}


def _pill(v):
    return f"background-color:{PILL[v]}; color:#000000; font-weight:600" if v in PILL else ""


def show_table(df: pd.DataFrame):
    cfg = {}
    if "risk" in df.columns:
        cfg["risk"] = st.column_config.ProgressColumn("risk (1-5)", min_value=0, max_value=5, format="%d")
    sty = df.style.map(_pill, subset=["action"]).format({"sensitivity_score": "{:.2f}"}) if "action" in df.columns else df
    st.dataframe(sty, hide_index=True, column_config=cfg, **_stretch())


def show_chart(fig):
    st.plotly_chart(fig, **_stretch())


def load(name: str, params: dict | None = None):
    """Return the parsed JSON for a C8 endpoint: inventory, incidents, stats, devices."""
    if not st.session_state.get("use_mock", True):
        base = st.session_state.get("api_base", DEFAULT_API).rstrip("/")
        try:
            resp = requests.get(f"{base}/{name}", params=params, timeout=5)
            resp.raise_for_status()
            return resp.json()
        except Exception as err:  # any network or format problem
            st.warning(f"Could not read {base}/{name} ({type(err).__name__}). "
                       "Showing mock data for this part instead.")
    with open(MOCK_DIR / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


ACTION_MEANING = {
    "allowed": "The prompt was clean, so it was sent as it was.",
    "warned": "The employee saw a warning and chose what to do.",
    "redacted": "The sensitive parts were replaced before the prompt was sent.",
    "blocked": "The prompt was stopped and never sent.",
    "overridden": "The employee sent it anyway and gave a reason code.",
}


def load_incidents() -> pd.DataFrame:
    return incidents_frame(load("incidents", {"limit": 200}))


def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Draw the filter widgets in the sidebar and return the filtered table."""
    st.sidebar.subheader("Filters")
    if df.empty:
        st.sidebar.caption("No incidents to filter yet.")
        return df
    tools = st.sidebar.multiselect("AI tool", sorted(df["ai_tool"].dropna().unique()))
    cats = st.sidebar.multiselect("Category", all_categories(df))
    actions = st.sidebar.multiselect("Action", sorted(df["action"].dropna().unique()))
    first, last = df["day"].min(), df["day"].max()
    picked = st.sidebar.date_input("Date range", value=(first, last),
                                   min_value=first, max_value=last)
    start, end = first, last
    if isinstance(picked, (tuple, list)):
        if len(picked) == 2:
            start, end = picked
        elif len(picked) == 1:          # user has clicked only the first date so far
            start = end = picked[0]
    else:
        start = end = picked
    return apply_filters(df, tools=tools, categories=cats, actions=actions,
                         start=start, end=end)


# ---------- pages ---------------------------------------------------------

def page_inventory():
    hero('Discovery', 'AI tool inventory', 'Every AI tool seen on company browsers, approved or not, with a risk score from 1 (safe) to 5 (risky).')
    df = pd.DataFrame(load("inventory"))
    c1, c2, c3 = st.columns(3)
    c1.metric("Tools seen", len(df))
    c2.metric("Unapproved", int((df["status"] == "unapproved").sum()))
    c3.metric("Need review", int(df["needs_review"].sum()))
    show_table(df[["name", "ai_tool", "vendor", "status", "risk", "visits", "users",
                   "incidents", "needs_review", "last_seen"]])


def page_incidents():
    hero('Data leakage prevention', 'Incidents', "Facts only: which tool, which kind of data, what happened. The prompt text never leaves the employee's browser.")
    everything = load_incidents()
    df = sidebar_filters(everything)
    nb = int((df["action"] == "blocked").sum())
    nr = int((df["action"] == "redacted").sum())
    st.markdown(f'<div class="banner"><b>{nb} prompts blocked</b> and <b>{nr} redacted</b> in this view. '
                'No prompt text is stored anywhere.</div>', unsafe_allow_html=True)
    st.write(f"Showing **{len(df)}** of {len(everything)} incidents.")
    if df.empty:
        st.info("No incidents match the filters.")
        return

    table = df[["id", "timestamp", "ai_tool", "tool_status", "categories_text",
                "sensitivity_score", "action", "reason_code", "user_id", "device_id"]]
    table = table.rename(columns={"categories_text": "categories"})
    show_table(table)
    st.download_button("Download these incidents (CSV)", table.to_csv(index=False),
                       file_name="incidents.csv", mime="text/csv")

    st.subheader("Incident detail")
    newest_first = df.sort_values("time", ascending=False)
    label = {row.id: f"#{row.id} · {row.timestamp[:16].replace('T', ' ')} · "
                     f"{row.ai_tool} · {row.action}"
             for row in newest_first.itertuples()}
    chosen = st.selectbox("Choose an incident", list(newest_first["id"]),
                          format_func=lambda i: label[i])
    inc = newest_first[newest_first["id"] == chosen].iloc[0]

    a, b, c, d = st.columns(4)
    a.metric("AI tool", inc["ai_tool"])
    b.metric("Tool status", inc["tool_status"])
    c.metric("Action", inc["action"])
    d.metric("Sensitivity score", f"{inc['sensitivity_score']:.2f}")
    st.progress(min(max(float(inc["sensitivity_score"]), 0.0), 1.0))
    st.write("**Categories found:** " + (", ".join(f"`{c}`" for c in inc["categories"]) or "none"))
    st.write(f"**What the action means:** {ACTION_MEANING.get(inc['action'], '-')}")
    if pd.notna(inc["reason_code"]) and inc["reason_code"]:
        st.write(f"**Override reason:** `{inc['reason_code']}` (a code only; free text is never sent)")
    st.write(f"**Time:** {inc['timestamp']}  \n**User (keyed ID):** `{inc['user_id']}`  \n"
             f"**Device:** `{inc['device_id']}`")
    st.caption("There is no prompt text here. The backend never receives it.")


def page_trends():
    hero('Over time', 'Trends', 'What is being caught, where, and how sensitive it was.')
    stats = load("stats")
    everything = load_incidents()
    df = sidebar_filters(everything)
    c1, c2 = st.columns(2)
    c1.metric("Total incidents (all time, from /stats)", stats["total_incidents"])
    c2.metric("Incidents in the current filter", len(df))
    st.caption("The charts below use the latest 200 incidents and follow the sidebar filters.")
    if df.empty:
        st.info("No incidents match the filters.")
        return

    daily = per_day_by_action(df)
    show_chart(px.bar(daily, x="day", y="incidents", color="action",
                      color_discrete_map=ACTION_COLORS,
                      title="Incidents per day, by action"))
    left, right = st.columns(2)
    cats = category_counts(df).sort_values("count")
    left.plotly_chart(px.bar(cats, x="count", y="category", orientation="h",
                             title="Incidents by category"), **_stretch())
    tools = tool_counts(df).sort_values("incidents")
    right.plotly_chart(px.bar(tools, x="incidents", y="ai_tool", orientation="h",
                              title="Incidents by AI tool"), **_stretch())

    hist = px.histogram(df, x="sensitivity_score", nbins=10, range_x=[0, 1],
                        title="How sensitive were the prompts? (score histogram)",
                        labels={"sensitivity_score": "Sensitivity score (0 to 1)"})
    hist.update_layout(bargap=0.05, yaxis_title="Incidents")
    show_chart(hist)


def page_devices():
    hero('Coverage', 'Devices', 'Which laptops report in. Silent for more than 3 minutes means possibly disabled.')
    df = pd.DataFrame(load("devices"))
    c1, c2 = st.columns(2)
    c1.metric("Online", int((df["status"] == "online").sum()))
    c2.metric("Possibly disabled", int((df["status"] == "possibly_disabled").sum()))
    st.caption("A device is 'possibly_disabled' when it has been silent for more than 3 minutes.")
    show_table(df)


def page_compliance():
    hero('Evidence', 'Compliance report', "Each control mapped to OWASP LLM02, NIST AI 600-1 and India's DPDP Act. Not legal advice.")
    everything = load_incidents()
    if everything.empty:
        start = end = None
        st.info("No incidents yet, so the summary below is empty.")
    else:
        first, last = everything["day"].min(), everything["day"].max()
        picked = st.date_input("Report period", value=(first, last),
                               min_value=first, max_value=last, key="report_range")
        if isinstance(picked, (tuple, list)):
            start, end = (picked[0], picked[1]) if len(picked) == 2 else (picked[0], picked[0])
        else:
            start = end = picked
    df = apply_filters(everything, start=start, end=end)
    summary = report_summary(df)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Incidents", summary["total"])
    c2.metric("Users involved", summary["users"])
    c3.metric("Devices", summary["devices"])
    c4.metric("On unapproved tools", summary["unapproved_tool_incidents"])
    left, right = st.columns(2)
    left.subheader("By action")
    left.write(summary["by_action"] or "none")
    right.subheader("Top categories")
    right.write(dict(summary["top_categories"]) or "none")

    st.subheader("Control mapping")
    if not MAPPING_FILE.exists():
        st.warning(f"Mapping file not found: {MAPPING_FILE}. Merge docs/compliance_mapping.md first.")
        return
    mapping = parse_mapping(MAPPING_FILE.read_text(encoding="utf-8"))
    show_table(mapping)

    label = f"{start}_to_{end}"
    d1, d2 = st.columns(2)
    d1.download_button("Download report (Markdown)", report_markdown(summary, mapping, start, end),
                       file_name=f"compliance_report_{label}.md", mime="text/markdown")
    d2.download_button("Download mapping (CSV)", mapping.to_csv(index=False),
                       file_name="compliance_mapping.csv", mime="text/csv")


PAGES = {
    "Inventory": page_inventory,
    "Incidents": page_incidents,
    "Trends": page_trends,
    "Devices": page_devices,
    "Compliance report": page_compliance,
}

brand()
st.sidebar.checkbox("Use mock data", value=START_WITH_MOCK, key="use_mock",
                    help="Tick for offline work. Untick to read Jhanavi's live API.")
if not st.session_state["use_mock"]:
    st.sidebar.text_input("API address", value=DEFAULT_API, key="api_base")
choice = st.sidebar.radio("Page", list(PAGES))
PAGES[choice]()