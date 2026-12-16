"""Shadow AI brand theme for the dashboard (colours from the palette PDF).

Call apply_theme() once, right after st.set_page_config(). It does two things:
  1. a small CSS block (cards, borders, buttons) on top of .streamlit/config.toml
  2. a Plotly template, so every px.* chart gets the pink-on-black look
"""
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

PINK = "#FF3EB5"        # main brand colour, Pantone 806 C
LIGHT = "#FFC2E8"       # Sweethe: light pink
MEDIUM = "#E07BC0"      # Manishka: medium pink
TEXT = "#FFF0F8"
SOFT = "#F5CFE6"        # secondary text
CARD = "#140810"
CODE = "#0A0408"
HILITE = "#33081F"
BORDER = "#4A1D3A"
WINE = "#B0156F"        # dark-half edge

# Status colours. Used for the 'action' column in charts.
OK, WARN, ERR = "#FFD6EE", "#FF9FD6", "#FF5C8A"
ACTION_COLORS = {"allowed": OK, "warned": WARN, "redacted": PINK,
                 "blocked": ERR, "overridden": MEDIUM}

_CSS = f"""
<style>
[data-testid="stMetric"] {{background:{CARD}; border:1px solid {BORDER};
    border-radius:14px; padding:14px 16px;}}
[data-testid="stMetricValue"] {{color:{PINK};}}
[data-testid="stSidebar"] {{border-right:1px solid {BORDER};}}
[data-testid="stSidebar"] h1 {{color:{PINK}; letter-spacing:-0.02em;}}
h1, h2, h3 {{letter-spacing:-0.01em;}}
.stDownloadButton button, .stButton button {{border:1px solid {PINK}; color:{TEXT};
    background:{HILITE}; border-radius:12px;}}
.stDownloadButton button:hover, .stButton button:hover {{background:{PINK}; color:#000;}}
code, pre {{background:{CODE} !important; border:1px solid {BORDER}; border-radius:8px;}}
hr {{border-color:{BORDER};}}
</style>
"""

_template = go.layout.Template()
_template.layout = go.Layout(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=CARD,
    font=dict(color=SOFT, family="Inter, Source Sans, sans-serif"),
    title=dict(font=dict(color=TEXT, size=18)),
    colorway=[PINK, LIGHT, MEDIUM, WINE, OK, WARN, ERR],
    xaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER, linecolor=BORDER),
    yaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER, linecolor=BORDER),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=SOFT)),
    margin=dict(t=60, l=10, r=10, b=10),
)
pio.templates["shadow_ai"] = _template
pio.templates.default = "shadow_ai"


def apply_theme():
    st.markdown(_CSS, unsafe_allow_html=True)


# ---------- website-style extras ----------
LOGO = '<svg viewBox="120 40 272 432" width="30" height="48" xmlns="http://www.w3.org/2000/svg"><defs><clipPath id="us"><rect x="0" y="0" width="512" height="249"/></clipPath><clipPath id="ds"><rect x="0" y="263" width="512" height="512"/></clipPath></defs><path d="M321.5 130.1 A80 80 0 1 0 256 256 A80 80 0 1 1 190.5 381.9" fill="none" stroke="#FFD1EC" stroke-width="64" clip-path="url(#us)"/><path d="M321.5 130.1 A80 80 0 1 0 256 256 A80 80 0 1 1 190.5 381.9" fill="none" stroke="#B0156F" stroke-width="64" clip-path="url(#ds)"/><path d="M321.5 130.1 A80 80 0 1 0 256 256 A80 80 0 1 1 190.5 381.9" fill="none" stroke="#4D0735" stroke-width="58" clip-path="url(#ds)"/><rect x="352" y="249" width="14" height="14" fill="#FF3EB5"/></svg>'
_EXTRA = f"""
<style>
html, body, [class*="css"], .stApp {{font-family: Inter, system-ui, sans-serif;}}
h1, h2, h3, h4 {{font-family: "Inter Tight", Inter, sans-serif !important; font-weight:700 !important;}}
.kick {{color:{PINK}; font-weight:600; font-size:14px; margin:0 0 2px 0;}}
.lede {{color:{SOFT}; font-size:16px; margin:-6px 0 14px 0; max-width:70ch;}}
[data-testid="stMetric"] {{transition: box-shadow .25s, transform .25s; background:{CARD};}}
[data-testid="stMetric"]:hover {{box-shadow:0 20px 50px -20px rgba(255,62,181,.55); transform:translateY(-2px);}}
[data-testid="stMetricValue"] {{font-family:"Inter Tight",Inter,sans-serif; font-weight:700; font-size:2.6rem; letter-spacing:-0.03em;}}
[data-testid="stMetricLabel"] {{color:{SOFT};}}
.brand {{display:flex; align-items:center; gap:12px; margin:4px 0 12px 0;}}
.brand b {{font-family:"Inter Tight",Inter,sans-serif; font-size:26px; letter-spacing:-0.03em; color:{LIGHT}; font-weight:300;}}
.brand b i {{font-style:normal; color:{PINK}; font-weight:700;}}
.banner {{background:linear-gradient(120deg,{HILITE},#000 75%); border:1px solid {PINK}; border-radius:16px; padding:14px 18px; margin:6px 0 14px 0;}}
.banner b {{color:{TEXT};}}
</style>
"""

def apply_extra():
    st.markdown(_EXTRA, unsafe_allow_html=True)

def brand():
    st.sidebar.markdown(f'<div class="brand">{LOGO}<b>shadow <i>AI</i></b></div>', unsafe_allow_html=True)

def hero(kicker, title, lede=""):
    st.markdown(f'<div class="kick">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    if lede:
        st.markdown(f'<p class="lede">{lede}</p>', unsafe_allow_html=True)