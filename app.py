"""S.C.O.U.T. — medieval fantasy command center.

The interface only displays data present in data/village_state.json.
It does not connect to or automate the Clash of Clans game client.
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).parent
STATE_PATH = ROOT / "data" / "village_state.json"

st.set_page_config(
    page_title="S.C.O.U.T. | Command Keep",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Data access and formatting
# ---------------------------------------------------------------------------

def load_state() -> dict[str, Any]:
    """Read the local village JSON. Missing or invalid data is never hidden."""
    if not STATE_PATH.exists():
        st.error(f"Village state file not found: {STATE_PATH}")
        st.stop()
    try:
        with STATE_PATH.open("r", encoding="utf-8") as file:
            payload = json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        st.error(f"Could not read village state: {exc}")
        st.stop()
    if not isinstance(payload, dict):
        st.error("Village state must be a JSON object.")
        st.stop()
    return payload


def esc(value: Any) -> str:
    """Escape values before inserting them into our small HTML presentation layer."""
    return html.escape(str(value if value is not None else "—"))


def number(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def parse_datetime(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.astimezone()
        return parsed.astimezone()
    except ValueError:
        return None


def display_datetime(value: Any) -> str:
    parsed = parse_datetime(value)
    return parsed.strftime("%d %b %Y · %I:%M %p") if parsed else "Time not provided"


def time_remaining(value: Any) -> str:
    parsed = parse_datetime(value)
    if not parsed:
        return "Completion time not provided"
    seconds = int((parsed - datetime.now().astimezone()).total_seconds())
    if seconds <= 0:
        return "Recorded completion time has passed — verify state"
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes = remainder // 60
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " · ".join(parts) + " remaining"


def source_description(meta: dict[str, Any]) -> tuple[str, str]:
    source = str(meta.get("source", "unspecified")).strip().lower()
    if source == "sample":
        return "DEMO STATE", "This screen is using sample values from the local JSON file."
    if source in {"player", "player_entered", "manual", "manual_entry"}:
        return "PLAYER ENTERED", "Values were entered manually; they have not been independently verified."
    if source in {"verified", "game_verified"}:
        return "VERIFIED INPUT", "The source is marked verified in the local state."
    return source.replace("_", " ").upper(), "Data provenance has not been specified in the local state."


def panel(title: str, subtitle: str = "", accent: str = "gold") -> None:
    sub = f'<div class="panel-subtitle">{esc(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="section-heading"><span class="section-gem {esc(accent)}"></span>'
        f'<div><div class="section-title">{esc(title)}</div>{sub}</div></div>',
        unsafe_allow_html=True,
    )


def resource_card(icon: str, label: str, value: Any, detail: str, kind: str) -> None:
    st.markdown(
        f"""
        <div class="resource-card {esc(kind)}">
          <div class="resource-top"><span class="resource-icon">{esc(icon)}</span>
            <span class="resource-label">{esc(label)}</span></div>
          <div class="resource-value">{number(value)}</div>
          <div class="resource-detail">{esc(detail)}</div>
          <div class="resource-rule"></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(label: str, kind: str = "neutral") -> str:
    return f'<span class="status-pill {esc(kind)}">{esc(label)}</span>'


def empty_state(title: str, body: str) -> None:
    st.markdown(
        f'<div class="empty-state"><div class="empty-rune">◇</div>'
        f'<div class="empty-title">{esc(title)}</div><div class="empty-copy">{esc(body)}</div></div>',
        unsafe_allow_html=True,
    )


