"""Jasmora console (Manishka, role C).

Run from the repo root:   streamlit run dashboard/app.py

Data comes from one function, load(). The sidebar checkbox 'Use mock data'
decides where it reads from:
  ticked   -> the JSON files in dashboard/mock/ (shaped exactly like contract C8)
  unticked -> Jhanavi's API (default http://localhost:8000); if a call fails the
              page says so and falls back to the mock file.

Login (v2.1): every call carries "Authorization: Bearer <console token>". The token
is typed once on the login screen, kept only in st.session_state, and never printed.
In Docker the token comes from CONSOLE_TOKEN and the login screen is skipped.

By design the dashboard never shows prompt text: the backend never receives it.
"""
import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st

import api
from theme import ACTION_COLORS, apply_theme, apply_extra, brand, hero, chips, risk_badge
from helpers import (
    CHANNELS, SURFACES, agents_frame, all_categories, apply_filters, category_counts,
    filter_agents, incidents_frame, ist_text, parse_mapping, per_day_by_action,
    report_markdown, report_summary, settings_rows, tool_counts, tool_rows,
)

MOCK_DIR = Path(__file__).resolve().parent / "mock"
MAPPING_FILE = Path(__file__).resolve().parent.parent / "docs" / "compliance_mapping.md"
# In Docker, docker-compose sets API_BASE=http://backend:8000. Then the dashboard
# starts in live mode; on a laptop (no API_BASE) it starts on mock data.
DEFAULT_API = os.getenv("API_BASE", "http://localhost:8000")
START_WITH_MOCK = "API_BASE" not in os.environ

st.set_page_config(page_title="Jasmora console", layout="wide")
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


def _mock_file(name: str):
    """'settings/history' -> settings_history.json ; 'agents/<id>' is cut out of agents.json."""
    if name.startswith("agents/"):
        wanted = name.split("/", 1)[1]
        for rec in _read_mock("agents"):
            if rec["id"] == wanted:
                return rec
        return {}
    return _read_mock(name.replace("/", "_"))


def _read_mock(stem: str):
    with open(MOCK_DIR / f"{stem}.json", encoding="utf-8") as f:
        return json.load(f)


def using_mock() -> bool:
    return bool(st.session_state.get("use_mock", True))


def base_url() -> str:
    return st.session_state.get("api_base", DEFAULT_API).rstrip("/")


def role() -> str:
    """'admin' or 'viewer'. In mock mode the sidebar 'Demo role' picker decides."""
    if using_mock():
        return st.session_state.get("demo_role", "admin")
    return st.session_state.get("role", "viewer")


def is_admin() -> bool:
    return role() == "admin"


def sign_out():
    for k in ("token", "role"):
        st.session_state.pop(k, None)


def load(name: str, params: dict | None = None):
    """Return the parsed JSON for an API endpoint (e.g. 'incidents', 'settings/history').
    Live mode sends the console token; a 401 sends the person back to the login screen."""
    if using_mock():
        return _mock_file(name)
    try:
        return api.get(base_url(), name, st.session_state.get("token"), params)
    except api.Unauthorized:
        sign_out()
        st.rerun()
    except Exception as err:  # any network or format problem
        st.warning(f"Could not read {base_url()}/{name} ({type(err).__name__}). "
                   "Showing mock data for this part instead.")
    return _mock_file(name)


def login_screen():
    """One password box. Called before any page when live mode has no token yet."""
    hero("Welcome", "Sign in to Jasmora", "Use the console token from your administrator. "
         "Admins can change rules; viewers can only look.")
    with st.form("login"):
        token = st.text_input("Console token", type="password")
        go = st.form_submit_button("Sign in")
    if go:
        try:
            who = api.whoami(base_url(), token.strip())
        except Exception as err:
            st.error(f"Cannot reach the API at {base_url()} ({type(err).__name__}).")
            st.stop()
        if who is None:
            st.error("Wrong token")
        else:
            st.session_state["token"], st.session_state["role"] = token.strip(), who
            st.rerun()
    st.stop()


