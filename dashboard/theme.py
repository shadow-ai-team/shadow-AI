"""Jasmora brand theme for the dashboard (colours from the palette PDF).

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
pio.templates["jasmora"] = _template
pio.templates.default = "jasmora"


def apply_theme():
    st.markdown(_CSS, unsafe_allow_html=True)


# ---------- website-style extras ----------
LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="60 50 392 380" width="44" height="43" role="img" '
        'aria-label="Jasmora logo: a five-petal jasmine, three light petals and two dark shadow petals around a pink diamond">'
        '<g fill="#FFD1EC">'
        '<path d="M256 226 C 206 186, 208 104, 256 64 C 304 104, 306 186, 256 226 Z" transform="rotate(0 256 256)"/>'
        '<path d="M256 226 C 206 186, 208 104, 256 64 C 304 104, 306 186, 256 226 Z" transform="rotate(72 256 256)"/>'
        '<path d="M256 226 C 206 186, 208 104, 256 64 C 304 104, 306 186, 256 226 Z" transform="rotate(288 256 256)"/></g>'
        '<g fill="#4D0735" stroke="#B0156F" stroke-width="3" stroke-linejoin="round">'
        '<path d="M256 226 C 206 186, 208 104, 256 64 C 304 104, 306 186, 256 226 Z" transform="rotate(144 256 256)"/>'
        '<path d="M256 226 C 206 186, 208 104, 256 64 C 304 104, 306 186, 256 226 Z" transform="rotate(216 256 256)"/></g>'
        '<rect x="243" y="243" width="26" height="26" fill="#FF3EB5" transform="rotate(45 256 256)"/></svg>')
_EXTRA = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@500;700;800&family=Manrope:wght@400;600;700&display=swap');
html, body, [class*="css"], .stApp {{font-family: Manrope, Inter, system-ui, sans-serif;}}
h1, h2, h3, h4 {{font-family: Syne, "Inter Tight", Inter, sans-serif !important; font-weight:700 !important;}}
.kick {{color:{PINK}; font-weight:600; font-size:14px; margin:0 0 2px 0;}}
.lede {{color:{SOFT}; font-size:16px; margin:-6px 0 14px 0; max-width:70ch;}}
[data-testid="stMetric"] {{transition: box-shadow .25s, transform .25s; background:{CARD};}}
[data-testid="stMetric"]:hover {{box-shadow:0 20px 50px -20px rgba(255,62,181,.55); transform:translateY(-2px);}}
[data-testid="stMetricValue"] {{font-family:Syne,"Inter Tight",Inter,sans-serif; font-weight:700; font-size:2.6rem; letter-spacing:-0.03em;}}
[data-testid="stMetricLabel"] {{color:{SOFT};}}
.brand {{display:flex; align-items:center; gap:12px; margin:4px 0 12px 0;}}
.brand b {{font-family:Syne,"Inter Tight",Inter,sans-serif; font-size:26px; letter-spacing:-0.03em; color:{LIGHT}; font-weight:300;}}
.brand b i {{font-style:normal; color:{PINK}; font-weight:700;}}
.banner {{background:linear-gradient(120deg,{HILITE},#000 75%); border:1px solid {PINK}; border-radius:16px; padding:14px 18px; margin:6px 0 14px 0;}}
.banner b {{color:{TEXT};}}
.chip {{display:inline-block; padding:2px 10px; margin:2px 6px 2px 0; border-radius:999px; font-size:12.5px;
    background:#24101c; border:1px solid {BORDER}; color:{SOFT};}}
.chip.hot {{background:{HILITE}; border-color:{PINK}; color:{TEXT};}}
.chip.bad {{background:#3d0a26; border-color:{ERR}; color:{ERR};}}
.risk {{display:inline-block; min-width:28px; text-align:center; padding:1px 9px; border-radius:8px; font-weight:700; color:#000;}}
.risk.r1, .risk.r2 {{background:{OK};}} .risk.r3 {{background:{WARN};}} .risk.r4 {{background:{PINK};}} .risk.r5 {{background:{ERR};}}
.who {{font-size:13px; color:{SOFT}; margin:2px 0 8px 0;}} .who b {{color:{PINK};}}
</style>
"""

def chips(items, hot=(), bad=()):
    """A row of small pills (HTML). Items are escaped."""
    import html
    out = []
    for it in items:
        cls = "chip hot" if it in hot else "chip bad" if it in bad else "chip"
        out.append(f'<span class="{cls}">{html.escape(str(it))}</span>')
    return "".join(out) or '<span class="chip">none</span>'


def risk_badge(n):
    n = int(n or 0)
    return f'<span class="risk r{min(max(n, 1), 5)}">{n}</span>'


def apply_extra():
    st.markdown(_EXTRA, unsafe_allow_html=True)

def brand():
    st.sidebar.markdown(f'<div class="brand">{LOGO}<b>jas<i>mora</i></b></div>', unsafe_allow_html=True)

def hero(kicker, title, lede=""):
    st.markdown(f'<div class="kick">{kicker}</div>', unsafe_allow_html=True)
    st.title(title)
    if lede:
        st.markdown(f'<p class="lede">{lede}</p>', unsafe_allow_html=True)