def render_recommendation(item: dict[str, Any], index: int) -> None:
    priority = str(item.get("priority", "Unranked")).lower()
    priority_class = "high" if priority == "high" else "medium" if priority in {"medium", "normal"} else "low"
    st.markdown(
        f"""
        <div class="recommendation-card">
          <div class="recommendation-index">{index:02d}</div>
          <div class="recommendation-main">
            <div class="recommendation-title">{esc(item.get("title", "Recommendation"))}</div>
            <div class="recommendation-reason">{esc(item.get("reason", "No explanation was supplied."))}</div>
          </div>
          {status_pill(priority.upper(), priority_class)}
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Visual system
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@500;600;700;800&family=Inter:wght@400;500;600;700&family=Rajdhani:wght@500;600;700&display=swap');

    :root {
      --bg: #17110f; --sidebar: #211815; --panel: #30211b;
      --gold: #f2b544; --red: #b83227; --purple: #874bdb;
      --green: #54c878; --cream: #f6f0e6; --muted: #b8aa9b;
      --line: rgba(242,181,68,.23);
    }
    html, body, [class*="css"] { font-family: 'Inter', Arial, sans-serif; }
    .stApp {
      color: var(--cream);
      background:
        radial-gradient(ellipse at 85% 0%, rgba(135,75,219,.10), transparent 28%),
        radial-gradient(ellipse at 8% 12%, rgba(184,50,39,.10), transparent 26%),
        linear-gradient(145deg, #17110f 0%, #1c1411 52%, #120e0d 100%);
    }
    [data-testid="stHeader"] { background: transparent; }
    .block-container { max-width: 1540px; padding-top: 1.25rem; padding-bottom: 2.5rem; }
    [data-testid="stSidebar"] {
      background:
        linear-gradient(180deg, rgba(255,255,255,.018), transparent 24%),
        repeating-linear-gradient(0deg, rgba(255,255,255,.012) 0, rgba(255,255,255,.012) 1px, transparent 1px, transparent 5px),
        #211815;
      border-right: 1px solid rgba(242,181,68,.20);
    }
    [data-testid="stSidebar"] > div:first-child { padding-top: 1.3rem; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: var(--muted); }
    [data-testid="stSidebar"] .stRadio > label {
      color: #d8c6ad; font-size: .68rem; font-weight: 700;
      letter-spacing: .18em; text-transform: uppercase;
    }
    [data-testid="stSidebar"] .stRadio > div { gap: .34rem; }
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label {
      background: rgba(255,255,255,.025); border: 1px solid rgba(242,181,68,.07);
      border-radius: 9px; padding: .62rem .72rem; margin: 0; transition: all .18s ease;
    }
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:hover {
      border-color: rgba(242,181,68,.45); background: rgba(242,181,68,.07);
    }
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:has(input:checked) {
      background: linear-gradient(90deg, rgba(242,181,68,.18), rgba(242,181,68,.035));
      border-color: rgba(242,181,68,.5); box-shadow: inset 3px 0 0 var(--gold);
    }
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label p {
      color: #eadcc9; font-size: .84rem; font-weight: 600;
    }
    [data-testid="stMetric"] {
      background: linear-gradient(145deg, rgba(64,43,32,.92), rgba(39,27,22,.96));
      border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px;
      box-shadow: 0 8px 22px rgba(0,0,0,.16);
    }
    [data-testid="stMetricLabel"] { color: var(--muted); }
    [data-testid="stMetricValue"] {
      color: var(--cream); font-family: 'Rajdhani', sans-serif; font-size: 2rem; font-weight: 700;
    }
    .stButton > button {
      background: linear-gradient(180deg, #d99f3d, #a96f24);
      border: 1px solid #f5cd77; border-radius: 8px; color: #21150e;
      font-weight: 800; letter-spacing: .04em; min-height: 2.55rem;
      box-shadow: 0 4px 14px rgba(0,0,0,.23);
    }
    .stButton > button:hover { border-color: #ffe1a0; color: #160f0b; filter: brightness(1.08); }
    .stTextInput input { background: #251a16; color: var(--cream); border: 1px solid var(--line); border-radius: 8px; }
    [data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 10px; overflow: hidden; }
    hr { border-color: rgba(242,181,68,.16); }
    h1, h2, h3 { color: var(--cream); }
    .brand-lockup { display:flex; align-items:center; gap:11px; padding: 0 0 1rem 0; }
    .brand-crest {
      width:46px; height:46px; display:grid; place-items:center; color:#24170d;
      font-size:1.45rem; font-weight:900; background:linear-gradient(145deg,#ffe09a,#d69a37 60%,#80511e);
      clip-path:polygon(50% 0,95% 15%,88% 70%,50% 100%,12% 70%,5% 15%);
      filter:drop-shadow(0 4px 8px rgba(0,0,0,.3));
    }
    .brand-name { font-family:'Cinzel',Georgia,serif; color:var(--cream); font-weight:800; font-size:1.05rem; letter-spacing:.12em; }
    .brand-sub { font-size:.58rem; color:#bca88f; letter-spacing:.12em; margin-top:2px; text-transform:uppercase; }
    .side-status { background:rgba(84,200,120,.08); border:1px solid rgba(84,200,120,.24); border-radius:8px; padding:10px 11px; margin-top:.7rem; }
    .side-status strong { display:block; color:#81df9b; font-size:.72rem; letter-spacing:.12em; }
    .side-status span { color:#b8aa9b; font-size:.69rem; }
    .side-foot { color:#8f7e70; font-size:.65rem; line-height:1.55; border-top:1px solid rgba(242,181,68,.15); padding-top:1rem; margin-top:1.1rem; }
    .masthead { display:flex; align-items:center; justify-content:space-between; gap:1rem; padding:.1rem 0 1.1rem; border-bottom:1px solid rgba(242,181,68,.2); margin-bottom:1.15rem; }
    .masthead-kicker { color:var(--gold); font-size:.63rem; font-weight:800; letter-spacing:.24em; }
    .masthead-title { font-family:'Cinzel',Georgia,serif; font-size:1.25rem; color:var(--cream); font-weight:700; letter-spacing:.10em; }
    .masthead-meta { color:var(--muted); font-size:.72rem; margin-top:3px; }
    .masthead-right { display:flex; align-items:center; justify-content:flex-end; gap:9px; flex-wrap:wrap; }
    .top-chip { border:1px solid var(--line); background:rgba(48,33,27,.8); padding:7px 10px; border-radius:7px; color:#d9c7b0; font-size:.66rem; letter-spacing:.08em; }
    .top-chip.gold { color:#f4c86e; border-color:rgba(242,181,68,.42); }
    .top-chip.green { color:#80dc9b; border-color:rgba(84,200,120,.38); }
    .page-kicker { color:var(--gold); font-size:.64rem; font-weight:800; letter-spacing:.22em; text-transform:uppercase; margin-bottom:.25rem; }
    .page-title { font-family:'Cinzel',Georgia,serif; color:var(--cream); font-size:1.55rem; font-weight:700; letter-spacing:.06em; margin:0 0 .25rem; }
    .page-desc { color:var(--muted); font-size:.82rem; margin-bottom:1.15rem; }
    .resource-card {
      min-height:116px; padding:14px 16px 12px; position:relative; overflow:hidden;
      border-radius:12px; border:1px solid rgba(242,181,68,.24);
      background:linear-gradient(145deg,rgba(60,42,30,.98),rgba(36,25,20,.98));
      box-shadow:0 8px 24px rgba(0,0,0,.18);
    }
    .resource-card::after { content:""; position:absolute; right:-22px; top:-28px; width:90px; height:90px; border:1px solid rgba(255,255,255,.045); transform:rotate(35deg); border-radius:18px; }
    .resource-top { display:flex; align-items:center; gap:8px; }
    .resource-icon { font-size:1.25rem; }
    .resource-label { color:#c6b59f; font-size:.68rem; font-weight:800; letter-spacing:.14em; text-transform:uppercase; }
    .resource-value { font-family:'Rajdhani',sans-serif; color:#ffe0a0; font-size:2rem; font-weight:700; line-height:1.2; margin-top:3px; }
    .resource-detail { color:#9e8b79; font-size:.63rem; }
    .resource-rule { height:2px; width:42%; background:linear-gradient(90deg,var(--gold),transparent); margin-top:10px; }
    .resource-card.elixir { border-color:rgba(172,110,219,.32); }
    .resource-card.elixir .resource-value { color:#dcaaff; }
    .resource-card.elixir .resource-rule { background:linear-gradient(90deg,#a56cdb,transparent); }
    .resource-card.dark { border-color:rgba(125,135,155,.32); }
    .resource-card.dark .resource-value { color:#b4bfd1; }
    .resource-card.dark .resource-rule { background:linear-gradient(90deg,#7688a8,transparent); }
    .section-heading { display:flex; align-items:center; gap:10px; margin:1.15rem 0 .7rem; }
    .section-gem { width:9px; height:9px; transform:rotate(45deg); background:var(--gold); box-shadow:0 0 12px rgba(242,181,68,.45); flex:none; }
    .section-gem.purple { background:var(--purple); box-shadow:0 0 12px rgba(135,75,219,.55); }
    .section-gem.red { background:var(--red); box-shadow:0 0 12px rgba(184,50,39,.55); }
    .section-title { color:#f2dfc2; font-family:'Cinzel',Georgia,serif; font-size:.91rem; font-weight:700; letter-spacing:.08em; }
    .panel-subtitle { color:#9f8e7e; font-size:.66rem; margin-top:2px; }
    .hero-banner {
      border:1px solid rgba(242,181,68,.34); border-radius:15px; padding:25px 26px;
      min-height:190px; position:relative; overflow:hidden;
      background:radial-gradient(circle at 83% 48%,rgba(135,75,219,.23),transparent 25%),
      radial-gradient(circle at 100% 0%,rgba(242,181,68,.16),transparent 32%),
      linear-gradient(112deg,rgba(60,39,27,.98),rgba(34,23,19,.98) 72%);
      box-shadow:inset 0 1px 0 rgba(255,255,255,.05),0 14px 28px rgba(0,0,0,.22);
    }
    .hero-banner::before { content:""; position:absolute; inset:0; opacity:.16; background:repeating-linear-gradient(135deg,transparent 0 15px,rgba(255,224,160,.16) 16px,transparent 17px 31px); mask-image:linear-gradient(90deg,black,transparent 72%); }
    .hero-content { position:relative; z-index:1; max-width:74%; }
    .hero-overline { color:#edbd62; font-size:.64rem; font-weight:800; letter-spacing:.23em; }
    .hero-title { color:#fff2dc; font-family:'Cinzel',Georgia,serif; font-size:clamp(1.2rem,2.1vw,2rem); font-weight:800; line-height:1.2; margin:.55rem 0; }
    .hero-copy { color:#c9b7a1; font-size:.78rem; line-height:1.65; max-width:600px; }
    .hero-meta { display:flex; gap:8px; flex-wrap:wrap; margin-top:17px; }
    .hero-emblem { position:absolute; right:5%; top:50%; transform:translateY(-50%); width:135px; height:135px; border:1px solid rgba(242,181,68,.24); border-radius:50%; display:grid; place-items:center; color:rgba(242,181,68,.82); font-size:4rem; text-shadow:0 0 24px rgba(242,181,68,.3); box-shadow:0 0 0 13px rgba(242,181,68,.025),0 0 0 27px rgba(242,181,68,.018),inset 0 0 26px rgba(242,181,68,.08); }
    .panel-card { background:linear-gradient(145deg,rgba(53,37,29,.97),rgba(35,25,21,.98)); border:1px solid rgba(242,181,68,.19); border-radius:12px; padding:15px 16px; margin-bottom:.65rem; box-shadow:0 7px 20px rgba(0,0,0,.14); }
    .panel-card.ai { border-color:rgba(135,75,219,.48); background:radial-gradient(circle at 100% 0%,rgba(135,75,219,.16),transparent 44%),linear-gradient(145deg,#34243b,#241a20); }
    .panel-card.battle { border-color:rgba(184,50,39,.42); }
    .card-kicker { color:#c4a879; font-size:.61rem; font-weight:800; letter-spacing:.16em; text-transform:uppercase; }
    .card-title { color:#f4e6d0; font-size:.93rem; font-weight:700; margin:.35rem 0 .25rem; }
    .card-copy { color:#b8aa9b; font-size:.73rem; line-height:1.55; }
    .mini-value { font-family:'Rajdhani',sans-serif; font-size:1.65rem; font-weight:700; color:#f5cf7e; line-height:1.1; }
    .mini-label { color:#ad9b89; font-size:.65rem; letter-spacing:.08em; text-transform:uppercase; margin-top:4px; }
    .status-pill { display:inline-block; padding:4px 8px; border-radius:20px; font-size:.58rem; font-weight:800; letter-spacing:.1em; white-space:nowrap; }
    .status-pill.high { color:#ffb0a7; background:rgba(184,50,39,.16); border:1px solid rgba(184,50,39,.4); }
    .status-pill.medium { color:#f6cf7e; background:rgba(242,181,68,.12); border:1px solid rgba(242,181,68,.32); }
    .status-pill.low, .status-pill.good { color:#8fe0a4; background:rgba(84,200,120,.11); border:1px solid rgba(84,200,120,.3); }
    .status-pill.neutral { color:#c3b5a7; background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); }
    .recommendation-card { display:flex; align-items:flex-start; gap:12px; padding:13px 14px; margin-bottom:8px; background:rgba(48,33,27,.82); border:1px solid rgba(242,181,68,.17); border-radius:10px; }
    .recommendation-index { width:28px; height:28px; flex:none; border-radius:7px; display:grid; place-items:center; background:rgba(242,181,68,.12); color:#f0c56c; font-family:'Rajdhani',sans-serif; font-weight:700; }
    .recommendation-main { flex:1; min-width:0; }
    .recommendation-title { color:#f3e5d2; font-size:.79rem; font-weight:700; }
    .recommendation-reason { color:#ad9d8d; font-size:.69rem; line-height:1.5; margin-top:4px; }
    .queue-row { display:flex; justify-content:space-between; gap:12px; padding:11px 0; border-bottom:1px solid rgba(242,181,68,.11); }
    .queue-row:last-child { border-bottom:0; }
    .queue-name { color:#f0e2cf; font-weight:650; font-size:.78rem; }
    .queue-time { color:#ad9d8d; font-size:.67rem; margin-top:4px; }
    .queue-right { text-align:right; color:#edc571; font-family:'Rajdhani',sans-serif; font-size:.9rem; font-weight:700; white-space:nowrap; }
    .hero-unit { background:linear-gradient(145deg,#3a2922,#261b17); border:1px solid rgba(242,181,68,.18); padding:13px; border-radius:11px; margin-bottom:8px; }
    .hero-unit-name { font-family:'Cinzel',Georgia,serif; color:#f0dfc7; font-size:.78rem; font-weight:700; }
    .hero-unit-level { color:#f4c568; font-family:'Rajdhani',sans-serif; font-weight:700; font-size:1.5rem; }
    .hero-unit-meta { color:#a99886; font-size:.66rem; margin-top:3px; }
    .empty-state { text-align:center; padding:25px 16px; border:1px dashed rgba(242,181,68,.25); border-radius:11px; background:rgba(48,33,27,.4); }
    .empty-rune { font-size:1.6rem; color:#c89a4b; }
    .empty-title { color:#e9d7bd; font-family:'Cinzel',Georgia,serif; font-size:.86rem; margin:.3rem 0; }
    .empty-copy { color:#a99886; font-size:.7rem; line-height:1.55; }
    .warning-note { border-left:3px solid var(--gold); background:rgba(242,181,68,.075); padding:10px 13px; border-radius:0 8px 8px 0; color:#c9b79e; font-size:.7rem; line-height:1.55; margin:.5rem 0 1rem; }
    .conflict-card { padding:13px 14px; border-radius:10px; background:rgba(48,33,27,.83); border:1px solid rgba(242,181,68,.16); margin-bottom:8px; }
    .conflict-card.alert { border-color:rgba(184,50,39,.55); background:rgba(72,30,25,.42); }
    .conflict-title { color:#f1e1cb; font-size:.78rem; font-weight:700; }
    .conflict-copy { color:#b8aa9b; font-size:.69rem; line-height:1.55; margin-top:5px; }
    .footer-line { border-top:1px solid rgba(242,181,68,.15); margin-top:1.7rem; padding-top:11px; color:#897969; font-size:.62rem; letter-spacing:.04em; }
    @media (max-width: 760px) {
      .masthead { align-items:flex-start; flex-direction:column; }
      .hero-content { max-width:100%; }
      .hero-emblem { opacity:.15; right:-5%; }
      .hero-banner { padding:20px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Load state and shared navigation
# ---------------------------------------------------------------------------

state = load_state()
meta = state.get("meta", {}) if isinstance(state.get("meta", {}), dict) else {}
player = state.get("player", {}) if isinstance(state.get("player", {}), dict) else {}
resources = state.get("resources", {}) if isinstance(state.get("resources", {}), dict) else {}
builders = state.get("builders", {}) if isinstance(state.get("builders", {}), dict) else {}
laboratory = state.get("laboratory", {}) if isinstance(state.get("laboratory", {}), dict) else {}
heroes = state.get("heroes", []) if isinstance(state.get("heroes", []), list) else []
wars = state.get("wars", []) if isinstance(state.get("wars", []), list) else []
recommendations = state.get("recommendations", []) if isinstance(state.get("recommendations", []), list) else []
source_label, source_copy = source_description(meta)

nav_options = [
    "⌂   Command Keep",
    "⚒   Village Intelligence",
    "⚔   Upgrade Planner",
    "◷   War Scheduler",
    "✦   Intelligence Reports",
]
with st.sidebar:
    st.markdown(
        """
        <div class="brand-lockup">
          <div class="brand-crest">⚔</div>
          <div><div class="brand-name">S.C.O.U.T.</div>
          <div class="brand-sub">Strategic Clash Operations</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div class="card-kicker" style="margin:0 0 8px 2px;">THE WAR ROOM</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", nav_options, label_visibility="collapsed")
    st.markdown(
        """
        <div class="side-status">
          <strong>● LOCAL SYSTEM READY</strong>
          <span>JSON state loaded · Offline capable</span>
        </div>
        <div class="side-foot">
          BATTLE INTELLIGENCE<br>
          Computer-vision integration pending<br><br>
          VILLAGE INTELLIGENCE<br>
          Dashboard workstream active<br><br>
          PLAYER COMMAND IS FINAL<br>
          No game-client automation
        </div>
        """,
        unsafe_allow_html=True,
    )

# Top application bar
player_name = player.get("name", "Player not set")
town_hall = player.get("town_hall_level", "—")
st.markdown(
    f"""
    <div class="masthead">
      <div>
        <div class="masthead-kicker">MULTI-AGENT HYBRID AI WAR ROOM</div>
        <div class="masthead-title">COMMAND KEEP</div>
        <div class="masthead-meta">Strategic visibility · Evidence-led decisions · Chief in control</div>
      </div>
      <div class="masthead-right">
        <span class="top-chip green">● LOCAL JSON</span>
        <span class="top-chip gold">{esc(source_label)}</span>
        <span class="top-chip">TH {esc(town_hall)} · {esc(player_name)}</span>
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Resource counters remain visible on every page.
r1, r2, r3 = st.columns(3, gap="medium")
with r1:
    resource_card("🪙", "Gold", resources.get("gold"), "Local state balance · capacity not supplied", "gold")
with r2:
    resource_card("💧", "Elixir", resources.get("elixir"), "Local state balance · capacity not supplied", "elixir")
with r3:
    resource_card("✦", "Dark Elixir", resources.get("dark_elixir"), "Local state balance · capacity not supplied", "dark")


# ---------------------------------------------------------------------------
# Page: Command Keep overview
# ---------------------------------------------------------------------------

if page == nav_options[0]:
    st.markdown('<div class="section-heading"><span class="section-gem"></span><div><div class="section-title">CHIEF’S WAR ROOM</div><div class="panel-subtitle">Your village at a glance</div></div></div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="hero-banner">
          <div class="hero-content">
            <div class="hero-overline">S.C.O.U.T. · STRATEGIC CLASH OPERATIONS</div>
            <div class="hero-title">YOUR VILLAGE.<br>YOUR COMMAND.</div>
            <div class="hero-copy">A strategic view of your economy, builders, laboratory, heroes and war timetable.
            Recommendations are advisory; every in-game action remains in your hands.</div>
            <div class="hero-meta">
              <span class="top-chip gold">TOWN HALL {esc(town_hall)}</span>
              <span class="top-chip">{esc(player_name)}</span>
              <span class="top-chip">{esc(source_label)}</span>
            </div>
          </div>
          <div class="hero-emblem">⚔</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown('<div class="section-heading"><span class="section-gem"></span><div><div class="section-title">VILLAGE READINESS</div><div class="panel-subtitle">Current operational state from your local JSON file</div></div></div>', unsafe_allow_html=True)
    total_builders = builders.get("total", 0) or 0
    idle_builders = builders.get("available", 0) or 0
    try:
        occupied_builders = max(int(total_builders) - int(idle_builders), 0)
    except (TypeError, ValueError):
        occupied_builders = "—"
    hero_upgrades = sum(1 for hero in heroes if isinstance(hero, dict) and hero.get("upgrading"))
    m1, m2, m3, m4 = st.columns(4, gap="medium")
    m1.metric("Builders idle", f"{idle_builders} / {total_builders}")
    m2.metric("Builders occupied", occupied_builders)
    m3.metric("Heroes upgrading", hero_upgrades)
    m4.metric("Wars recorded", len(wars))

    left, right = st.columns([1.08, .92], gap="large")
    with left:
        panel("STRATEGIST’S BRIEF", "Recommendations currently present in village state", "purple")
        if recommendations:
            for idx, item in enumerate(recommendations[:3], start=1):
                if isinstance(item, dict):
                    render_recommendation(item, idx)
        else:
            empty_state("NO INTELLIGENCE REPORTS", "The local state does not contain recommendations yet.")
        st.markdown(
            """
            <div class="panel-card ai">
              <div class="card-kicker" style="color:#c6a1fa;">✦ AI COACH · VISUAL PREVIEW</div>
              <div class="card-title">Your strategic advisor is being assembled.</div>
              <div class="card-copy">The purple intelligence panel is reserved for agent-generated analysis,
              explanations, evidence and confidence once the shared agent interface is connected.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        panel("BUILDER QUEUE", "Recorded active upgrades", "gold")
        active_upgrades = builders.get("active_upgrades", [])
        if active_upgrades:
            st.markdown('<div class="panel-card">', unsafe_allow_html=True)
            for item in active_upgrades:
                if not isinstance(item, dict):
                    continue
                name = item.get("name", "Unnamed upgrade")
                finish = item.get("completion_at")
                st.markdown(
                    f'<div class="queue-row"><div><div class="queue-name">{esc(name)}</div>'
                    f'<div class="queue-time">{esc(display_datetime(finish))}</div></div>'
                    f'<div class="queue-right">{esc(time_remaining(finish))}</div></div>',
                    unsafe_allow_html=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            empty_state("NO ACTIVE BUILDS", "No builder upgrade records were found.")
        panel("NEXT CLAN WAR", "Schedule from local state", "red")
        if wars:
            war = wars[0] if isinstance(wars[0], dict) else {}
            st.markdown(
                f"""
                <div class="panel-card battle">
                  <div class="card-kicker">UPCOMING ENGAGEMENT</div>
                  <div class="card-title">{esc(war.get("name", "Clan War"))}</div>
                  <div class="card-copy">Starts · {esc(display_datetime(war.get("start_at")))}<br>
                  Ends · {esc(display_datetime(war.get("end_at")))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            empty_state("NO WAR DATES", "Add war start and end times to the village JSON state.")
    st.markdown('<div class="footer-line">BATTLE INTELLIGENCE IS A SEPARATE TEAM WORKSTREAM · CURRENT VIEW IS LIMITED TO VILLAGE DATA AVAILABLE LOCALLY</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Page: Village Intelligence
# ---------------------------------------------------------------------------

elif page == nav_options[1]:
    st.markdown('<div class="page-kicker">VILLAGE INTELLIGENCE / 01</div><div class="page-title">THE KINGDOM LEDGER</div><div class="page-desc">Resources, construction, research, heroes and the clan war calendar.</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="warning-note"><b>{esc(source_label)}:</b> {esc(source_copy)} This state is not live-synced with the game.</div>', unsafe_allow_html=True)

    left, right = st.columns([1.05, .95], gap="large")
    with left:
        panel("CONSTRUCTION YARD", "Builder availability and recorded upgrade timers")
        b1, b2 = st.columns(2)
        b1.metric("Available builders", builders.get("available", "—"))
        b2.metric("Total builders", builders.get("total", "—"))
        active = builders.get("active_upgrades", [])
        if active:
            st.markdown('<div class="panel-card">', unsafe_allow_html=True)
            for item in active:
                if not isinstance(item, dict):
                    continue
                finish = item.get("completion_at")
                st.markdown(
                    f'<div class="queue-row"><div><div class="queue-name">⚒ {esc(item.get("name", "Unnamed upgrade"))}</div>'
                    f'<div class="queue-time">Expected · {esc(display_datetime(finish))}</div></div>'
                    f'<div class="queue-right">{esc(time_remaining(finish))}</div></div>',
                    unsafe_allow_html=True,
                )
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            empty_state("BUILD QUEUE EMPTY", "No active builder upgrades are present in the local state.")
    with right:
        panel("ARCANE LABORATORY", "Research availability and current task", "purple")
        lab_available = bool(laboratory.get("available"))
        lab_status = "AVAILABLE" if lab_available else "RESEARCH IN PROGRESS"
        lab_kind = "good" if lab_available else "medium"
        st.markdown(
            f"""
            <div class="panel-card ai">
              <div class="card-kicker">LABORATORY STATUS</div>
              <div class="card-title" style="font-size:1.05rem;">{esc(lab_status)}</div>
              {status_pill(lab_status, lab_kind)}
              <div class="card-copy" style="margin-top:12px;">Current research · {esc(laboratory.get("current_upgrade", "Not specified"))}<br>
              Recorded completion · {esc(display_datetime(laboratory.get("completion_at")))}</div>
              <div class="queue-time" style="margin-top:8px;">{esc(time_remaining(laboratory.get("completion_at")))}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    panel("HERO GARRISON", "Hero level and upgrade availability", "red")
    if heroes:
        hero_cols = st.columns(min(4, max(1, len(heroes))), gap="medium")
        for idx, hero in enumerate(heroes):
            if not isinstance(hero, dict):
                continue
            with hero_cols[idx % len(hero_cols)]:
                upgrading = bool(hero.get("upgrading"))
                badge = status_pill("UPGRADING", "medium") if upgrading else status_pill("AVAILABLE", "good")
                finish = hero.get("completion_at")
                st.markdown(
                    f"""
                    <div class="hero-unit">
                      <div class="hero-unit-name">{esc(hero.get("name", "Unknown hero"))}</div>
                      <div class="hero-unit-level">LVL {esc(hero.get("level", "—"))}</div>
                      {badge}
                      <div class="hero-unit-meta">{("Finishes · " + esc(display_datetime(finish))) if upgrading else "No active upgrade recorded"}</div>
                      <div class="hero-unit-meta">{esc(time_remaining(finish)) if upgrading else "Availability based on local state"}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
    else:
        empty_state("NO HERO RECORDS", "Hero levels and upgrade states have not been entered.")

    panel("CLAN WAR CALENDAR", "Known war windows")
    if wars:
        for war in wars:
            if not isinstance(war, dict):
                continue
            st.markdown(
                f"""
                <div class="panel-card battle">
                  <div class="card-kicker">SCHEDULED ENGAGEMENT</div>
                  <div class="card-title">{esc(war.get("name", "Clan War"))}</div>
                  <div class="card-copy">Start · {esc(display_datetime(war.get("start_at")))}<br>
                  End · {esc(display_datetime(war.get("end_at")))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        empty_state("NO WAR WINDOWS", "No upcoming Clan War schedule has been entered.")


# ---------------------------------------------------------------------------
# Page: Upgrade Planner
# ---------------------------------------------------------------------------

elif page == nav_options[2]:
    st.markdown('<div class="page-kicker">VILLAGE INTELLIGENCE / 02</div><div class="page-title">THE UPGRADE FORGE</div><div class="page-desc">Economy-aware construction and laboratory planning.</div>', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="warning-note"><b>RULE ENGINE NOT CONNECTED YET.</b> The interface is ready, but this repository
        does not contain an upgrade catalogue with verified costs, durations, prerequisites or target levels.
        S.C.O.U.T. will not guess which upgrades are affordable.</div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Idle builders", builders.get("available", "—"))
    c2.metric("Gold available", number(resources.get("gold")))
    c3.metric("Elixir available", number(resources.get("elixir")))
    left, right = st.columns([1, 1], gap="large")
    with left:
        panel("BUILDER PRIORITY", "What the current state tells us")
        if int(builders.get("available", 0) or 0) > 0:
            st.markdown(
                f"""
                <div class="panel-card">
                  <div class="card-kicker">CAPACITY SIGNAL</div>
                  <div class="mini-value">{esc(builders.get("available", 0))} BUILDER(S) IDLE</div>
                  <div class="card-copy">The local state reports idle construction capacity. A specific building cannot
                  be recommended until candidate upgrades, costs and prerequisites are supplied.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown('<div class="panel-card"><div class="card-title">No idle builder reported</div><div class="card-copy">All builders appear occupied according to the current state.</div></div>', unsafe_allow_html=True)
    with right:
        panel("RESEARCH PRIORITY", "Laboratory readiness", "purple")
        if laboratory.get("available"):
            lab_message = "Laboratory marked available. Research options and costs are not yet supplied."
        else:
            lab_message = f"Research is recorded as active: {laboratory.get('current_upgrade', 'upgrade not specified')}."
        st.markdown(
            f'<div class="panel-card ai"><div class="card-kicker">LABORATORY SIGNAL</div>'
            f'<div class="card-title">{"Available" if laboratory.get("available") else "Occupied"}</div>'
            f'<div class="card-copy">{esc(lab_message)}</div></div>',
            unsafe_allow_html=True,
        )
    panel("RECOMMENDATION INPUTS REQUIRED", "Needed before the economy agent can rank affordable upgrades")
    missing = [
        ("Upgrade catalogue", "Candidate building, troop, spell and hero upgrades with level transitions."),
        ("Verified upgrade costs", "Gold, Elixir or Dark Elixir cost for each candidate."),
        ("Upgrade durations", "Duration per candidate so projected completion can be calculated."),
        ("Prerequisites and restrictions", "Town Hall requirements, builder/lab requirements and other blockers."),
        ("Player confirmation", "Confirm the imported balances and select which recommendations to consider."),
    ]
    for title, description in missing:
        st.markdown(
            f'<div class="recommendation-card"><div class="recommendation-index">◇</div>'
            f'<div class="recommendation-main"><div class="recommendation-title">{esc(title)}</div>'
            f'<div class="recommendation-reason">{esc(description)}</div></div>{status_pill("REQUIRED", "neutral")}</div>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Page: War Scheduler
# ---------------------------------------------------------------------------

elif page == nav_options[3]:
    st.markdown('<div class="page-kicker">VILLAGE INTELLIGENCE / 03</div><div class="page-title">WAR ROOM SCHEDULER</div><div class="page-desc">Compare recorded hero upgrade finish times against known Clan War windows.</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="warning-note"><b>SCHEDULE CHECK:</b> This is a local timestamp comparison, not a live game check. '
        'A “clear” result means the recorded completion time is before the recorded war start; verify the source data before acting.</div>',
        unsafe_allow_html=True,
    )
    if not wars:
        empty_state("NO WAR SCHEDULE", "Enter a war start_at and end_at timestamp in data/village_state.json to run conflict checks.")
    else:
        for war_idx, war in enumerate(wars, start=1):
            if not isinstance(war, dict):
                continue
            war_start = parse_datetime(war.get("start_at"))
            war_end = parse_datetime(war.get("end_at"))
            panel(f"WAR WINDOW {war_idx} · {war.get('name', 'CLAN WAR')}", "Hero availability projection", "red")
            if not war_start or not war_end:
                st.markdown('<div class="conflict-card alert"><div class="conflict-title">War timing incomplete</div><div class="conflict-copy">Both valid start_at and end_at values are required to assess hero conflicts.</div></div>', unsafe_allow_html=True)
                continue
            st.markdown(
                f'<div class="panel-card battle"><div class="card-title">{esc(war.get("name", "Clan War"))}</div>'
                f'<div class="card-copy">Start · {esc(display_datetime(war.get("start_at")))}<br>'
                f'End · {esc(display_datetime(war.get("end_at")))}</div></div>',
                unsafe_allow_html=True,
            )
            if not heroes:
                empty_state("NO HERO DATA", "Hero upgrade states are missing; conflict status cannot be assessed.")
            for hero in heroes:
                if not isinstance(hero, dict):
                    continue
                hero_name = hero.get("name", "Unknown hero")
                if not hero.get("upgrading"):
                    result, kind, detail = "NO CONFLICT RECORDED", "good", "The local state marks this hero as not upgrading."
                else:
                    finish = parse_datetime(hero.get("completion_at"))
                    if not finish:
                        result, kind, detail = "TIMING UNKNOWN", "medium", "Hero is marked upgrading, but no valid completion timestamp is available."
                    elif finish <= war_start:
                        result, kind, detail = "PROJECTED CLEAR BEFORE WAR", "good", f"Recorded finish: {display_datetime(hero.get('completion_at'))}. This is before the war start."
                    elif finish <= war_end:
                        result, kind, detail = "POTENTIAL WAR CONFLICT", "high", f"Recorded finish: {display_datetime(hero.get('completion_at'))}. The upgrade overlaps the start of the war window."
                    else:
                        result, kind, detail = "WAR WINDOW OVERLAP", "high", f"Recorded finish: {display_datetime(hero.get('completion_at'))}. The upgrade extends beyond the recorded war end."
                alert_class = " alert" if kind == "high" else ""
                st.markdown(
                    f'<div class="conflict-card{alert_class}"><div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">'
                    f'<div class="conflict-title">{esc(hero_name)} · Lvl {esc(hero.get("level", "—"))}</div>{status_pill(result, kind)}</div>'
                    f'<div class="conflict-copy">{esc(detail)}</div></div>',
                    unsafe_allow_html=True,
                )
    st.markdown(
        """
        <div class="panel-card ai">
          <div class="card-kicker" style="color:#c6a1fa;">SCHEDULER POLICY</div>
          <div class="card-title">Recommend, never execute.</div>
          <div class="card-copy">The scheduler can suggest an alternative upgrade window once the player confirms
          war timing and hero priorities. It will never start, cancel or accelerate an in-game upgrade.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Page: Intelligence Reports
# ---------------------------------------------------------------------------

elif page == nav_options[4]:
    st.markdown('<div class="page-kicker">VILLAGE INTELLIGENCE / 04</div><div class="page-title">INTELLIGENCE DISPATCHES</div><div class="page-desc">Prioritized recommendations, reasons and data-quality signals.</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="warning-note"><b>DATA PROVENANCE:</b> {esc(source_copy)} Confidence and evidence fields are only shown when supplied by an agent.</div>', unsafe_allow_html=True)
    if recommendations:
        for index, item in enumerate(recommendations, start=1):
            if not isinstance(item, dict):
                continue
            render_recommendation(item, index)
            confidence = item.get("confidence")
            evidence = item.get("evidence")
            details = [f"Confidence: {esc(confidence) if confidence is not None else 'Not supplied'}"]
            if evidence:
                details.append("Evidence: " + (esc("; ".join(str(x) for x in evidence)) if isinstance(evidence, list) else esc(evidence)))
            else:
                details.append("Evidence: Not supplied")
            st.markdown(f'<div class="queue-time" style="padding:0 12px 9px 54px;">{" · ".join(details)}</div>', unsafe_allow_html=True)
    else:
        empty_state("NO DISPATCHES", "No recommendation records were found in the local state.")
    st.markdown(
        """
        <div class="panel-card">
          <div class="card-kicker">PLAYER APPROVAL GATE</div>
          <div class="card-title">Nothing is executed from this report.</div>
          <div class="card-copy">Recommendations are read-only. Approval and action tracking will be added after
          the shared agent contract is agreed with the orchestration lead.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


st.markdown(
    f'<div class="footer-line">STATE SOURCE: {esc(meta.get("source", "unspecified"))} · '
    f'LAST UPDATED: {esc(meta.get("updated_at") or "NOT RECORDED")} · '
    'LOCAL RECOMMENDATIONS ONLY · NO GAME-CLIENT CONTROL</div>',
    unsafe_allow_html=True,
)