def ensure_login():
    """Live mode only. Docker: CONSOLE_TOKEN in the environment skips the login box."""
    if using_mock() or st.session_state.get("token"):
        return
    env_token = os.getenv("CONSOLE_TOKEN", "").strip()
    if env_token:
        try:
            who = api.whoami(base_url(), env_token)
        except Exception:
            who = None
        if who:
            st.session_state["token"], st.session_state["role"] = env_token, who
            st.session_state["from_env"] = True
            return
    login_screen()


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
    where = st.sidebar.multiselect("Where (surface)", SURFACES)
    how = st.sidebar.multiselect("How (channel)", CHANNELS)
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
                         start=start, end=end, surfaces=where, channels=how)


# ---------- pages ---------------------------------------------------------

def page_inventory():
    hero('Discovery', 'AI tool inventory', 'Every AI tool seen on company browsers, approved or not, with a risk score from 1 (safe) to 5 (risky).')
    df = pd.DataFrame(load("inventory"))
    c1, c2, c3 = st.columns(3)
    c1.metric("Tools seen", len(df))
    c2.metric("Unapproved", int((df["status"] == "unapproved").sum()))
    c3.metric("Need review", int(df["needs_review"].sum()))
    df["last_seen"] = ist_text(df["last_seen"])
    df = df.rename(columns={"last_seen": "last seen (IST)"})
    show_table(df[["name", "ai_tool", "vendor", "status", "risk", "visits", "users",
                   "incidents", "needs_review", "last seen (IST)"]])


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

    table = df[["id", "time_ist", "surface", "channel", "ai_tool", "tool_status", "categories_text",
                "sensitivity_score", "action", "reason_code", "user_short", "device_id"]]
    table = table.rename(columns={"categories_text": "categories", "time_ist": "time (IST)",
                                  "surface": "Where", "channel": "How", "user_short": "user"})
    show_table(table)
    st.download_button("Download these incidents (CSV)", table.to_csv(index=False),
                       file_name="incidents.csv", mime="text/csv")

    st.subheader("Incident detail")
    newest_first = df.sort_values("time", ascending=False)
    label = {row.id: f"#{row.id} · {row.time_ist} · "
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
    st.write(f"**Time:** {inc['time_ist']}  \n**User (keyed ID, shortened):** `{inc['user_short'] or 'gateway (no user)'}`  \n"
             f"**Where / how:** {inc['surface']} / {inc['channel'] or 'text'}  \n"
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
    if "last_seen" in df.columns:
        df["last_seen"] = ist_text(df["last_seen"])
        df = df.rename(columns={"last_seen": "last seen (IST)"})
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


# ---------- v2.1 pages ------------------------------------------------------

def page_overview():
    hero("Jasmora · Use AI freely. Leak nothing.", "Overview",
         "One console for every AI in the company: browser, desktop, gateway, AI agents and the cloud.")
    o = load("overview")
    c = st.columns(5)
    c[0].metric("Browser AI tools", o["browser_tools"])
    c[1].metric("Desktop AI apps", o["desktop_apps"])
    c[2].metric("Local agents", o["local_agents"])
    c[3].metric("Gateway AI agents", o["gateway_agents"])
    c[4].metric("Cloud AI agents", o["cloud_agents"])

    left, right = st.columns([3, 2])
    with left:
        inc = o["incidents_7d"]
        df = pd.DataFrame({"where": list(inc), "incidents": list(inc.values())})
        fig = px.bar(df, x="where", y="incidents", title="Incidents, last 7 days, by where they were caught",
                     color="where", color_discrete_sequence=["#FF3EB5", "#FFD1EC", "#E07BC0"])
        fig.update_layout(showlegend=False, xaxis_title=None)
        show_chart(fig)
    with right:
        d = o["devices"]
        st.metric("Devices online", d["online"])
        st.metric("Possibly disabled", d["possibly_disabled"])
        if o.get("audit_ok"):
            st.markdown('<div class="banner"><b>Audit chain OK</b><br>Nobody has edited or removed '
                        'a record, including every settings change.</div>', unsafe_allow_html=True)
        else:
            st.error("Audit chain BROKEN: a record was changed or removed. Tell the security team now.")

    st.subheader("Highest risk right now")
    rows = o.get("high_risk", [])
    if not rows:
        st.info("Nothing is high risk at the moment.")
    for r in rows:
        kind = "cloud AI agent" if r["kind"] == "cloud_agent" else "AI tool"
        st.markdown(f'{risk_badge(r["risk"])} &nbsp; **{r["name"]}** <span class="chip">{kind}</span><br>'
                    f'<span class="who">Why: {", ".join(r["why"]) if isinstance(r["why"], list) else r["why"]}</span>',
                    unsafe_allow_html=True)


def page_ai_agents():
    hero("Gateway", "AI agents", "Scripts and apps that call AI APIs through the gateway: which model, "
         "which data, and what Jasmora did about it.")
    df = pd.DataFrame(load("ai-agents"))
    if df.empty:
        st.info("No AI agents seen at the gateway yet.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("AI agents", len(df))
    c2.metric("Calls", int(df["calls"].sum()))
    c3.metric("Redacted or blocked", int(df["redacted"].sum() + df["blocked"].sum()))
    t = df.assign(apis=df["apis"].apply(", ".join), models=df["models"].apply(", ".join),
                  data=df["data_types"].apply(lambda d: ", ".join(f"{k}×{v}" for k, v in d.items())))
    show_table(t[["agent", "calls", "apis", "models", "data", "redacted", "blocked", "risk"]]
               .sort_values("risk", ascending=False))
    st.subheader("Detail")
    pick = st.selectbox("Choose an AI agent", list(df["agent"]))
    r = df[df["agent"] == pick].iloc[0]
    st.markdown(f'{risk_badge(r["risk"])} &nbsp; **{r["agent"]}**', unsafe_allow_html=True)
    st.markdown("**APIs:** " + chips(r["apis"]) + "<br>**Models:** " + chips(r["models"]) +
                "<br>**Data types sent:** " + chips([f"{k} ×{v}" for k, v in r["data_types"].items()], hot=[]),
                unsafe_allow_html=True)
    st.write(f"**Redacted:** {r['redacted']} · **Blocked:** {r['blocked']} · **Calls:** {r['calls']}")
    st.write("**Why this risk:** " + ("; ".join(r["risk_reasons"]) or "no flags"))


def page_cloud_agents():
    hero("Cloud", "Cloud AI agents", "Bedrock, Azure OpenAI and Vertex agents: who they act as, "
         "and which data they can reach.")
    df = agents_frame(load("agents"))
    if df.empty:
        st.info("No cloud AI agents found yet.")
    else:
        f1, f2 = st.columns([2, 1])
        clouds = f1.multiselect("Cloud", sorted(df["cloud"].unique()))
        min_risk = f2.slider("Minimum risk", 0, 5, 0)
        view = filter_agents(df, clouds, min_risk)
        st.write(f"Showing **{len(view)}** of {len(df)} agents.")
        show_table(view[["name", "cloud", "kind", "model", "identity", "sensitive_data", "risk"]]
                   .rename(columns={"sensitive_data": "sensitive stores"}))
        if not view.empty:
            pick = st.selectbox("Choose an agent", list(view["id"]),
                                format_func=lambda i: f"{view.set_index('id').loc[i, 'name']}  ({i.split(':')[0]})")
            a = load(f"agents/{pick}") or {}
            st.markdown(f'{risk_badge(a.get("risk", 0))} &nbsp; **{a.get("name", pick)}**', unsafe_allow_html=True)
            st.write(f"**Identity:** `{a.get('identity', '-')}` · **Model:** `{a.get('model', '-')}` · "
                     f"**Account/Region:** {a.get('account', '-')} / {a.get('region', '-')}")
            perms = a.get("permissions", {})
            st.write("**Permissions:** " + ("`wildcard (*)` " if perms.get("wildcard") else "") +
                     ("`admin` " if perms.get("admin") else "") + ", ".join(f"`{x}`" for x in perms.get("actions", [])))
            st.markdown("**Data it can reach** (sensitive in pink): " +
                        chips([f"{d['name']} ({d['access']})" for d in a.get("data_access", [])
                               if True], hot=[f"{d['name']} ({d['access']})" for d in a.get("data_access", []) if d.get("sensitive")]),
                        unsafe_allow_html=True)
            for fnd in a.get("findings", []):
                st.markdown(f'<span class="chip bad">{fnd["severity"]}</span> **{fnd["code"]}**: {fnd["detail"]}',
                            unsafe_allow_html=True)
            st.write("**Why this risk:** " + ("; ".join(a.get("risk_reasons", [])) or "no flags"))
    st.divider()
    st.subheader("Scan")
    if not is_admin():
        st.caption("Only an admin can run a scan.")
    elif st.button("Run scan (fixtures)"):
        if using_mock():
            st.info("Mock mode: nothing was scanned. Untick 'Use mock data' to run it for real.")
        else:
            try:
                res = api.send(base_url(), "POST", "cloud/scan", st.session_state["token"], {"mode": "fixtures"})
                st.success(f"Scanned {res.get('scanned')} agents: {res.get('by_cloud')}")
            except api.Forbidden:
                st.error("Only an admin can run a scan.")
            except api.Unauthorized:
                sign_out(); st.rerun()
            except Exception as err:
                st.error(f"Scan failed ({type(err).__name__}).")


def page_endpoints():
    hero("Laptops", "Endpoints", "Per laptop: is the agent alive, which desktop AI apps and local agents "
         "(MCP servers, local models) run there, and which AI browser extensions are installed.")
    eps = load("endpoints")
    if not eps:
        st.info("No endpoints reported yet.")
        return
    c1, c2, c3 = st.columns(3)
    c1.metric("Laptops", len(eps))
    c2.metric("Online", sum(e["status"] == "online" for e in eps))
    c3.metric("Possibly disabled", sum(e["status"] != "online" for e in eps))
    for e in sorted(eps, key=lambda e: -max([a["risk"] for a in e["apps"]] or [0])):
        from helpers import short_id
        top = max([a["risk"] for a in e["apps"]] or [0])
        title = f"{e['device_id']} · {short_id(e['user_id'])} · {e['status']} · top risk {top}"
        with st.expander(title):
            st.write(f"**Last heartbeat:** {ist_text([e['last_heartbeat']]).iloc[0] if e.get('last_heartbeat') else '-'}")
            if e["apps"]:
                st.markdown("**Desktop AI apps**")
                st.dataframe(pd.DataFrame([{"app": a["name"], "running": a["running"], "risk": a["risk"],
                                            "why": "; ".join(a["risk_reasons"])} for a in e["apps"]]),
                             hide_index=True, column_config={"risk": st.column_config.ProgressColumn(
                                 "risk (1-5)", min_value=0, max_value=5, format="%d")}, **_stretch())
            if e["agents"]:
                st.markdown("**Local agents** (MCP servers, models)")
                st.dataframe(pd.DataFrame(e["agents"]), hide_index=True, **_stretch())
            exts = e.get("extensions", [])
            st.markdown("**AI browser extensions:** " + chips([x.get("name", x.get("id", "?")) for x in exts]),
                        unsafe_allow_html=True)


NODE_COLORS = {"device": "#FFD1EC", "ai_agent": "#FF3EB5", "cloud_agent": "#E07BC0",
               "data": "#FF9FD6", "ai_tool": "#B0156F"}


def graph_html(g: dict) -> str:
    """The AI map as one self-contained HTML page (pyvis, JavaScript inlined so it works offline)."""
    from pyvis.network import Network
    net = Network(height="640px", width="100%", bgcolor="#000000", font_color="#FFF0F8",
                  directed=True, cdn_resources="in_line")
    for n in g["nodes"]:
        net.add_node(n["id"], label=n["label"], color=NODE_COLORS.get(n["type"], "#F5CFE6"),
                     title=f'{n["type"]} · risk {n.get("risk", 0)}', size=12 + 4 * int(n.get("risk") or 0))
    for e in g["edges"]:
        net.add_edge(e["source"], e["target"], title=str(e.get("label", "")), label=str(e.get("label", "")),
                     value=e.get("weight", 1), color="#4A1D3A")
    net.set_options('{"physics":{"solver":"barnesHut","barnesHut":{"gravitationalConstant":-9000,"springLength":150,"springConstant":0.02,"avoidOverlap":0.4},"stabilization":{"iterations":200}},"edges":{"font":{"size":9,"color":"#F5CFE6",'
                    '"strokeWidth":0},"arrows":{"to":{"scaleFactor":0.5}}},"interaction":{"hover":true}}')
    return net.generate_html()


def page_ai_map():
    hero("Connections", "AI map", "Who talks to which AI, and which data flows there. "
         "Bigger dot = higher risk. Drag, zoom and hover.")
    days = st.slider("Last N days", 1, 30, 14)
    g = load("graph", {"days": days})
    if not g.get("nodes"):
        st.info("Nothing to draw yet.")
        return
    legend = "".join(f'<span class="chip" style="border-color:{c};color:{c}">{t.replace("_", " ")}</span>'
                     for t, c in NODE_COLORS.items())
    st.markdown(legend, unsafe_allow_html=True)
    try:
        page = graph_html(g)
        if hasattr(st, "iframe"):                  # newer Streamlit
            st.iframe(page, height=660)
        else:                                      # older Streamlit
            import streamlit.components.v1 as components
            components.html(page, height=660, scrolling=False)
    except ImportError:
        st.warning("Install pyvis to draw the map (pip install pyvis). Showing the connections as a table instead.")
        show_table(pd.DataFrame(g["edges"]))
    st.caption(f"{len(g['nodes'])} nodes · {len(g['edges'])} connections. User ids are keyed hashes, never names.")


def page_settings():
    hero("Admin only", "Settings", "What Jasmora does with each kind of data, and which AI tools are allowed. "
         "Changes reach the gateway and the extensions within a minute, and every change is in the audit chain.")
    if not is_admin():
        st.error("Only an admin can open Settings.")
        return
    cur = load("settings")
    st.subheader("Rules: what to do with each data type")
    rules_df = settings_rows(cur)
    edited_rules = st.data_editor(
        rules_df, hide_index=True, key="ed_rules", disabled=["data type"], num_rows="fixed",
        column_config={"action": st.column_config.SelectboxColumn(
            "action", options=["allow", "warn", "redact", "block"], required=True)}, **_stretch())
    block_opts = ["allow", "warn", "redact", "block"]
    cur_block = cur.get("unapproved_tool_with_any_sensitive", "block")
    new_block = st.selectbox("On an unapproved AI tool, when anything sensitive is found", block_opts,
                             index=block_opts.index(cur_block))

    st.subheader("AI tools")
    tools = tool_rows(load("catalog"), load("inventory"), cur.get("tool_status", {}))
    base = dict(zip(tools["domain"], tools["status"]))
    edited_tools_df = st.data_editor(
        tools, hide_index=True, key="ed_tools", disabled=["domain", "name"], num_rows="fixed", height=360,
        column_config={"status": st.column_config.SelectboxColumn(
            "status", options=["approved", "unapproved", "blocked"], required=True)}, **_stretch())

    if st.button("Save changes", type="primary"):
        changed_rules = dict(zip(edited_rules["data type"], edited_rules["action"]))
        changed_tools = {d: s for d, s in zip(edited_tools_df["domain"], edited_tools_df["status"]) if base.get(d) != s}
        body = api.settings_changes(cur, changed_rules, changed_tools, new_block)
        if not body:
            st.info("Nothing changed.")
        elif using_mock():
            st.info("Mock mode: nothing was saved. This is exactly what would be sent:")
            st.json(body)
        else:
            try:
                res = api.send(base_url(), "PUT", "settings", st.session_state["token"], body)
                st.success("Saved: " + ", ".join(res.get("changed", [])))
            except api.Forbidden:
                st.error("Only an admin can change settings.")
            except api.Unauthorized:
                sign_out(); st.rerun()
            except Exception as err:
                st.error(f"Could not save ({type(err).__name__}). Nothing was changed.")

    st.subheader("Change history")
    hist = load("settings/history")
    if not hist:
        st.caption("No changes yet.")
    else:
        h = pd.DataFrame(hist)
        h["when (IST)"] = ist_text(h["timestamp"])
        h["changed"] = h["changed"].apply(lambda c: ", ".join(c))
        show_table(h[["when (IST)", "by", "changed"]])


def page_evaluation():
    hero("Measured, not claimed", "Evaluation", "Results of our own tests on fake data. Re-run them with the commands shown.")
    res = Path(__file__).resolve().parent.parent / "results"
    shot, cloud = res / "screenshot_eval.json", res / "cloud_eval.json"
    if not shot.exists() and not cloud.exists():
        st.info("No result files yet. Run `python eval/screenshot_eval.py` and `python eval/cloud_eval.py` first.")
        return
    if shot.exists():
        s = json.loads(shot.read_text(encoding="utf-8"))
        st.subheader("Screenshot black-out (gateway)")
        a, b, c = st.columns(3)
        a.metric("Sensitive values blacked out", f"{s['pct_sensitive_blacked_out']}%")
        b.metric("Clean words left readable", f"{s['pct_clean_words_readable']}%")
        c.metric("Average time per image", f"{s['avg_seconds_per_image']} s")
        st.caption(f"{s['images']} fake screenshots, {s['sensitive_values']} fake sensitive values, light and dark mode, "
                   "three font sizes. `python eval/screenshot_eval.py`")
        left, right = st.columns(2)
        left.write("**By data type** (blacked out / total)"); left.write(s["by_data_type"])
        right.write("**By mode and font**"); right.write(s["by_theme_and_font"])
        if s.get("missed"):
            st.warning(f"{len(s['missed'])} values were not fully hidden, mostly the last characters of long API keys "
                       "at small font sizes. This is the known gap we are fixing.")
    if cloud.exists():
        k = json.loads(cloud.read_text(encoding="utf-8"))
        st.subheader("Cloud AI agents")
        a, b, c = st.columns(3)
        a.metric("Precision", f"{k['precision_pct']}%")
        b.metric("Recall", f"{k['recall_pct']}%")
        c.metric("Agents scanned", k["agents_scanned"])
        st.caption("Measured on planted fixtures (fake agents we built the answers for), so it shows the rules work "
                   "as designed, not that they catch everything in a real cloud account. `python eval/cloud_eval.py`")


PAGES = {
    "Overview": page_overview,
    "Incidents": page_incidents,
    "AI agents": page_ai_agents,
    "Cloud agents": page_cloud_agents,
    "Endpoints": page_endpoints,
    "AI map": page_ai_map,
    "Inventory": page_inventory,
    "Trends": page_trends,
    "Devices": page_devices,
    "Compliance report": page_compliance,
    "Evaluation": page_evaluation,
    "Settings": page_settings,   # admin only: hidden for viewers
}

brand()
st.sidebar.checkbox("Use mock data", value=START_WITH_MOCK, key="use_mock",
                    help="Tick for offline work. Untick to read Jhanavi's live API.")
if using_mock():
    st.sidebar.radio("Demo role", ["admin", "viewer"], key="demo_role", horizontal=True,
                     help="Mock mode has no login. Pick a role to see what each one can see.")
else:
    st.sidebar.text_input("API address", value=DEFAULT_API, key="api_base")
    ensure_login()
st.sidebar.markdown(f'<div class="who">Signed in as <b>{role()}</b></div>', unsafe_allow_html=True)
if not using_mock() and not st.session_state.get("from_env"):
    st.sidebar.button("Sign out", on_click=sign_out)
names = [p for p in PAGES if p != "Settings" or is_admin()]
choice = st.sidebar.radio("Page", names)
PAGES[choice]()
