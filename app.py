"""S.C.O.U.T. — playful fantasy village command center.

Uses local JSON only. No game-client automation or fabricated player statistics.
"""
from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).parent
STATE_FILE = ROOT / "data" / "village_state.json"

st.set_page_config(
    page_title="S.C.O.U.T. | Kingdom Command",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else "—"))


def load_state() -> dict[str, Any]:
    try:
        with STATE_FILE.open("r", encoding="utf-8") as file:
            value = json.load(file)
    except FileNotFoundError:
        st.error(f"Missing village state: {STATE_FILE}")
        st.stop()
    except (OSError, json.JSONDecodeError) as exc:
        st.error(f"Could not read village state: {exc}")
        st.stop()
    if not isinstance(value, dict):
        st.error("Village state must contain a JSON object.")
        st.stop()
    return value


def fmt(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone() if parsed.tzinfo else parsed.astimezone()
    except ValueError:
        return None


def pretty_time(value: Any) -> str:
    parsed = parse_time(value)
    return parsed.strftime("%a, %d %b · %I:%M %p") if parsed else "Not recorded"


def timer(value: Any) -> str:
    parsed = parse_time(value)
    if not parsed:
        return "Timer unavailable"
    secs = int((parsed - datetime.now().astimezone()).total_seconds())
    if secs <= 0:
        return "Time passed · verify state"
    days, rem = divmod(secs, 86400)
    hrs, rem = divmod(rem, 3600)
    mins = rem // 60
    if days:
        return f"{days}d {hrs}h {mins}m left"
    if hrs:
        return f"{hrs}h {mins}m left"
    return f"{mins}m left"


def provenance(meta: dict[str, Any]) -> tuple[str, str]:
    source = str(meta.get("source", "unspecified")).lower()
    if source == "sample":
        return "DEMO KINGDOM", "Sample values · replace with your own village state"
    if source in {"manual", "player", "player_entered", "manual_entry"}:
        return "PLAYER ENTERED", "Manually entered · not independently verified"
    if source in {"verified", "game_verified"}:
        return "VERIFIED INPUT", "Source is marked verified in local state"
    return "SOURCE UNKNOWN", "The local JSON does not specify data provenance"


def svg_coin(kind: str) -> str:
    shapes = {
        "gold": '<svg viewBox="0 0 64 64"><defs><linearGradient id="coinG" x2="1" y2="1"><stop stop-color="#fff5bd"/><stop offset=".45" stop-color="#f6bf42"/><stop offset="1" stop-color="#9b5c15"/></linearGradient></defs><circle cx="32" cy="32" r="26" fill="url(#coinG)" stroke="#ffe5a0" stroke-width="3"/><circle cx="32" cy="32" r="19" fill="none" stroke="#a3671f" stroke-width="2"/><path d="M40 20c-4-5-17-3-17 4 0 9 19 5 19 14 0 8-12 12-21 5m11-30v40" fill="none" stroke="#8d5519" stroke-width="4" stroke-linecap="round"/></svg>',
        "elixir": '<svg viewBox="0 0 64 64"><defs><linearGradient id="elixirG" x2="1" y2="1"><stop stop-color="#ffd9ff"/><stop offset=".5" stop-color="#be62e7"/><stop offset="1" stop-color="#57217b"/></linearGradient></defs><path d="M23 6h18v11l6 8v27c0 5-4 8-9 8H26c-5 0-9-3-9-8V25l6-8z" fill="url(#elixirG)" stroke="#f6d7ff" stroke-width="3"/><path d="M20 35h25v16c0 4-4 6-8 6h-9c-4 0-8-2-8-6z" fill="#f6d7ff" opacity=".32"/><path d="M25 6h14" stroke="#fff" stroke-width="4" stroke-linecap="round"/></svg>',
        "dark": '<svg viewBox="0 0 64 64"><defs><linearGradient id="darkG" x2="1" y2="1"><stop stop-color="#e4edff"/><stop offset=".45" stop-color="#8494b5"/><stop offset="1" stop-color="#303a52"/></linearGradient></defs><path d="M32 5C23 19 13 30 13 42a19 19 0 0 0 38 0C51 30 41 19 32 5z" fill="url(#darkG)" stroke="#dbe6fa" stroke-width="2.5"/><path d="M22 43c3 8 13 11 20 5" fill="none" stroke="#f3f7ff" stroke-width="3" stroke-linecap="round" opacity=".7"/></svg>',
    }
    return shapes[kind]


def king_art() -> str:
    return """<svg viewBox="0 0 380 300" class="king-art" aria-label="Original fantasy king artwork">
    <defs>
      <linearGradient id="cape" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#c33f30"/><stop offset="1" stop-color="#531b19"/></linearGradient>
      <linearGradient id="armor" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#ffe39a"/><stop offset=".4" stop-color="#b77b32"/><stop offset="1" stop-color="#58351f"/></linearGradient>
      <linearGradient id="skin" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#f2c28a"/><stop offset="1" stop-color="#a95e39"/></linearGradient>
      <radialGradient id="moon"><stop stop-color="#ffe5a4" stop-opacity=".5"/><stop offset="1" stop-color="#f2b544" stop-opacity="0"/></radialGradient>
    </defs>
    <circle cx="245" cy="124" r="139" fill="url(#moon)"/>
    <g opacity=".45" fill="#1a1210"><path d="M0 232h380v68H0z"/><path d="M12 232v-53h12v-30h14v30h10v53m235 0v-75h13v-35h15v35h13v75m28 0v-45h12v-24h16v24h9v45"/></g>
    <g stroke="#e0af5e" stroke-width="2" opacity=".4" fill="none"><path d="M196 39l22-22 22 22-22 22z"/><circle cx="218" cy="39" r="48"/><path d="M218 0v11m0 56v11m-66-39h18m96 0h18"/></g>
    <ellipse cx="220" cy="285" rx="110" ry="13" fill="#100b09" opacity=".65"/>
    <path d="M102 284q2-104 61-134h111q62 37 64 134z" fill="url(#cape)" stroke="#d9a34d" stroke-width="4"/>
    <path d="M142 284l13-95 65-36 61 36 15 95z" fill="url(#armor)" stroke="#f6d58e" stroke-width="4"/>
    <path d="M184 166l-9 36 45 39 47-39-10-36z" fill="#4b3122" stroke="#f1ce83" stroke-width="3"/>
    <path d="M190 197l30-18 31 18-31 28z" fill="#e7b54f" stroke="#fff0b0" stroke-width="3"/>
    <path d="M177 95q-2-69 45-75 51 6 48 76l-10 67q-18 27-39 27-31 0-41-29z" fill="url(#skin)" stroke="#f7d3a7" stroke-width="3"/>
    <path d="M166 101q-18-77 54-91 69 13 65 92-20-33-50-51-29 38-69 50z" fill="#5a2d1a" stroke="#a96835" stroke-width="4"/>
    <path d="M179 96q-6-58 44-68 50 10 50 67l-16-22-32-20-29 28z" fill="#d89d35" stroke="#ffe1a0" stroke-width="4"/>
    <path d="M177 56l-17-38 35 18 12-32 21 31 34-18-13 40" fill="#d5a03b" stroke="#ffe4a1" stroke-width="4" stroke-linejoin="round"/>
    <path d="M191 113h17m28 0h17" stroke="#2f1b12" stroke-width="6" stroke-linecap="round"/>
    <path d="M207 151q15 10 29 0" fill="none" stroke="#772c20" stroke-width="5" stroke-linecap="round"/>
    <path d="M190 132q-2 16 13 20m42-20q2 16-13 20" fill="none" stroke="#82442b" stroke-width="4"/>
    <path d="M198 185v20m43-20v20" stroke="#fce4a6" stroke-width="4"/>
    <g transform="translate(310 105) rotate(12)"><path d="M0 0l10-11 10 11-10 80z" fill="#d9e4ee" stroke="#fff" stroke-width="3"/><path d="M-3 10h26M10 80v23" stroke="#b98238" stroke-width="8" stroke-linecap="round"/><path d="M10-18v-18" stroke="#fff0bd" stroke-width="2"/></g>
    <path d="M115 186l-25-21 18-15 30 28" fill="#b87c36" stroke="#ffdd91" stroke-width="4"/>
    <circle cx="119" cy="168" r="15" fill="#e7bf67" stroke="#fff0b7" stroke-width="3"/>
    </svg>"""


def wizard_art() -> str:
    return """<svg viewBox="0 0 180 190" class="wizard-art" aria-label="Original fantasy wizard advisor">
    <defs><linearGradient id="wizardRobe" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#b27af2"/><stop offset="1" stop-color="#3e235e"/></linearGradient><linearGradient id="wizardOrb" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#fff"/><stop offset=".5" stop-color="#c991ff"/><stop offset="1" stop-color="#672ba1"/></linearGradient></defs>
    <circle cx="91" cy="93" r="81" fill="#a66be5" opacity=".09"/><circle cx="91" cy="93" r="67" stroke="#c99cff" stroke-dasharray="3 7" fill="none" opacity=".55"/>
    <path d="M29 183q7-62 38-80h51q34 21 37 80z" fill="url(#wizardRobe)" stroke="#dbbdff" stroke-width="3"/>
    <path d="M58 82q-4-47 33-51 39 4 38 53l-8 43H67z" fill="#d79b71" stroke="#f5c79f" stroke-width="3"/>
    <path d="M48 77q-8-65 44-69 53 7 47 72-16-37-49-47-17 30-42 44z" fill="#dfd9ec" stroke="#fff" stroke-width="3"/>
    <path d="M58 103q25 31 66 0l-9 35q-23 19-47 0z" fill="#e8e0ee"/>
    <path d="M72 91h12m19 0h12" stroke="#4b315a" stroke-width="4" stroke-linecap="round"/><path d="M84 111q8 6 16 0" fill="none" stroke="#864b72" stroke-width="3" stroke-linecap="round"/>
    <path d="M91 10V0m-10 15h20" stroke="#ffe5ac" stroke-width="3" stroke-linecap="round"/>
    <circle cx="145" cy="121" r="18" fill="url(#wizardOrb)" stroke="#f0d8ff" stroke-width="3"/><path d="M145 96v-8m0 66v-8m-26-25h-8m76 0h-8" stroke="#dcb7ff" stroke-width="2"/>
    <path d="M138 116q8-13 14 0t-14 15" fill="none" stroke="#fff" stroke-width="2.5"/>
    </svg>"""


def status_pill(text: str, tone: str = "neutral") -> str:
    return f'<span class="pill {esc(tone)}">{esc(text)}</span>'


def title_block(kicker: str, title: str, detail: str = "", color: str = "gold") -> None:
    detail_html = f'<div class="section-note">{esc(detail)}</div>' if detail else ""
    st.markdown(
        f'<div class="section-heading"><span class="section-gem {esc(color)}"></span>'
        f'<div><div class="section-kicker">{esc(kicker)}</div><div class="section-title">{esc(title)}</div>{detail_html}</div></div>',
        unsafe_allow_html=True,
    )


def resource_tile(kind: str, title: str, amount: Any, capacity: Any = None) -> None:
    if capacity is not None:
        try:
            percent = max(0.0, min(100.0, float(amount) / float(capacity) * 100))
            bar = f'<div class="storage-track"><div class="storage-fill {kind}" style="width:{percent:.1f}%"></div></div><div class="storage-meta"><span>{percent:.0f}% USED</span><span>CAPACITY {fmt(capacity)}</span></div>'
        except (TypeError, ValueError, ZeroDivisionError):
            bar = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT PROVIDED</span></div>'
    else:
        bar = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT PROVIDED</span></div>'
    st.markdown(
        f'<div class="resource-tile {kind}"><div class="resource-top">{svg_coin(kind)}<span>{esc(title)}</span>{status_pill("LOCAL", "neutral")}</div>'
        f'<div class="resource-amount">{fmt(amount)}</div>{bar}</div>',
        unsafe_allow_html=True,
    )


def empty_panel(title: str, detail: str, symbol: str = "✧") -> None:
    st.markdown(
        f'<div class="empty-panel"><div class="empty-symbol">{esc(symbol)}</div><div class="empty-title">{esc(title)}</div><div class="empty-detail">{esc(detail)}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Theme CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@500;600;700;800&family=Inter:wght@400;500;600;700;800&family=Rajdhani:wght@500;600;700&display=swap');
    :root{--night:#17110f;--timber:#30211b;--gold:#f2b544;--red:#b83227;--purple:#874bdb;--green:#54c878;--cream:#f6f0e6;--muted:#b8aa9b;--edge:rgba(242,181,68,.22)}
    html,body,[class*="css"]{font-family:Inter,Arial,sans-serif}
    .stApp{color:var(--cream);background:radial-gradient(ellipse at 82% 0%,rgba(135,75,219,.12),transparent 25%),radial-gradient(ellipse at 4% 10%,rgba(184,50,39,.12),transparent 23%),linear-gradient(145deg,#17110f,#1e1511 58%,#100c0a)}
    [data-testid="stHeader"]{background:transparent}[data-testid="stToolbar"]{right:1rem}
    .block-container{max-width:1580px;padding:1rem 2rem 2.5rem}
    [data-testid="stSidebar"]{background:repeating-linear-gradient(0deg,rgba(255,255,255,.012) 0,rgba(255,255,255,.012) 1px,transparent 1px,transparent 5px),linear-gradient(180deg,#261a15,#1b1310);border-right:1px solid rgba(242,181,68,.25)}
    [data-testid="stSidebar"]>div:first-child{padding-top:1.1rem}
    [data-testid="stSidebar"] .stRadio>label{font-size:.61rem;color:#c9b598;letter-spacing:.18em;font-weight:800;text-transform:uppercase}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"]{gap:.32rem}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label{border:1px solid rgba(242,181,68,.07);border-radius:9px;background:rgba(255,255,255,.025);padding:.55rem .68rem;margin:0;transition:all .18s ease}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:hover{background:rgba(242,181,68,.08);border-color:rgba(242,181,68,.45)}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:has(input:checked){background:linear-gradient(90deg,rgba(242,181,68,.2),rgba(242,181,68,.025));border-color:rgba(242,181,68,.5);box-shadow:inset 3px 0 #f2b544}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label p{color:#f0e0c9;font-size:.8rem;font-weight:650}
    .brandlock{display:flex;align-items:center;gap:10px;padding:0 0 1rem}.brandcrest{width:46px;height:48px;display:grid;place-items:center;background:linear-gradient(145deg,#ffe7a5,#d69a37 60%,#70471e);clip-path:polygon(50% 0,95% 15%,88% 70%,50% 100%,12% 70%,5% 15%);color:#28190d;font-size:1.35rem;filter:drop-shadow(0 4px 8px #090605)}.brandname{font:800 1rem Cinzel,Georgia,serif;letter-spacing:.14em;color:#fff0d3}.brandsub{font-size:.54rem;letter-spacing:.13em;color:#b8a184;text-transform:uppercase}
    .sideonline{border:1px solid rgba(84,200,120,.28);background:rgba(84,200,120,.07);border-radius:8px;padding:9px 10px;margin-top:.7rem}.sideonline b{display:block;font-size:.63rem;color:#8de5a4;letter-spacing:.13em}.sideonline span{font-size:.61rem;color:#b7a590}.sidebottom{border-top:1px solid rgba(242,181,68,.15);padding-top:12px;margin-top:13px;color:#8e7b68;font-size:.59rem;line-height:1.7}
    .topbar{display:flex;justify-content:space-between;align-items:center;gap:1rem;border-bottom:1px solid rgba(242,181,68,.22);padding:2px 0 13px;margin-bottom:13px}.topkicker{font-size:.58rem;font-weight:800;letter-spacing:.25em;color:#f2b544}.topname{font:800 1.22rem Cinzel,Georgia,serif;letter-spacing:.1em;color:#fff0d5}.topdesc{font-size:.64rem;color:#a9957e;margin-top:3px}.topbadges{display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}.topbadge{font-size:.55rem;letter-spacing:.08em;border:1px solid rgba(242,181,68,.22);background:rgba(48,33,27,.85);border-radius:6px;padding:6px 8px;color:#d8c7ad}.topbadge.good{color:#8de1a2;border-color:rgba(84,200,120,.35)}.topbadge.gold{color:#f6cc75;border-color:rgba(242,181,68,.42)}
    .resource-tile{border:1px solid rgba(242,181,68,.28);border-radius:12px;background:linear-gradient(145deg,#49301f,#261a15);padding:12px 14px 10px;min-height:106px;box-shadow:0 7px 20px rgba(0,0,0,.18);position:relative;overflow:hidden}.resource-tile:after{content:"";position:absolute;width:84px;height:84px;right:-28px;top:-31px;border:1px solid rgba(255,255,255,.06);border-radius:22px;transform:rotate(38deg)}.resource-top{display:flex;align-items:center;gap:7px;color:#c8b79e;font-size:.62rem;letter-spacing:.13em;font-weight:800}.resource-top svg{width:25px;height:25px;filter:drop-shadow(0 2px 3px #130d09)}.resource-top .pill{margin-left:auto}.resource-amount{font:700 1.8rem Rajdhani,sans-serif;color:#ffdfa0;line-height:1.15;margin-top:3px}.resource-tile.elixir{border-color:rgba(175,106,219,.32)}.resource-tile.elixir .resource-amount{color:#e0b4ff}.resource-tile.dark{border-color:rgba(124,145,178,.3)}.resource-tile.dark .resource-amount{color:#bdcbe3}.storage-track{height:5px;background:#1a120f;border-radius:9px;margin-top:8px;overflow:hidden}.storage-fill{height:100%;background:linear-gradient(90deg,#a7681d,#ffe18c);border-radius:9px}.storage-fill.elixir{background:linear-gradient(90deg,#6730a0,#e5baff)}.storage-fill.dark{background:linear-gradient(90deg,#44516b,#c3d3eb)}.storage-meta{display:flex;justify-content:space-between;color:#927e69;font-size:.48rem;letter-spacing:.09em;margin-top:5px}
    .section-heading{display:flex;align-items:center;gap:9px;margin:1.14rem 0 .64rem}.section-gem{width:8px;height:8px;transform:rotate(45deg);background:#f2b544;box-shadow:0 0 12px rgba(242,181,68,.6);flex:none}.section-gem.purple{background:#af7bed;box-shadow:0 0 12px rgba(135,75,219,.7)}.section-gem.red{background:#df5747;box-shadow:0 0 12px rgba(184,50,39,.7)}.section-kicker{font-size:.53rem;color:#bf9657;letter-spacing:.18em;font-weight:800}.section-title{font:700 .84rem Cinzel,Georgia,serif;color:#f1e1ca;letter-spacing:.07em}.section-note{font-size:.59rem;color:#988572;margin-top:2px}
    .welcome{position:relative;overflow:hidden;border:1px solid rgba(242,181,68,.44);border-radius:15px;min-height:237px;background:radial-gradient(ellipse at 80% 55%,rgba(197,137,54,.24),transparent 31%),linear-gradient(105deg,#513523 0%,#322119 50%,#1e1512 100%);box-shadow:inset 0 1px rgba(255,255,255,.07),0 14px 32px rgba(0,0,0,.25)}
    .welcome:before{content:"";position:absolute;inset:0;opacity:.22;background:repeating-linear-gradient(135deg,transparent 0 16px,rgba(255,225,164,.13) 17px,transparent 18px 34px);mask-image:linear-gradient(90deg,black,transparent 92%)}
    .welcome:after{content:"";position:absolute;right:20%;top:-80px;width:230px;height:230px;border:1px solid rgba(242,181,68,.18);border-radius:50%;box-shadow:0 0 0 18px rgba(242,181,68,.025),0 0 0 42px rgba(242,181,68,.018)}
    .welcome-copy{position:relative;z-index:2;padding:22px 25px;width:68%}.welcome-kicker{font-size:.57rem;letter-spacing:.23em;font-weight:800;color:#f2c46d}.welcome-title{font:800 clamp(1.35rem,2.2vw,2.15rem) Cinzel,Georgia,serif;line-height:1.14;color:#fff0d8;margin:.42rem 0}.welcome-description{font-size:.67rem;color:#c9b69c;line-height:1.62;max-width:520px}.welcome-tags{display:flex;gap:7px;flex-wrap:wrap;margin-top:14px}.welcome-art{position:absolute;right:-2px;bottom:-6px;width:40%;max-width:360px;z-index:1;filter:drop-shadow(0 8px 13px rgba(0,0,0,.55));animation:heroFloat 5s ease-in-out infinite}.king-art{width:100%;height:auto;max-height:265px}.welcome-flag{position:absolute;top:13px;right:14px;color:rgba(255,226,161,.25);font:700 .52rem Cinzel,serif;letter-spacing:.18em;z-index:3}
    @keyframes heroFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}
    .gamepanel{height:100%;border:1px solid rgba(242,181,68,.19);border-radius:12px;background:linear-gradient(145deg,rgba(62,42,31,.96),rgba(33,23,19,.98));padding:13px 14px;box-shadow:0 8px 21px rgba(0,0,0,.16)}.gamepanel.purple{border-color:rgba(163,103,224,.49);background:radial-gradient(circle at 95% 0%,rgba(135,75,219,.19),transparent 46%),linear-gradient(145deg,#3c2847,#24191f)}.gamepanel.red{border-color:rgba(184,50,39,.4)}.panel-tag{font-size:.53rem;color:#c8a061;letter-spacing:.16em;font-weight:800}.panel-title{font:700 .84rem Cinzel,Georgia,serif;color:#f3e1c6;margin:.35rem 0}.panel-copy{font-size:.62rem;color:#b7a58e;line-height:1.58}.aiwrap{display:flex;align-items:center;gap:8px}.wizard{width:116px;min-width:96px;filter:drop-shadow(0 4px 8px rgba(0,0,0,.35));animation:heroFloat 6s ease-in-out infinite}.wizard-art{width:100%;height:auto;max-height:169px}.aikicker{font-size:.52rem;color:#d4b0ff;font-weight:800;letter-spacing:.15em}.aiquote{font:700 .83rem Cinzel,Georgia,serif;color:#f8eaff;margin:.36rem 0}.aibody{font-size:.61rem;color:#c4afd2;line-height:1.5}
    .pill{display:inline-block;border-radius:30px;padding:4px 7px;font-size:.49rem;font-weight:800;letter-spacing:.09em;white-space:nowrap}.pill.high{color:#ffb5ab;border:1px solid rgba(184,50,39,.45);background:rgba(184,50,39,.16)}.pill.medium{color:#f4d184;border:1px solid rgba(242,181,68,.32);background:rgba(242,181,68,.12)}.pill.good{color:#8fe1a4;border:1px solid rgba(84,200,120,.33);background:rgba(84,200,120,.1)}.pill.neutral{color:#c8b9a6;border:1px solid rgba(255,255,255,.13);background:rgba(255,255,255,.05)}
    .ministat{background:rgba(10,8,7,.24);border:1px solid rgba(242,181,68,.15);border-radius:8px;padding:9px}.ministat-value{font:700 1.43rem Rajdhani,sans-serif;color:#f3cc7b}.ministat-label{font-size:.49rem;color:#a8957e;letter-spacing:.1em;margin-top:2px}.ministat-note{font-size:.53rem;color:#887664;margin-top:2px}
    .quad{border:1px solid rgba(242,181,68,.18);border-radius:11px;background:linear-gradient(145deg,#3a2920,#241a16);padding:12px;min-height:126px;position:relative;overflow:hidden;transition:transform .2s,border-color .2s,box-shadow .2s}.quad:hover{transform:translateY(-4px);border-color:rgba(242,181,68,.55);box-shadow:0 10px 24px rgba(0,0,0,.23)}.quad.red{border-color:rgba(184,50,39,.34)}.quad.purple{border-color:rgba(135,75,219,.36)}.quad-icon{font-size:1.15rem}.quad-kicker{font-size:.5rem;color:#bd9a65;letter-spacing:.14em;font-weight:800;margin-top:7px}.quad-value{font:700 1.48rem Rajdhani,sans-serif;color:#f4d18b;margin-top:3px}.quad-title{font-size:.62rem;color:#e9d9c2;font-weight:700}.quad-note{font-size:.55rem;color:#a08b75;line-height:1.4;margin-top:4px}
    .feeditem{display:flex;gap:9px;padding:9px 0;border-bottom:1px solid rgba(242,181,68,.12)}.feeditem:last-child{border-bottom:0}.feedicon{width:28px;height:28px;display:grid;place-items:center;border-radius:8px;background:rgba(242,181,68,.12);color:#f2c56d;border:1px solid rgba(242,181,68,.2);flex:none}.feedname{font-size:.63rem;color:#f0e0c8;font-weight:700}.feedcopy{font-size:.56rem;color:#a8947f;line-height:1.5;margin-top:3px}.builderline{display:flex;align-items:center;gap:9px;padding:9px 0;border-bottom:1px solid rgba(242,181,68,.11)}.builderline:last-child{border-bottom:0}.buildermark{width:29px;height:29px;border-radius:8px;display:grid;place-items:center;background:rgba(242,181,68,.13);color:#f1c66f;border:1px solid rgba(242,181,68,.22);flex:none}.builderdetail{flex:1;min-width:0}.buildername{font-size:.62rem;color:#f0e1cd;font-weight:700}.builderfinish{font-size:.53rem;color:#9e8b76;margin-top:3px}.buildertimer{font:700 .72rem Rajdhani,sans-serif;color:#efc66f;text-align:right;max-width:105px}.hero-mini{display:flex;align-items:center;gap:9px;padding:8px 0;border-bottom:1px solid rgba(242,181,68,.11)}.hero-mini:last-child{border-bottom:0}.hero-badge{width:33px;height:33px;display:grid;place-items:center;border-radius:50%;background:linear-gradient(145deg,#b47734,#402619);border:1px solid #e9bd68;color:#fff0c4;font:700 .76rem Cinzel,serif;flex:none}.heroname{font-size:.61rem;color:#f0dfc8;font-weight:700}.herostate{font-size:.53rem;color:#a8917b;margin-top:3px}
    .empty-panel{padding:17px 12px;text-align:center;background:rgba(48,33,27,.38);border:1px dashed rgba(242,181,68,.25);border-radius:10px}.empty-symbol{font-size:1.25rem;color:#d5a951}.empty-title{font:700 .69rem Cinzel,Georgia,serif;color:#ead8bd;margin:.3rem 0}.empty-detail{font-size:.57rem;color:#9f8c78;line-height:1.5}
    .warning{border-left:3px solid #e1ab48;background:rgba(242,181,68,.075);border-radius:0 8px 8px 0;padding:9px 11px;color:#c4b092;font-size:.59rem;line-height:1.5;margin:.5rem 0 .8rem}.conflict{border:1px solid rgba(242,181,68,.18);border-radius:9px;background:rgba(48,33,27,.7);padding:10px 11px;margin-bottom:7px}.conflict.alert{border-color:rgba(184,50,39,.5);background:rgba(77,30,24,.4)}.conflictname{font-size:.63rem;font-weight:700;color:#f2e2cb}.conflictcopy{font-size:.56rem;color:#aa9782;margin-top:4px;line-height:1.5}
    .footer{border-top:1px solid rgba(242,181,68,.14);padding-top:10px;margin-top:1.5rem;color:#82705e;font-size:.5rem;letter-spacing:.07em}
    @media(max-width:850px){.block-container{padding-left:1rem;padding-right:1rem}.welcome-art{opacity:.36;width:48%}.welcome-copy{width:92%}.topbar{align-items:flex-start;flex-direction:column}.topbadges{justify-content:flex-start}}
    @media(max-width:560px){.welcome-art{display:none}.welcome-copy{width:100%;padding:19px}.resource-tile{min-height:100px}.resource-amount{font-size:1.55rem}}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Read village state and build global navigation
# ---------------------------------------------------------------------------

state = load_state()
meta = state.get("meta") if isinstance(state.get("meta"), dict) else {}
player = state.get("player") if isinstance(state.get("player"), dict) else {}
resources = state.get("resources") if isinstance(state.get("resources"), dict) else {}
builders = state.get("builders") if isinstance(state.get("builders"), dict) else {}
laboratory = state.get("laboratory") if isinstance(state.get("laboratory"), dict) else {}
heroes = state.get("heroes") if isinstance(state.get("heroes"), list) else []
wars = state.get("wars") if isinstance(state.get("wars"), list) else []
recommendations = state.get("recommendations") if isinstance(state.get("recommendations"), list) else []
source_label, source_hint = provenance(meta)

player_name = player.get("name", "Chief")
town_hall = player.get("town_hall_level", "—")

pages = [
    "🏰  Kingdom Overview",
    "🏘️  Village Intelligence",
    "⚒️  Upgrade Workshop",
    "⚔️  War Planner",
    "✨  AI Dispatches",
    "🗺️  Battle Map",
]

with st.sidebar:
    st.markdown(
        '<div class="brandlock"><div class="brandcrest">⚔</div><div><div class="brandname">S.C.O.U.T.</div>'
        '<div class="brandsub">Strategic Clash Operations</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="section-kicker" style="margin:0 0 8px 3px">PICK YOUR COMMAND</div>', unsafe_allow_html=True)
    page = st.radio("Command navigation", pages, label_visibility="collapsed")
    st.markdown(
        '<div class="sideonline"><b>● KEEP IS ACTIVE</b><span>Local village file loaded · no cloud required</span></div>'
        '<div class="sidebottom">🛡 VILLAGE INTELLIGENCE<br>Economy & upgrade planning<br><br>'
        '👁 BATTLE INTELLIGENCE<br>Computer vision connection pending<br><br>'
        '⚖ CHIEF’S RULE<br>Advice only · You approve every move</div>',
        unsafe_allow_html=True,
    )

st.markdown(
    f'<div class="topbar"><div><div class="topkicker">MULTI-AGENT HYBRID AI WAR ROOM</div>'
    f'<div class="topname">KINGDOM COMMAND</div><div class="topdesc">Welcome to your strategic keep · Plan wisely, Chief.</div></div>'
    f'<div class="topbadges"><span class="topbadge good">● LOCAL SYSTEM</span><span class="topbadge gold">{esc(source_label)}</span>'
    f'<span class="topbadge">TH {esc(town_hall)} · {esc(player_name)}</span></div></div>',
    unsafe_allow_html=True,
)

# Resources appear in the top HUD on every page.
rc1, rc2, rc3 = st.columns(3, gap="small")
for col, kind, label, key in [
    (rc1, "gold", "GOLD", "gold"),
    (rc2, "elixir", "ELIXIR", "elixir"),
    (rc3, "dark", "DARK ELIXIR", "dark_elixir"),
]:
    with col:
        resource_tile(kind, label, resources.get(key), resources.get(f"{key}_capacity"))


# ---------------------------------------------------------------------------
# Kingdom Overview
# ---------------------------------------------------------------------------

if page == pages[0]:
    title_block("PLAYER OVERVIEW", "THE KINGDOM IS YOURS", "A living snapshot of your village")
    trophies = player.get("trophies")
    player_level = player.get("level")
    league = player.get("league")
    clan = player.get("clan")
    extra = "  ·  ".join(x for x in [
        f"Level {e(player_level)}" if player_level is not None else "",
        e(league) if league else "",
        f"{fmt(trophies)} trophies" if trophies is not None else "",
        f"Clan · {e(clan)}" if clan else "",
    ] if x) or "Player level · league · trophies · clan details not supplied"

    st.markdown(
        f'<div class="welcome"><div class="welcome-flag">CHIEF’S EDITION · S.C.O.U.T.</div>'
        f'<div class="welcome-copy"><div class="welcome-kicker">⚜ YOUR VILLAGE, YOUR LEGACY</div>'
        f'<div class="welcome-title">WELCOME BACK,<br>{e(player_name).upper()}!</div>'
        f'<div class="welcome-description">Your kingdom is ready for its next move. Check the builders, keep your heroes ready,'
        f' and let your strategist spot the opportunities hiding in your village.</div>'
        f'<div class="welcome-tags"><span class="topbadge gold">TOWN HALL {e(town_hall)}</span>'
        f'<span class="topbadge">{e(extra)}</span><span class="topbadge">{e(source_label)}</span></div></div>'
        f'<div class="welcome-art">{king_art()}</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="warning"><b>{e(source_label)}:</b> {e(source_hint)}. This is not a live game sync.</div>', unsafe_allow_html=True)

    available = builders.get("available")
    total = builders.get("total")
    try:
        occupied = max(0, int(total) - int(available)) if available is not None and total is not None else None
    except (TypeError, ValueError):
        occupied = None
    hero_down = sum(1 for h in heroes if isinstance(h, dict) and h.get("upgrading"))
    lab_ready = bool(laboratory.get("available"))

    title_block("THE ROYAL COUNCIL", "YOUR STRATEGY CREW", "A little advice goes a long way", "purple")
    ai_col, metrics_col = st.columns([1.08, .92], gap="medium")
    with ai_col:
        latest = next((r for r in recommendations if isinstance(r, dict)), None)
        ai_title = latest.get("title", "No urgent orders, Chief!") if latest else "Your strategist is warming up!"
        ai_copy = latest.get("reason", "No explanation supplied.") if latest else "Once the economy and war agents are connected, I’ll help you choose upgrades, avoid war clashes and put idle builders to work."
        st.markdown(
            f'<div class="gamepanel purple"><div class="aiwrap"><div class="wizard">{wizard_art()}</div>'
            f'<div><div class="aikicker">✦ THE GRAND STRATEGIST · AI COACH</div><div class="aiquote">{e(ai_title)}</div>'
            f'<div class="aibody">{e(ai_copy)}</div><div style="margin-top:9px">{status_pill("RECOMMENDATION LOADED" if latest else "READY FOR INTEGRATION", "medium" if latest else "neutral")}</div>'
            f'</div></div></div>',
            unsafe_allow_html=True,
        )
    with metrics_col:
        st.markdown(
            f'<div class="gamepanel"><div class="panel-tag">KINGDOM READINESS</div><div class="panel-title">How’s the village looking?</div>'
            f'<div style="display:grid;grid-template-columns:repeat(2,1fr);gap:7px;margin-top:10px">'
            f'<div class="ministat"><div class="ministat-value">{e(available if available is not None else "—")}/{e(total if total is not None else "—")}</div><div class="ministat-label">BUILDERS FREE</div></div>'
            f'<div class="ministat"><div class="ministat-value">{e(hero_down)}</div><div class="ministat-label">HEROES DOWN</div></div>'
            f'<div class="ministat"><div class="ministat-value">{e("READY" if lab_ready else "BUSY")}</div><div class="ministat-label">LAB STATUS</div></div>'
            f'<div class="ministat"><div class="ministat-value">{e(len(wars))}</div><div class="ministat-label">WAR RECORDS</div></div>'
            f'</div><div class="panel-copy" style="margin-top:9px">Status is derived from the local village file.</div></div>',
            unsafe_allow_html=True,
        )

    title_block("KINGDOM DASHBOARD", "THE FOUR CORNERS OF YOUR EMPIRE", "Tap a section in the command deck to dig deeper")
    q1, q2, q3, q4 = st.columns(4, gap="small")
    with q1:
        attack = player.get("performance", {}).get("attack_win_rate") if isinstance(player.get("performance"), dict) else None
        st.markdown(
            f'<div class="quad red"><div class="quad-icon">🏹</div><div class="quad-kicker">BATTLE RECORDS</div>'
            f'<div class="quad-value">{e(str(attack)+"%" if attack is not None else "—")}</div>'
            f'<div class="quad-title">Attack win rate</div><div class="quad-note">{"Player data provided" if attack is not None else "No attack history supplied"}</div></div>',
            unsafe_allow_html=True,
        )
    with q2:
        st.markdown(
            f'<div class="quad"><div class="quad-icon">🔨</div><div class="quad-kicker">BUILDER CREW</div>'
            f'<div class="quad-value">{e(str(occupied) if occupied is not None else "—")}</div>'
            f'<div class="quad-title">Builders working</div><div class="quad-note">{e(available if available is not None else "—")} available · {e(total if total is not None else "—")} total</div></div>',
            unsafe_allow_html=True,
        )
    with q3:
        st.markdown(
            f'<div class="quad purple"><div class="quad-icon">🧪</div><div class="quad-kicker">MAGIC LAB</div>'
            f'<div class="quad-value">{e("READY" if lab_ready else "BUSY")}</div>'
            f'<div class="quad-title">Research status</div><div class="quad-note">{e(laboratory.get("current_upgrade", "No current research supplied"))}</div></div>',
            unsafe_allow_html=True,
        )
    with q4:
        st.markdown(
            f'<div class="quad"><div class="quad-icon">🛡️</div><div class="quad-kicker">HERO GARRISON</div>'
            f'<div class="quad-value">{e(len(heroes))}</div>'
            f'<div class="quad-title">Heroes recorded</div><div class="quad-note">{e(hero_down)} marked as upgrading</div></div>',
            unsafe_allow_html=True,
        )

    lower_left, lower_right = st.columns([1.05, .95], gap="medium")
    with lower_left:
        title_block("THE BUILDERS’ GUILD", "WHAT’S UNDER CONSTRUCTION", "Countdowns from recorded completion times")
        active = builders.get("active_upgrades", [])
        if active:
            markup = '<div class="gamepanel">'
            for item in active:
                if not isinstance(item, dict):
                    continue
                markup += (
                    f'<div class="builderline"><div class="buildermark">⚒</div><div class="builderdetail">'
                    f'<div class="buildername">{e(item.get("name", "Unnamed upgrade"))}</div>'
                    f'<div class="builderfinish">Expected · {e(pretty_time(item.get("completion_at")))}</div></div>'
                    f'<div class="buildertimer">{e(timer(item.get("completion_at")))}</div></div>'
                )
            markup += "</div>"
            st.markdown(markup, unsafe_allow_html=True)
        else:
            empty_panel("THE WORKSHOP IS QUIET", "No active builder upgrades are listed in the local state.", "🔨")
    with lower_right:
        title_block("HERO HALL", "YOUR HEROES", "Current status from local state", "red")
        if heroes:
            markup = '<div class="gamepanel">'
            for hero in heroes:
                if not isinstance(hero, dict):
                    continue
                upgrading = bool(hero.get("upgrading"))
                markup += (
                    f'<div class="hero-mini"><div class="hero-badge">{e(str(hero.get("name", "H"))[:1])}</div>'
                    f'<div style="flex:1"><div class="heroname">{e(hero.get("name", "Unknown hero"))} · Lvl {e(hero.get("level", "—"))}</div>'
                    f'<div class="herostate">{e(timer(hero.get("completion_at")) if upgrading else "Not marked as upgrading")}</div></div>'
                    f'{status_pill("UPGRADING" if upgrading else "AVAILABLE", "medium" if upgrading else "good")}</div>'
                )
            markup += "</div>"
            st.markdown(markup, unsafe_allow_html=True)
        else:
            empty_panel("NO HEROES IN THE ROSTER", "Add hero levels and availability to village_state.json.", "🛡️")

    # Tiny activity log built only from actual recorded recommendations, wars and hero state.
    title_block("KEEP NOTICEBOARD", "LATEST INTELLIGENCE", "Updates available in your local data")
    notices: list[tuple[str, str, str]] = []
    for item in recommendations[:3]:
        if isinstance(item, dict):
            notices.append(("✦", str(item.get("title", "Recommendation")), str(item.get("reason", ""))))
    for war in wars[:2]:
        if isinstance(war, dict):
            notices.append(("⚔", str(war.get("name", "Clan War")), f"Starts · {pretty_time(war.get('start_at'))}"))
    if notices:
        for icon, title, copy in notices[:4]:
            st.markdown(
                f'<div class="feeditem"><div class="feedicon">{e(icon)}</div><div><div class="feedname">{e(title)}</div><div class="feedcopy">{e(copy)}</div></div></div>',
                unsafe_allow_html=True,
            )
    else:
        empty_panel("THE NOTICEBOARD IS EMPTY", "When agents report findings, they will show up here.")


# ---------------------------------------------------------------------------
# Village Intelligence
# ---------------------------------------------------------------------------

elif page == pages[1]:
    title_block("VILLAGE INTELLIGENCE", "YOUR VILLAGE, UNDER THE MICROSCOPE", "Resource bank · builders · lab · heroes · clan war")
    st.markdown(f'<div class="warning"><b>{e(source_label)}:</b> {e(source_hint)}. No live connection to the game.</div>', unsafe_allow_html=True)
    left, right = st.columns([1.02, .98], gap="medium")
    with left:
        title_block("CONSTRUCTION YARD", "BUILDER STATUS", "The crew and its jobs")
        b1, b2 = st.columns(2)
        b1.metric("Free builders", builders.get("available", "—"))
        b2.metric("Total builders", builders.get("total", "—"))
        active = builders.get("active_upgrades", [])
        if active:
            markup = '<div class="gamepanel">'
            for item in active:
                if isinstance(item, dict):
                    markup += f'<div class="builderline"><div class="buildermark">⚒</div><div class="builderdetail"><div class="buildername">{e(item.get("name"))}</div><div class="builderfinish">Finish · {e(pretty_time(item.get("completion_at")))}</div></div><div class="buildertimer">{e(timer(item.get("completion_at")))}</div></div>'
            markup += "</div>"
            st.markdown(markup, unsafe_allow_html=True)
        else:
            empty_panel("NO ACTIVE BUILDS", "Nothing is recorded in the builder queue.")
    with right:
        title_block("ARCANE LABORATORY", "RESEARCH CHAMBER", "Your current research", "purple")
        lab_available = bool(laboratory.get("available"))
        st.markdown(
            f'<div class="gamepanel purple"><div class="panel-tag">LAB STATUS</div><div class="panel-title">{e("READY FOR RESEARCH" if lab_available else "RESEARCH IN PROGRESS")}</div>'
            f'{status_pill("AVAILABLE" if lab_available else "BUSY", "good" if lab_available else "medium")}'
            f'<div class="panel-copy" style="margin-top:11px">Current task · {e(laboratory.get("current_upgrade", "Not supplied"))}<br>'
            f'Completion · {e(pretty_time(laboratory.get("completion_at")))}</div><div class="ministat-value" style="margin-top:8px">{e(timer(laboratory.get("completion_at")))}</div></div>',
            unsafe_allow_html=True,
        )
    title_block("HERO GARRISON", "MEET THE GUARDIANS", "Level and availability from your state", "red")
    if heroes:
        cols = st.columns(min(4, len(heroes)), gap="small")
        for idx, hero in enumerate(heroes):
            if not isinstance(hero, dict):
                continue
            with cols[idx % len(cols)]:
                upgrading = bool(hero.get("upgrading"))
                st.markdown(
                    f'<div class="gamepanel"><div class="hero-badge" style="width:42px;height:42px;font-size:1rem">{e(str(hero.get("name", "?"))[:1])}</div>'
                    f'<div class="panel-title">{e(hero.get("name", "Unknown hero"))}</div><div class="ministat-value">LVL {e(hero.get("level", "—"))}</div>'
                    f'{status_pill("UPGRADING" if upgrading else "AVAILABLE", "medium" if upgrading else "good")}'
                    f'<div class="panel-copy" style="margin-top:9px">{e(timer(hero.get("completion_at")) if upgrading else "No upgrade recorded")}</div></div>',
                    unsafe_allow_html=True,
                )
    else:
        empty_panel("NO HERO RECORDS", "Add hero names, levels and status to your JSON.")
    title_block("CLAN WAR CALENDAR", "UPCOMING ENGAGEMENTS", "The dates recorded in local state", "red")
    if wars:
        for war in wars:
            if isinstance(war, dict):
                st.markdown(
                    f'<div class="gamepanel red" style="margin-bottom:8px"><div class="panel-tag">CLAN WAR</div>'
                    f'<div class="panel-title">{e(war.get("name", "Clan War"))}</div>'
                    f'<div class="panel-copy">START · {e(pretty_time(war.get("start_at")))}<br>END · {e(pretty_time(war.get("end_at")))}</div></div>',
                    unsafe_allow_html=True,
                )
    else:
        empty_panel("NO WAR DATES", "No war schedule is recorded.")


# ---------------------------------------------------------------------------
# Upgrade Workshop
# ---------------------------------------------------------------------------

elif page == pages[2]:
    title_block("UPGRADE ECONOMY", "THE UPGRADE WORKSHOP", "Spend wisely · keep every builder busy", "gold")
    st.markdown('<div class="warning"><b>NO MADE-UP COSTS:</b> Recommendations only run against candidate upgrade data supplied in the JSON. Verified costs, durations and prerequisites are required.</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Builders free", builders.get("available", "—"))
    c2.metric("Gold balance", fmt(resources.get("gold")))
    c3.metric("Elixir balance", fmt(resources.get("elixir")))
    candidates = state.get("upgrade_candidates", [])
    if candidates and isinstance(candidates, list):
        balances = {"gold": resources.get("gold"), "elixir": resources.get("elixir"), "dark_elixir": resources.get("dark_elixir")}
        for idx, candidate in enumerate(candidates, 1):
            if not isinstance(candidate, dict):
                continue
            cost = candidate.get("cost")
            currency = candidate.get("currency")
            balance = balances.get(currency)
            known = isinstance(cost, (int, float)) and isinstance(balance, (int, float))
            affordable = bool(known and balance >= cost)
            st.markdown(
                f'<div class="feeditem"><div class="feedicon">⚒</div><div style="flex:1"><div class="feedname">{e(candidate.get("name", "Upgrade candidate"))}</div>'
                f'<div class="feedcopy">Cost · {fmt(cost)} {e(currency)} · Duration · {e(candidate.get("duration", "Not provided"))}<br>'
                f'{e(candidate.get("reason", "No reason supplied"))}</div></div>'
                f'{status_pill("AFFORDABLE" if affordable else "NOT AFFORDABLE" if known else "COST UNKNOWN", "good" if affordable else "high" if known else "neutral")}</div>',
                unsafe_allow_html=True,
            )
    else:
        empty_panel("THE FORGE NEEDS A CATALOGUE", "Add upgrade_candidates with name, cost, currency, duration and reason. The affordability check will use your balances.", "⚒")
    title_block("FORGE CHECKLIST", "WHAT THE AGENT NEEDS", "Before a proper ranked upgrade plan")
    checklist = [("Verified costs", "Price for each next-level upgrade"), ("Upgrade durations", "Expected build or research time"), ("Prerequisites", "Town Hall level and unlock requirements"), ("Current levels", "Where each building, troop and hero stands")]
    cols = st.columns(4)
    for col, (heading, detail) in zip(cols, checklist):
        with col:
            st.markdown(f'<div class="gamepanel"><div class="panel-tag">{e(heading.upper())}</div><div class="panel-copy" style="margin-top:8px">{e(detail)}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# War Planner
# ---------------------------------------------------------------------------

elif page == pages[3]:
    title_block("WAR SCHEDULER AGENT", "THE CLAN WAR PLANNER", "Keep your heroes ready when battle calls", "red")
    st.markdown('<div class="warning"><b>HOW THIS CHECK WORKS:</b> Hero upgrade completion times are compared with the recorded war start. Results are projections from local data, not a live game check.</div>', unsafe_allow_html=True)
    if not wars:
        empty_panel("NO WAR SCHEDULE YET", "Add war start_at and end_at timestamps to the village state.", "⚔")
    for war in wars:
        if not isinstance(war, dict):
            continue
        start = parse_time(war.get("start_at"))
        end = parse_time(war.get("end_at"))
        title_block("SCHEDULED WAR", str(war.get("name", "Clan War")), f'{pretty_time(war.get("start_at"))} → {pretty_time(war.get("end_at"))}', "red")
        if not start or not end:
            st.markdown('<div class="conflict alert"><div class="conflictname">War timing incomplete</div><div class="conflictcopy">Both valid start_at and end_at timestamps are required.</div></div>', unsafe_allow_html=True)
            continue
        if not heroes:
            empty_panel("HERO DATA NOT FOUND", "Cannot check availability without hero upgrade state.")
        for hero in heroes:
            if not isinstance(hero, dict):
                continue
            if not hero.get("upgrading"):
                label, tone, copy, alert = "LOOKS CLEAR", "good", "Hero is not marked as upgrading in the local state.", ""
            else:
                finish = parse_time(hero.get("completion_at"))
                if not finish:
                    label, tone, copy, alert = "TIME UNKNOWN", "medium", "Hero is upgrading, but completion time is missing or invalid.", ""
                elif finish <= start:
                    label, tone, copy, alert = "PROJECTED READY", "good", f'Recorded finish: {pretty_time(hero.get("completion_at"))}, before war starts.', ""
                else:
                    label, tone, copy, alert = "POTENTIAL CONFLICT", "high", f'Recorded finish: {pretty_time(hero.get("completion_at"))}, after war begins. Consider a different upgrade window.', " alert"
            st.markdown(
                f'<div class="conflict{alert}"><div style="display:flex;justify-content:space-between;gap:8px;align-items:center">'
                f'<div class="conflictname">{e(hero.get("name", "Hero"))} · Level {e(hero.get("level", "—"))}</div>{status_pill(label, tone)}</div>'
                f'<div class="conflictcopy">{e(copy)}</div></div>',
                unsafe_allow_html=True,
            )
    st.markdown('<div class="gamepanel purple"><div class="panel-tag">CHIEF’S FINAL WORD</div><div class="panel-title">S.C.O.U.T. advises. You command.</div><div class="panel-copy">The scheduler can suggest alternative windows. It never starts, cancels or changes an in-game upgrade.</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# AI Dispatches
# ---------------------------------------------------------------------------

elif page == pages[4]:
    title_block("THE STRATEGIST'S MAIL", "AI DISPATCHES", "Prioritized recommendations from local state and connected agents", "purple")
    st.markdown(f'<div class="warning"><b>{e(source_label)}:</b> {e(source_hint)}. Confidence and evidence are displayed only when supplied by the agent.</div>', unsafe_allow_html=True)
    if not recommendations:
        empty_panel("NO DISPATCHES RECEIVED", "The recommendation list is currently empty.", "✉")
    for idx, item in enumerate(recommendations, 1):
        if not isinstance(item, dict):
            continue
        priority = str(item.get("priority", "Unranked"))
        tone = "high" if priority.lower() == "high" else "medium" if priority.lower() in {"medium", "normal"} else "neutral"
        st.markdown(
            f'<div class="feeditem"><div class="feedicon">{idx:02d}</div><div style="flex:1"><div class="feedname">{e(item.get("title", "Recommendation"))}</div>'
            f'<div class="feedcopy">{e(item.get("reason", "No explanation provided."))}</div></div>{status_pill(priority.upper(), tone)}</div>',
            unsafe_allow_html=True,
        )
        confidence = item.get("confidence")
        evidence = item.get("evidence")
        evidence_text = "; ".join(map(str, evidence)) if isinstance(evidence, list) else evidence
        st.caption(f"Confidence: {confidence if confidence is not None else 'Not supplied'} · Evidence: {evidence_text if evidence_text else 'Not supplied'}")
    st.markdown('<div class="gamepanel"><div class="panel-tag">PLAYER APPROVAL GATE</div><div class="panel-title">No action is taken for you.</div><div class="panel-copy">Reports remain advisory. Approval tracking will be added after the shared Pydantic contract is agreed with the orchestration lead.</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Battle Map placeholder for the CV/orchestration team's integration
# ---------------------------------------------------------------------------

else:
    title_block("BATTLE INTELLIGENCE", "THE WAR MAP", "Reserved for computer-vision and orchestration integration", "red")
    st.markdown('<div class="warning"><b>INTEGRATION PLACEHOLDER:</b> This page does not change the Computer Vision or AI Orchestration modules.</div>', unsafe_allow_html=True)
    left, right = st.columns([1.1, .9], gap="medium")
    with left:
        st.markdown('<div class="gamepanel red"><div class="panel-tag">01 · ENEMY INTELLIGENCE</div><div class="panel-title">Scout the enemy village</div><div class="panel-copy">Base image intake, building recognition and threat identification will appear here after the CV lead exposes the agreed interface.</div></div>', unsafe_allow_html=True)
        st.markdown('<div class="gamepanel" style="margin-top:8px"><div class="panel-tag">02 · BATTLE PLAN</div><div class="panel-title">Choose your attack route</div><div class="panel-copy">Army composition, attack strategy, tactical criticism and verification are reserved for the orchestration integration.</div></div>', unsafe_allow_html=True)
    with right:
        empty_panel("WAITING FOR THE SCOUTS", "No base image, detected buildings, attack plan or battle result has been supplied.", "🗺️")


st.markdown(
    f'<div class="footer">STATE SOURCE · {e(meta.get("source", "unspecified"))} &nbsp; · &nbsp; LAST UPDATED · {e(meta.get("updated_at") or "NOT RECORDED")} &nbsp; · &nbsp; PLAYER APPROVAL REQUIRED &nbsp; · &nbsp; NO GAME-CLIENT AUTOMATION</div>',
    unsafe_allow_html=True,
)
