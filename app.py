"""S.C.O.U.T. — image-led Clash of Clans strategy command center.

Local JSON is the source of truth. The UI is advisory-only and never controls
or automates the Clash of Clans game client.
"""
from __future__ import annotations

import base64
import html
import mimetypes
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

from agents.battle_tactician import BattleTactician
from agents.chief_reviewer import ChiefReviewer
from agents.critic import Critic
from agents.upgrade_economy import plan_upgrades, verify_schedule
from orchestration.engine import ScoutOrchestrator
from schemas.player_army import PlayerArmy
from scout_core.data import attack_catalog, load_codex, read_json
from scout_core.security import detect_image_type, escape_markdown, public_error
from scout_ui import fantasy_ui as ui
from vision.scout_analyzer import analyze_base_screenshot

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "data" / "village_state.json"
ASSET_DIR = ROOT / "assets"
CODEX_PATH = ASSET_DIR / "game_codex.json"

st.set_page_config(
    page_title="S.C.O.U.T. | Kingdom Command",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Data, provenance, image and time helpers
# ---------------------------------------------------------------------------

def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else "—"))




def annotate_scout_base(image_bytes: bytes, scout_report: dict[str, Any]) -> bytes | None:
    """Draw Scout's estimated threat markers over the original uploaded base."""
    try:
        import cv2
        import numpy as np

        image_array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        if image is None:
            return None

        height, width = image.shape[:2]
        threats = scout_report.get("threats", []) or []
        for index, threat in enumerate(threats, start=1):
            try:
                x = int(float(threat.get("x", 0.5)) * width)
                y = int(float(threat.get("y", 0.5)) * height)
                radius = int(float(threat.get("radius", 0.06)) * min(width, height))
                x = max(0, min(width - 1, x))
                y = max(0, min(height - 1, y))
                radius = max(12, min(radius, max(12, min(width, height) // 4)))

                # Amber circles are estimated threat areas, not game-accurate ranges.
                cv2.circle(image, (x, y), radius, (0, 190, 255), 3, cv2.LINE_AA)
                cv2.circle(image, (x, y), 7, (0, 0, 255), -1, cv2.LINE_AA)
                label = f"{threat.get('id', f'T{index}')} · {threat.get('type', 'Threat')}"
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                lx = max(4, min(x - tw // 2, width - tw - 8))
                ly = max(th + 8, y - radius - 10)
                cv2.rectangle(image, (lx - 4, ly - th - 7), (lx + tw + 4, ly + 5), (25, 22, 18), -1)
                cv2.putText(image, label, (lx, ly), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                            (255, 255, 255), 2, cv2.LINE_AA)
            except (TypeError, ValueError, OverflowError):
                continue

        ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return encoded.tobytes() if ok else None
    except Exception:
        return None


def _display_text_list(items: Any, empty_text: str) -> None:
    if not items:
        st.caption(empty_text)
        return
    for item in items:
        st.markdown(f"- {escape_markdown(item)}")


def load_state() -> dict[str, Any]:
    try:
        state = read_json(STATE_FILE)
    except FileNotFoundError:
        st.error("Village state file not found.")
        st.stop()
    except (OSError, ValueError):
        st.error("Unable to read the village state file.")
        st.stop()
    if not isinstance(state, dict):
        st.error("Village state must be a JSON object.")
        st.stop()
    return state


@st.cache_data(show_spinner=False)
def image_data_uri(relative_path: str, modified_ns: int = 0) -> str | None:
    path = ASSET_DIR / relative_path
    if not path.is_file():
        return None
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def image_html(relative_path: str, alt: str, css_class: str = "asset-img", fallback: str = "IMAGE NOT INSTALLED") -> str:
    path = ASSET_DIR / relative_path if relative_path else None
    modified_ns = path.stat().st_mtime_ns if path and path.is_file() else 0
    uri = image_data_uri(relative_path, modified_ns) if relative_path else None
    if uri:
        return f'<img class="{esc(css_class)}" src="{uri}" alt="{esc(alt)}" loading="lazy">'
    return (
        f'<div class="asset-fallback {esc(css_class)}">'
        f'<span>{esc(alt[:1].upper())}</span><small>{esc(fallback)}</small></div>'
    )



def load_game_codex() -> dict[str, Any] | None:
    return load_codex(CODEX_PATH)


def load_attack_catalog(dataset: str) -> list[dict[str, Any]]:
    return attack_catalog(load_game_codex(), dataset)


def codex_stat_label(key: str, value: Any) -> tuple[str, str]:
    labels = {
        "dps": "DPS",
        "hitpoints": "HITPOINTS",
        "damage": "DAMAGE",
        "required_townhall": "TOWN HALL",
        "upgrade_cost": "UPGRADE COST",
        "upgrade_time": "UPGRADE TIME",
    }
    if key == "upgrade_time" and isinstance(value, (int, float)):
        hours = int(value) // 3600
        days, hours = divmod(hours, 24)
        value = f"{days}d {hours}h" if days else f"{hours}h"
    elif key == "upgrade_cost" and isinstance(value, dict):
        value = " · ".join(f"{k.replace('_', ' ').title()} {v}" for k, v in value.items())
    return labels.get(key, key.replace("_", " ").upper()), str(value)


def render_codex_item_card(item: dict[str, Any], index: int) -> None:
    name = str(item.get("name", "Unknown item"))
    image = image_html(item.get("image") or "", name, "codex-card-image", "NO MATCHING ART")
    level = item.get("max_level")
    meta = item.get("rarity") or item.get("building") or item.get("village") or item.get("group")
    st.markdown(
        f'<div class="codex-item-card"><div class="codex-item-art">{image}</div>'
        f'<div class="codex-item-name">{esc(name)}</div>'
        f'<div class="codex-item-meta">{esc(meta or item.get("group", "REFERENCE ITEM"))}</div>'
        f'<div class="codex-item-bottom">{pill(f"MAX LVL {level}" if level else "REFERENCE", "medium" if level else "neutral")}'
        f'{pill("ART READY" if item.get("image_available") else "TEXT FALLBACK", "good" if item.get("image_available") else "neutral")}</div></div>',
        unsafe_allow_html=True,
    )
    if st.button("INSPECT", key=f"codex_inspect_{item.get('id', index)}", use_container_width=True):
        st.session_state["codex_selected_id"] = str(item.get("id", ""))




def num(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def dt(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone() if parsed.tzinfo else parsed.astimezone()
    except ValueError:
        return None


def date_label(value: Any) -> str:
    parsed = dt(value)
    return parsed.strftime("%a, %d %b · %I:%M %p") if parsed else "Time not supplied"


def remaining(value: Any) -> str:
    parsed = dt(value)
    if not parsed:
        return "Timer unavailable"
    total = int((parsed - datetime.now().astimezone()).total_seconds())
    if total <= 0:
        return "Recorded time has passed · verify village state"
    days, rest = divmod(total, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days}d {hours}h {minutes}m remaining"
    if hours:
        return f"{hours}h {minutes}m remaining"
    return f"{minutes}m remaining"


def data_origin(meta: dict[str, Any]) -> tuple[str, str]:
    source = str(meta.get("source", "unspecified")).strip().lower()
    if source == "sample":
        return "DEMO DATA", "This is the bundled demonstration state, not a live game connection."
    if source in {"player", "player_entered", "manual", "manual_entry"}:
        return "PLAYER ENTERED", "These values were entered by the player and have not been independently verified."
    if source in {"verified", "game_verified"}:
        return "VERIFIED INPUT", "The local state identifies this source as verified."
    return "SOURCE UNKNOWN", "The JSON file does not identify the source of these values."


def pill(label: str, tone: str = "neutral") -> str:
    return f'<span class="pill {esc(tone)}">{esc(label)}</span>'


def section(kicker: str, title: str, note: str = "", tone: str = "gold") -> None:
    note_html = f'<div class="section-note">{esc(note)}</div>' if note else ""
    st.markdown(
        f'<div class="section-heading"><span class="section-gem {esc(tone)}"></span>'
        f'<div><div class="section-kicker">{esc(kicker)}</div>'
        f'<div class="section-title">{esc(title)}</div>{note_html}</div></div>',
        unsafe_allow_html=True,
    )


def room_banner(eyebrow: str, title: str, copy: str, asset_path: str, theme: str = "command") -> None:
    """Render a room header using a locally installed Clash scenery thumbnail."""
    artwork = image_html(asset_path, title, "room-banner-image", "RUN GAME ASSET SYNC")
    st.markdown(
        f'<div class="room-banner {esc(theme)}"><div class="room-banner-art">{artwork}</div>'
        f'<div class="room-banner-shade"></div><div class="room-banner-copy">'
        f'<div class="room-banner-eyebrow">{esc(eyebrow)}</div>'
        f'<div class="room-banner-title">{esc(title)}</div>'
        f'<div class="room-banner-description">{esc(copy)}</div></div>'
        f'<div class="room-banner-mark">S.C.O.U.T. <span>FIELD OPERATIONS</span></div></div>',
        unsafe_allow_html=True,
    )


def empty_panel(title: str, copy: str, symbol: str = "✦") -> None:
    st.markdown(
        f'<div class="empty-panel"><div class="empty-symbol">{esc(symbol)}</div>'
        f'<div class="empty-title">{esc(title)}</div><div class="empty-copy">{esc(copy)}</div></div>',
        unsafe_allow_html=True,
    )


def resource_svg(kind: str) -> str:
    if kind == "gold":
        return (
            '<svg viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="goldCoin" x2="1" y2="1">'
            '<stop stop-color="#fff6bf"/><stop offset=".5" stop-color="#f5bd3e"/><stop offset="1" stop-color="#9a5c16"/>'
            '</linearGradient></defs><circle cx="32" cy="32" r="26" fill="url(#goldCoin)" stroke="#ffe8a7" stroke-width="3"/>'
            '<circle cx="32" cy="32" r="19" fill="none" stroke="#aa6d1d" stroke-width="2"/>'
            '<path d="M40 20c-4-5-17-3-17 4 0 9 19 5 19 14 0 8-12 12-21 5m11-30v40" fill="none" stroke="#8a5015" stroke-width="4" stroke-linecap="round"/></svg>'
        )
    if kind == "elixir":
        return (
            '<svg viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="purpleFlask" x2="1" y2="1">'
            '<stop stop-color="#f5d3ff"/><stop offset=".5" stop-color="#b95be3"/><stop offset="1" stop-color="#52217b"/>'
            '</linearGradient></defs><path d="M23 6h18v11l6 8v27c0 5-4 8-9 8H26c-5 0-9-3-9-8V25l6-8z" fill="url(#purpleFlask)" stroke="#f6d7ff" stroke-width="3"/>'
            '<path d="M20 35h25v16c0 4-4 6-8 6h-9c-4 0-8-2-8-6z" fill="#fff" opacity=".27"/><path d="M25 6h14" stroke="#fff" stroke-width="4" stroke-linecap="round"/></svg>'
        )
    return (
        '<svg viewBox="0 0 64 64" aria-hidden="true"><defs><linearGradient id="darkDrop" x2="1" y2="1">'
        '<stop stop-color="#e9efff"/><stop offset=".5" stop-color="#8595b9"/><stop offset="1" stop-color="#313d5a"/>'
        '</linearGradient></defs><path d="M32 5C23 19 13 30 13 42a19 19 0 0 0 38 0C51 30 41 19 32 5z" fill="url(#darkDrop)" stroke="#dce7ff" stroke-width="2.5"/>'
        '<path d="M22 43c3 8 13 11 20 5" fill="none" stroke="#f3f7ff" stroke-width="3" stroke-linecap="round" opacity=".7"/></svg>'
    )


def resource_card(label: str, kind: str, value: Any, capacity: Any = None) -> None:
    if capacity is not None:
        try:
            percent = max(0.0, min(100.0, float(value) / float(capacity) * 100))
            meter = (
                f'<div class="storage-track"><div class="storage-fill {kind}" style="width:{percent:.1f}%"></div></div>'
                f'<div class="storage-meta"><span>{percent:.0f}% STORAGE USED</span><span>CAPACITY {num(capacity)}</span></div>'
            )
        except (TypeError, ValueError, ZeroDivisionError):
            meter = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT VALID</span></div>'
    else:
        meter = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT SYNCED</span></div>'
    st.markdown(
        f'<div class="resource-card {kind}"><div class="resource-head">{resource_svg(kind)}'
        f'<span>{esc(label)}</span>{pill("LOCAL", "neutral")}</div>'
        f'<div class="resource-value">{num(value)}</div>{meter}</div>',
        unsafe_allow_html=True,
    )


def find_hero(name: str, heroes: list[dict[str, Any]]) -> dict[str, Any] | None:
    return next((hero for hero in heroes if str(hero.get("name", "")).casefold() == name.casefold()), None)


HERO_ASSETS = {
    "Barbarian King": "game/heroes/barbarian_king.webp",
    "Archer Queen": "game/heroes/archer_queen.webp",
    "Grand Warden": "game/heroes/grand_warden.webp",
    "Royal Champion": "game/heroes/royal_champion.webp",
    "Minion Prince": "game/heroes/minion_prince.webp",
    "Dragon Duke": "game/heroes/dragon_duke.webp",
    "Battle Machine": "game/heroes/battle_machine.webp",
    "Battle Copter": "game/heroes/battle_copter.webp",
}
HERO_ORDER = ["Barbarian King", "Archer Queen", "Grand Warden", "Royal Champion"]

SPELL_ASSETS = [
    ("Lightning Spell", "spells/lightning.png", "Lightning Spell"),
    ("Rage Spell", "spells/rage.png", "Rage Spell"),
    ("Freeze Spell", "spells/freeze.png", "Freeze Spell"),
    ("Healing Spell", "spells/heal.png", "Healing Spell"),
    ("Poison Spell", "spells/poison.png", "Poison Spell"),
    ("Earthquake Spell", "spells/earthquake.png", "Earthquake Spell"),
    ("Bat Spell", "spells/bat.png", "Bat Spell"),
]
EQUIPMENT_ASSETS = [
    ("Rage Vial", "equipment/bk_rage_vial.png", "Barbarian King"),
    ("Spiky Ball", "equipment/bk_spiky_ball.png", "Barbarian King"),
    ("Earthquake Boots", "equipment/bk_earthquake_boots.png", "Barbarian King"),
    ("Frozen Arrow", "equipment/aq_frozen_arrow.png", "Archer Queen"),
    ("Magic Mirror", "equipment/aq_magic_mirror.png", "Archer Queen"),
    ("Invisibility Vial", "equipment/aq_invisibility_vial.png", "Archer Queen"),
    ("Eternal Tome", "equipment/gw_eternal_tome.png", "Grand Warden"),
    ("Fireball", "equipment/gw_fireball.png", "Grand Warden"),
    ("Electro Boots", "equipment/rc_electro_boots.png", "Royal Champion"),
    ("Seeking Shield", "equipment/rc_seeking_shield.png", "Royal Champion"),
]
TROOP_ASSETS = [
    ("Electro Dragon", "troops/electro_dragon.png"),
    ("Hog Rider", "troops/hog_rider.png"),
    ("P.E.K.K.A", "troops/pekka.png"),
    ("Healer", "troops/healer.png"),
    ("Dragon", "troops/dragon.png"),
]


def hero_equipment(hero: dict[str, Any]) -> list[Any]:
    value = hero.get("equipment", [])
    return value if isinstance(value, list) else []


def equipment_card(name: str, path: str, hero_name: str, reference: bool = True) -> str:
    img = image_html(path, name, "equipment-art", "RUN ASSET INSTALLER")
    return (
        f'<div class="codex-card"><div class="codex-image">{img}</div>'
        f'<div class="codex-name">{esc(name)}</div><div class="codex-meta">{esc(hero_name)}</div>'
        f'{pill("REFERENCE ART" if reference else "PLAYER DATA", "neutral")}</div>'
    )


# ---------------------------------------------------------------------------
# Theme and visual language
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Lilita+One&family=Nunito+Sans:wght@400;500;600;700;800;900&family=Barlow+Condensed:wght@500;600;700;800;900&display=swap');
    :root{--forest:#172b20;--forest2:#243e2b;--wood:#48301f;--wood2:#2e2018;--gold:#f7c84b;--gold2:#b97a20;--elixir:#bd6be7;--dark:#8797bd;--red:#e34c3d;--green:#65d47b;--ivory:#fff4de;--muted:#c7b696;--line:rgba(247,200,75,.25)}
    html,body,[class*="css"]{font-family:'Nunito Sans','Trebuchet MS',Arial,sans-serif}
    .stApp{color:var(--ivory);background:radial-gradient(ellipse at 55% -5%,rgba(82,141,81,.3),transparent 35%),radial-gradient(ellipse at 5% 30%,rgba(121,77,41,.16),transparent 30%),linear-gradient(180deg,#1c3022 0%,#172319 42%,#171a17 100%)}
    [data-testid="stHeader"]{background:transparent}[data-testid="stToolbar"]{right:1rem}
    .block-container{max-width:1660px;padding:1rem 2rem 2.5rem}
    [data-testid="stSidebar"]{background:linear-gradient(180deg,#243d2b,#19281d 60%,#201710);border-right:2px solid rgba(247,200,75,.24)}
    [data-testid="stSidebar"]>div:first-child{padding-top:1.1rem}
    [data-testid="stSidebar"] .stRadio>label{font-size:.6rem;color:#d8c69e;letter-spacing:.18em;font-weight:800;text-transform:uppercase}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"]{gap:.3rem}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label{border:1px solid rgba(247,200,75,.08);border-radius:10px;background:rgba(4,12,6,.2);padding:.55rem .66rem;margin:0;transition:all .18s ease}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:hover{background:rgba(247,200,75,.1);border-color:rgba(247,200,75,.45)}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label:has(input:checked){background:linear-gradient(90deg,rgba(247,200,75,.23),rgba(247,200,75,.04));border-color:rgba(247,200,75,.56);box-shadow:inset 4px 0 #f7c84b}
    [data-testid="stSidebar"] .stRadio [role="radiogroup"] label p{color:#fff0ce;font-size:.78rem;font-weight:700}
    .brand{display:flex;align-items:center;gap:10px;padding:0 0 1rem}.brandcrest{width:48px;height:51px;display:grid;place-items:center;clip-path:polygon(50% 0,95% 15%,88% 70%,50% 100%,12% 70%,5% 15%);background:linear-gradient(145deg,#fff1a8,#d99b26 65%,#754514);color:#38210c;font-size:1.5rem;filter:drop-shadow(0 4px 7px #09110b)}.brandname{font:800 1.06rem Cinzel,Georgia,serif;letter-spacing:.12em;color:#fff2d4}.brandsub{font-size:.53rem;letter-spacing:.12em;color:#d3bd8d;text-transform:uppercase;margin-top:3px}
    .sidebar-status{padding:10px;border:1px solid rgba(101,212,123,.3);background:rgba(101,212,123,.08);border-radius:9px;margin-top:.7rem}.sidebar-status b{display:block;color:#8ee6a0;font-size:.61rem;letter-spacing:.12em}.sidebar-status span{font-size:.59rem;color:#c5b898}.sidebar-foot{border-top:1px solid rgba(247,200,75,.15);margin-top:13px;padding-top:12px;color:#a99778;font-size:.57rem;line-height:1.7}
    .topbar{display:flex;justify-content:space-between;align-items:center;gap:1rem;border-bottom:1px solid rgba(247,200,75,.2);padding:2px 0 12px;margin-bottom:12px}.top-kicker{font-size:.56rem;font-weight:800;letter-spacing:.23em;color:#ffd46e}.top-title{font:800 1.18rem Cinzel,Georgia,serif;letter-spacing:.09em;color:#fff2d9}.top-sub{font-size:.61rem;color:#bfad8b;margin-top:3px}.top-badges{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:6px}.top-badge{border:1px solid rgba(247,200,75,.23);background:rgba(53,38,23,.72);border-radius:7px;padding:6px 8px;color:#e9d7b4;font-size:.52rem;letter-spacing:.07em}.top-badge.green{border-color:rgba(101,212,123,.38);color:#a5e9ae}.top-badge.gold{border-color:rgba(247,200,75,.5);color:#ffdb7d}
    .section-heading{display:flex;align-items:center;gap:9px;margin:1.12rem 0 .62rem}.section-gem{width:9px;height:9px;transform:rotate(45deg);background:#f7c84b;box-shadow:0 0 12px rgba(247,200,75,.55);flex:none}.section-gem.purple{background:#cb85f5;box-shadow:0 0 13px rgba(189,107,231,.6)}.section-gem.red{background:#f06455;box-shadow:0 0 13px rgba(227,76,61,.6)}.section-kicker{font-size:.53rem;color:#e2b956;letter-spacing:.18em;font-weight:800}.section-title{font:800 .88rem Baloo 2,Inter,sans-serif;color:#fff1d6;letter-spacing:.04em}.section-note{font-size:.57rem;color:#c4b18e;margin-top:1px}
    .resource-card{border:1px solid rgba(247,200,75,.34);border-radius:13px;padding:11px 14px 10px;min-height:107px;background:linear-gradient(145deg,rgba(95,63,34,.97),rgba(43,31,22,.99));box-shadow:0 7px 18px rgba(0,0,0,.2);position:relative;overflow:hidden;transition:transform .18s,border-color .18s}.resource-card:hover{transform:translateY(-3px);border-color:rgba(255,225,134,.75)}.resource-card.elixir{border-color:rgba(189,107,231,.42);background:linear-gradient(145deg,#533761,#2a2030)}.resource-card.dark{border-color:rgba(135,151,189,.4);background:linear-gradient(145deg,#35415d,#202735)}
    .resource-head{display:flex;align-items:center;gap:7px;color:#e5d2aa;font-size:.6rem;font-weight:800;letter-spacing:.12em}.resource-head svg{width:25px;height:25px;filter:drop-shadow(0 2px 4px rgba(0,0,0,.35))}.resource-head .pill{margin-left:auto}.resource-value{font:800 1.85rem Rajdhani,sans-serif;color:#ffdf89;line-height:1.1;margin-top:4px;text-shadow:0 2px 5px rgba(0,0,0,.25)}.resource-card.elixir .resource-value{color:#e2b2ff}.resource-card.dark .resource-value{color:#c4d3f1}.storage-track{height:5px;background:rgba(0,0,0,.3);border-radius:7px;overflow:hidden;margin-top:7px}.storage-fill{height:100%;border-radius:7px;background:linear-gradient(90deg,#b87924,#ffe28c)}.storage-fill.elixir{background:linear-gradient(90deg,#7839a1,#e6bdff)}.storage-fill.dark{background:linear-gradient(90deg,#4a5b82,#c9d7f3)}.storage-meta{display:flex;justify-content:space-between;color:#b7a17a;font-size:.47rem;letter-spacing:.08em;margin-top:5px}
    .kingdom-banner{position:relative;overflow:hidden;border:2px solid rgba(247,200,75,.53);border-radius:16px;min-height:246px;background:radial-gradient(ellipse at 75% 45%,rgba(155,191,90,.28),transparent 31%),linear-gradient(100deg,#52733b 0%,#38542f 37%,#253c2b 68%,#1d3023 100%);box-shadow:inset 0 1px rgba(255,255,255,.1),0 16px 32px rgba(0,0,0,.26)}
    .kingdom-banner:before{content:"";position:absolute;inset:0;background:repeating-linear-gradient(135deg,transparent 0 17px,rgba(255,236,180,.065) 18px,transparent 19px 35px);opacity:.65}
    .kingdom-copy{position:relative;z-index:3;padding:23px 26px;width:61%}.kingdom-kicker{color:#ffe08a;font-size:.56rem;font-weight:800;letter-spacing:.21em}.kingdom-title{font:800 clamp(1.4rem,2.2vw,2.3rem) Cinzel,Georgia,serif;line-height:1.08;color:#fff3d5;margin:.45rem 0;text-shadow:0 3px 12px rgba(0,0,0,.35)}.kingdom-desc{color:#e5d5b4;font-size:.65rem;line-height:1.62;max-width:480px}.kingdom-tags{display:flex;gap:6px;flex-wrap:wrap;margin-top:13px}.kingdom-art{position:absolute;right:0;bottom:-4px;width:44%;height:100%;display:flex;align-items:flex-end;justify-content:flex-end;z-index:2;filter:drop-shadow(0 8px 14px rgba(0,0,0,.35))}.kingdom-art img{height:100%;max-height:247px;width:auto;max-width:100%;object-fit:contain;object-position:bottom right}.banner-village{position:absolute;inset:0;opacity:.82;z-index:1;pointer-events:none}.banner-village svg{width:100%;height:100%;object-fit:cover}.cloud{animation:cloudDrift 32s linear infinite}.cloud.c2{animation-duration:44s;animation-direction:reverse}@keyframes cloudDrift{0%{transform:translateX(-25px)}50%{transform:translateX(25px)}100%{transform:translateX(-25px)}}@keyframes floatHero{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}.kingdom-art img{animation:floatHero 5s ease-in-out infinite}
    .game-panel{height:100%;border:1px solid rgba(247,200,75,.2);border-radius:13px;padding:13px 14px;background:linear-gradient(145deg,rgba(63,86,48,.92),rgba(36,48,31,.98));box-shadow:0 8px 20px rgba(0,0,0,.16)}.game-panel.ai{border-color:rgba(189,107,231,.5);background:radial-gradient(circle at 100% 0%,rgba(189,107,231,.18),transparent 45%),linear-gradient(145deg,#46314f,#272032)}.game-panel.battle{border-color:rgba(227,76,61,.42);background:linear-gradient(145deg,#54312b,#2e211d)}.panel-tag{font-size:.51rem;color:#d4ad63;letter-spacing:.16em;font-weight:800}.panel-title{font:800 .85rem Baloo 2,Inter,sans-serif;color:#fff0d1;margin:.27rem 0}.panel-copy{color:#cbbd9e;font-size:.61rem;line-height:1.55}.ai-layout{display:flex;align-items:center;gap:10px}.ai-portrait{width:112px;min-width:94px;display:flex;align-items:center}.ai-portrait img{width:100%;height:150px;object-fit:contain;filter:drop-shadow(0 3px 8px rgba(0,0,0,.4));animation:floatHero 6s ease-in-out infinite}.ai-portrait .asset-fallback{height:120px;width:100%}.ai-kicker{font-size:.51rem;font-weight:800;color:#e0b9ff;letter-spacing:.15em}.ai-title{font:800 .91rem Baloo 2,Inter,sans-serif;color:#fff0ff;margin:.3rem 0}.ai-body{font-size:.59rem;line-height:1.55;color:#d2bedb}
    .pill{display:inline-block;border-radius:30px;padding:4px 7px;font-size:.48rem;font-weight:800;letter-spacing:.09em;white-space:nowrap}.pill.high{color:#ffb9ae;border:1px solid rgba(227,76,61,.45);background:rgba(227,76,61,.15)}.pill.medium{color:#ffe08a;border:1px solid rgba(247,200,75,.4);background:rgba(247,200,75,.13)}.pill.good{color:#a4f1af;border:1px solid rgba(101,212,123,.4);background:rgba(101,212,123,.1)}.pill.neutral{color:#d8c9ab;border:1px solid rgba(255,255,255,.14);background:rgba(255,255,255,.06)}
    .quad{min-height:126px;border:1px solid rgba(247,200,75,.2);border-radius:12px;padding:12px;background:linear-gradient(145deg,#3b5734,#263a28);transition:transform .18s,border-color .18s,box-shadow .18s;position:relative;overflow:hidden}.quad:hover{transform:translateY(-4px);border-color:rgba(255,224,134,.7);box-shadow:0 12px 22px rgba(0,0,0,.25)}.quad.purple{background:linear-gradient(145deg,#50385d,#2c2135);border-color:rgba(189,107,231,.38)}.quad.red{background:linear-gradient(145deg,#57352d,#30221e);border-color:rgba(227,76,61,.38)}.quad-icon{font-size:1.28rem}.quad-kicker{font-size:.49rem;font-weight:800;color:#e3c37d;letter-spacing:.14em;margin-top:5px}.quad-value{font:800 1.42rem Rajdhani,sans-serif;color:#ffdf8c;margin-top:2px}.quad-title{font-size:.6rem;font-weight:800;color:#fff0d2}.quad-note{font-size:.53rem;color:#c0b08f;line-height:1.4;margin-top:4px}
    .hero-card{position:relative;overflow:hidden;min-height:220px;border:1px solid rgba(247,200,75,.28);border-radius:13px;padding:12px;background:radial-gradient(circle at 50% 28%,rgba(245,199,78,.18),transparent 46%),linear-gradient(155deg,#4c5932,#293b27 72%);box-shadow:0 8px 20px rgba(0,0,0,.18);transition:transform .2s,border-color .2s,box-shadow .2s}.hero-card:hover{transform:translateY(-5px) scale(1.015);border-color:#f7d36e;box-shadow:0 14px 27px rgba(0,0,0,.28)}.hero-card.upgrading{background:radial-gradient(circle at 50% 28%,rgba(189,107,231,.21),transparent 46%),linear-gradient(155deg,#4c385b,#2b2334 72%)}.hero-image{height:134px;display:flex;align-items:center;justify-content:center}.hero-image img{height:100%;width:100%;object-fit:contain;filter:drop-shadow(0 5px 9px rgba(0,0,0,.36));transition:transform .2s}.hero-card:hover .hero-image img{transform:scale(1.08)}.hero-image .asset-fallback{width:100%;height:100%}.hero-name{font:800 .72rem Baloo 2,Inter,sans-serif;color:#fff0d5;margin-top:5px}.hero-level{font:800 1.17rem Rajdhani,sans-serif;color:#ffdf8b}.hero-meta{display:flex;justify-content:space-between;align-items:center;gap:5px;margin-top:3px}.hero-timer{font-size:.52rem;color:#c9b996;margin-top:4px}
    .builder-card{display:flex;align-items:center;gap:9px;padding:10px 11px;border:1px solid rgba(247,200,75,.17);background:rgba(22,34,22,.45);border-radius:10px;margin-bottom:7px}.builder-icon{width:35px;height:35px;border-radius:9px;background:linear-gradient(145deg,#987038,#49301d);border:1px solid rgba(247,200,75,.4);display:grid;place-items:center;color:#fff0bd;font-size:1rem;flex:none}.builder-info{flex:1;min-width:0}.builder-name{font-size:.62rem;font-weight:800;color:#fff0d2}.builder-date{font-size:.52rem;color:#c0ae8e;margin-top:2px}.builder-count{font:800 .67rem Rajdhani,sans-serif;color:#ffe08c;text-align:right;max-width:120px}
    .feed-row{display:flex;align-items:flex-start;gap:9px;padding:9px 0;border-bottom:1px solid rgba(247,200,75,.12)}.feed-row:last-child{border-bottom:0}.feed-icon{width:29px;height:29px;display:grid;place-items:center;border-radius:9px;background:rgba(247,200,75,.12);border:1px solid rgba(247,200,75,.22);color:#ffe08a;flex:none}.feed-name{font-size:.62rem;color:#fff0d2;font-weight:800}.feed-copy{font-size:.54rem;color:#c1b08e;line-height:1.48;margin-top:3px}
    .mini-stat{padding:9px 10px;background:rgba(0,0,0,.18);border:1px solid rgba(247,200,75,.14);border-radius:9px}.mini-value{font:800 1.48rem Rajdhani,sans-serif;color:#ffdf8d}.mini-label{font-size:.49rem;letter-spacing:.1em;color:#c4b28f;margin-top:2px}
    .codex-card{padding:9px;border:1px solid rgba(247,200,75,.17);border-radius:11px;background:linear-gradient(145deg,#3d5031,#263727);text-align:center;min-height:144px;transition:transform .18s,border-color .18s}.codex-card:hover{transform:translateY(-4px);border-color:rgba(255,224,134,.72)}.codex-image{height:78px;display:flex;align-items:center;justify-content:center}.equipment-art{max-width:100%;max-height:78px;object-fit:contain;filter:drop-shadow(0 3px 5px rgba(0,0,0,.35))}.codex-name{font-size:.59rem;font-weight:800;color:#fff0d4;margin-top:5px}.codex-meta{font-size:.5rem;color:#c5b38f;margin:2px 0 6px}.codex-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px}.asset-img{max-width:100%;object-fit:contain}.asset-fallback{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;border:1px dashed rgba(247,200,75,.22);border-radius:9px;background:rgba(0,0,0,.13);color:#ffe08a;font:800 1.4rem Cinzel,Georgia,serif}.asset-fallback small{font:500 .47rem Inter,sans-serif;color:#bea982;letter-spacing:.08em;text-align:center}
    .empty-panel{padding:18px 13px;text-align:center;border:1px dashed rgba(247,200,75,.24);border-radius:11px;background:rgba(0,0,0,.13)}.empty-symbol{font-size:1.4rem;color:#ffda72}.empty-title{font:800 .69rem Baloo 2,Inter,sans-serif;color:#fff0d0;margin:.25rem 0}.empty-copy{font-size:.55rem;color:#c1b18f;line-height:1.5}
    .notice{border-left:3px solid #e2b344;background:rgba(247,200,75,.08);border-radius:0 8px 8px 0;padding:9px 11px;color:#e1d0ad;font-size:.58rem;line-height:1.5;margin:.4rem 0 .8rem}.conflict{border:1px solid rgba(247,200,75,.18);border-radius:10px;padding:10px 11px;background:rgba(0,0,0,.16);margin-bottom:7px}.conflict.alert{border-color:rgba(227,76,61,.52);background:rgba(92,37,28,.35)}.conflict-title{font-size:.62rem;font-weight:800;color:#fff0d2}.conflict-copy{font-size:.54rem;color:#c7b592;line-height:1.5;margin-top:4px}
    .footer{border-top:1px solid rgba(247,200,75,.15);margin-top:1.4rem;padding-top:9px;color:#a08e6d;font-size:.49rem;letter-spacing:.06em}
    .stTextInput input,.stNumberInput input,.stSelectbox div[data-baseweb="select"]>div{background:#283a28;color:#fff2d9;border-color:rgba(247,200,75,.25)}
    .stButton>button{background:linear-gradient(180deg,#f3cc62,#bf842a);color:#30200d;border:1px solid #ffe39b;border-radius:9px;font-weight:800}.stButton>button:hover{color:#251707;border-color:#fff0bf;filter:brightness(1.07)}
    [data-testid="stFileUploader"]{border:1px dashed rgba(247,200,75,.3);border-radius:11px;background:rgba(0,0,0,.12)}
    :root{--font-display:'Lilita One','Arial Rounded MT Bold',Impact,sans-serif;--font-body:'Nunito Sans','Trebuchet MS',Arial,sans-serif;--font-data:'Barlow Condensed','Arial Narrow',sans-serif}
    html,body,[class*="css"],.stApp{font-family:var(--font-body)!important}
    h1,h2,h3,h4,h5,h6,.brandname,.topname,.top-title,.section-title,.panel-title,.ai-title,.kingdom-title,.hero-name,.empty-title,.codex-name,.codex-item-name,.builder-name,.feed-name,.quad-title{font-family:var(--font-display)!important;font-weight:400!important;letter-spacing:.015em}
    .brandname{font-size:1.24rem!important;letter-spacing:.035em!important}
    .top-title{font-size:1.42rem!important;letter-spacing:.035em!important}
    .kingdom-title{font-size:clamp(1.9rem,2.7vw,2.75rem)!important;line-height:1.02!important;letter-spacing:.01em!important}
    .section-title{font-size:1.08rem!important;line-height:1.15!important}
    .panel-title,.ai-title{font-size:1.02rem!important;line-height:1.18!important}
    .hero-name,.codex-name,.codex-item-name{font-size:.84rem!important;line-height:1.2!important}
    .empty-title{font-size:.9rem!important}
    .builder-name,.feed-name,.quad-title{font-size:.77rem!important;font-weight:800!important;letter-spacing:0!important}
    .section-kicker,.panel-tag,.ai-kicker,.top-kicker,.kingdom-kicker,.quad-kicker,.resource-head,.mini-label,.codex-stat-label{font-family:var(--font-body)!important;font-weight:900!important;letter-spacing:.11em!important}
    .section-note,.top-sub,.kingdom-desc,.panel-copy,.ai-body,.quad-note,.builder-date,.feed-copy,.codex-meta,.codex-item-meta,.empty-copy,.notice,.conflict-copy,.hero-timer,.fan-disclaimer{font-family:var(--font-body)!important;font-size:.72rem!important;line-height:1.55!important}
    .resource-value,.quad-value,.hero-level,.mini-value,.builder-count,.codex-stat-value{font-family:var(--font-data)!important;font-weight:800!important;letter-spacing:.015em!important}
    .pill,.top-badge,.sidebar-status b,.sidebar-foot{font-family:var(--font-body)!important;font-weight:800!important}
    .stButton>button,button,input,textarea,[data-baseweb="select"]{font-family:var(--font-body)!important;font-weight:800!important}
    .asset-fallback{font-family:var(--font-display)!important;font-weight:400!important}
    ::selection{background:rgba(247,200,75,.35);color:#fff8e8}
    .codex-item-card{border:1px solid rgba(247,200,75,.25);border-radius:13px;background:linear-gradient(145deg,#435c36,#263a2b);padding:10px;min-height:190px;box-shadow:0 7px 18px rgba(0,0,0,.2);transition:transform .18s,border-color .18s,box-shadow .18s}
    .codex-item-card:hover{transform:translateY(-4px);border-color:#ffe18b;box-shadow:0 13px 23px rgba(0,0,0,.27)}
    .codex-item-art{height:112px;display:flex;align-items:center;justify-content:center;margin-bottom:5px}
    .codex-card-image{width:100%;height:108px;object-fit:contain;filter:drop-shadow(0 4px 7px rgba(0,0,0,.34))}
    .codex-item-name{font-size:.72rem;font-weight:800;color:#fff1d4;line-height:1.2;min-height:30px}
    .codex-item-meta{font-size:.52rem;color:#d0bd96;margin-top:3px;min-height:15px}
    .codex-item-bottom{display:flex;align-items:center;gap:4px;flex-wrap:wrap;margin-top:7px}
    .codex-detail{border:1px solid rgba(247,200,75,.35);border-radius:14px;background:linear-gradient(145deg,#3e5634,#24372a);padding:14px;box-shadow:0 10px 24px rgba(0,0,0,.22)}
    .codex-detail-art{height:250px;width:100%;object-fit:contain;filter:drop-shadow(0 6px 12px rgba(0,0,0,.35))}
    .codex-stat{border:1px solid rgba(247,200,75,.18);background:rgba(0,0,0,.18);border-radius:9px;padding:8px}
    .codex-stat-label{font-size:.48rem;color:#d5bc83;letter-spacing:.1em}
    .codex-stat-value{font:800 1.12rem Rajdhani,sans-serif;color:#ffe092;margin-top:2px;overflow-wrap:anywhere}
    .fan-disclaimer{font-size:.66rem;line-height:1.5;color:#d3c39e;border-top:1px solid rgba(247,200,75,.16);padding-top:9px;margin-top:10px}
    @media(max-width:980px){.block-container{padding-left:1rem;padding-right:1rem}.kingdom-copy{width:78%}.kingdom-art{width:38%;opacity:.8}.codex-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
    @media(max-width:620px){.kingdom-art{opacity:.24;width:55%}.kingdom-copy{width:100%;padding:18px}.topbar{align-items:flex-start;flex-direction:column}.top-badges{justify-content:flex-start}.codex-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}

    /* SCOUT fantasy-game design system */
    @keyframes roomEnter{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
    .main .block-container{animation:roomEnter .38s cubic-bezier(.2,.8,.2,1) both}
    .resource-value,.quad-value,.hero-level,.mini-value{animation:counterSettle .42s ease-out both}
    @keyframes counterSettle{0%{opacity:.55;transform:translateY(5px) scale(.97)}100%{opacity:1;transform:translateY(0) scale(1)}}
    .room-banner{position:relative;isolation:isolate;overflow:hidden;min-height:178px;margin:4px 0 14px;border:2px solid rgba(255,214,112,.55);border-radius:18px;background:#263d2b;box-shadow:0 14px 28px rgba(0,0,0,.28),inset 0 1px rgba(255,255,255,.18)}
    .room-banner-art{position:absolute;inset:0;z-index:-3;background:linear-gradient(110deg,#354e30,#1c2c20)}
    .room-banner-image{width:100%;height:100%;position:absolute;inset:0;object-fit:cover;object-position:center 43%;filter:saturate(1.16) contrast(1.04) brightness(.78);transform:scale(1.015)}
    .room-banner-shade{position:absolute;inset:0;z-index:-2;background:linear-gradient(90deg,rgba(13,25,16,.94) 0%,rgba(15,28,17,.79) 42%,rgba(15,25,17,.12) 100%),linear-gradient(0deg,rgba(10,17,11,.35),transparent 65%)}
    .room-banner-copy{position:relative;z-index:2;padding:25px 28px;max-width:760px}
    .room-banner-eyebrow{font:900 .62rem 'Nunito Sans',sans-serif;letter-spacing:.19em;color:#ffe08b;text-transform:uppercase;margin-bottom:7px}
    .room-banner-title{font:400 clamp(1.65rem,3vw,2.7rem) 'Lilita One',sans-serif;line-height:.98;letter-spacing:.025em;color:#fff4d9;text-shadow:0 3px 12px rgba(0,0,0,.55)}
    .room-banner-description{font:700 .78rem 'Nunito Sans',sans-serif;color:#f0dfbf;margin-top:10px;max-width:570px;line-height:1.5;text-shadow:0 2px 6px rgba(0,0,0,.65)}
    .room-banner-mark{position:absolute;right:17px;bottom:13px;z-index:2;padding:7px 10px;border:1px solid rgba(255,224,140,.48);border-radius:8px;background:rgba(22,28,18,.54);color:#ffe49a;font:900 .55rem 'Nunito Sans',sans-serif;letter-spacing:.13em}
    .room-banner-mark span{display:block;color:#e3d0a7;font-size:.43rem;letter-spacing:.18em;margin-top:3px}
    .room-banner.workshop{border-color:#d6a36b}.room-banner.heroes{border-color:#e4c06b}.room-banner.arcane{border-color:#bda3fa}.room-banner.war{border-color:#db8060}.room-banner.codex{border-color:#8ecf9b}.room-banner.oracle{border-color:#a8b6ec}
    .section-heading{margin-top:1.25rem}
    .section-title{font-size:1.12rem!important}
    .game-panel,.resource-card,.hero-card,.codex-item-card,.codex-card,.room-banner,.battlefield-stage,.army-card,.spell-card{box-shadow:0 10px 22px rgba(0,0,0,.23),inset 0 1px rgba(255,255,255,.07)}
    .game-panel{border-width:1.5px}
    .hero-card,.codex-item-card,.codex-card,.army-card,.spell-card{transition:transform .2s cubic-bezier(.2,.8,.2,1),filter .2s,border-color .2s,box-shadow .2s}
    .hero-card:hover,.codex-item-card:hover,.codex-card:hover,.army-card:hover,.spell-card:hover{transform:translateY(-5px) scale(1.018);filter:saturate(1.12);box-shadow:0 15px 28px rgba(0,0,0,.32)}
    .stButton>button{min-height:2.55rem;border-radius:11px;background:linear-gradient(180deg,#ffe18a 0%,#e1a63e 52%,#b97026 100%);border:1px solid #ffe6a9;box-shadow:0 4px 0 #70431c,0 8px 15px rgba(0,0,0,.24);font-family:'Lilita One',sans-serif!important;font-size:.92rem!important;letter-spacing:.035em;transition:transform .15s,filter .15s,box-shadow .15s}
    .stButton>button:hover{transform:translateY(-2px);filter:brightness(1.08) saturate(1.1);box-shadow:0 6px 0 #70431c,0 12px 20px rgba(0,0,0,.28)}
    .stButton>button:active{transform:translateY(2px);box-shadow:0 2px 0 #70431c}
    .stTextInput input,.stNumberInput input,.stSelectbox div[data-baseweb="select"]>div,.stMultiSelect div[data-baseweb="select"]>div{border-radius:9px!important;border:1px solid rgba(255,211,112,.42)!important;box-shadow:inset 0 2px 7px rgba(0,0,0,.18)}
    .stCheckbox label p,.stRadio label p,.stMultiSelect label p,.stSelectbox label p,.stNumberInput label p{font-family:'Nunito Sans',sans-serif!important;font-weight:800!important;color:#f4e6c7!important}
    .battlefield-stage{position:relative;isolation:isolate;overflow:hidden;min-height:425px;border:2px solid rgba(255,171,90,.62);border-radius:18px;background:radial-gradient(ellipse at 52% 100%,#8a4127 0%,#492a20 42%,#15251d 100%);box-shadow:0 18px 36px rgba(0,0,0,.36);margin:8px 0 15px}
    .battlefield-scene{position:absolute;inset:0;z-index:-4;width:100%;height:100%;object-fit:cover;filter:brightness(.58) saturate(1.2) contrast(1.08)}
    .battlefield-target{position:absolute;inset:0;z-index:-4;width:100%;height:100%;object-fit:contain;background:#121a18}
    .battlefield-vignette{position:absolute;inset:0;z-index:-3;background:linear-gradient(90deg,rgba(11,16,14,.88),rgba(14,19,16,.36) 58%,rgba(15,19,17,.52)),linear-gradient(0deg,rgba(20,12,9,.74),transparent 55%,rgba(12,17,16,.32))}
    .battlefield-stage-copy{position:relative;z-index:3;padding:23px 25px 160px;max-width:700px}
    .battlefield-kicker{font:900 .62rem 'Nunito Sans',sans-serif;letter-spacing:.2em;color:#ffc27e;text-transform:uppercase}
    .battlefield-title{font:400 clamp(2rem,4.2vw,3.5rem) 'Lilita One',sans-serif;color:#fff0d6;line-height:.96;margin-top:8px;text-shadow:0 4px 17px #180d08}
    .battlefield-copy{font:800 .8rem 'Nunito Sans',sans-serif;color:#f3dfc1;margin-top:10px;max-width:480px;line-height:1.5;text-shadow:0 2px 8px #130c09}
    .battlefield-stamps{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px}
    .battlefield-stamp{padding:7px 10px;border:1px solid rgba(255,220,165,.43);border-radius:8px;background:rgba(20,22,18,.57);font:900 .54rem 'Nunito Sans',sans-serif;letter-spacing:.08em;color:#ffe8c1}
    .battlefield-hero-lineup{position:absolute;z-index:4;left:20px;right:20px;bottom:15px;display:flex;align-items:flex-end;gap:12px}
    .battlefield-hero{width:98px;min-width:0;text-align:center;padding:8px 7px 6px;border:1px solid rgba(255,213,125,.44);border-radius:12px;background:linear-gradient(180deg,rgba(64,49,32,.6),rgba(15,22,17,.9));backdrop-filter:blur(6px)}
    .battlefield-hero img{height:82px;width:100%;object-fit:contain;filter:drop-shadow(0 5px 8px rgba(0,0,0,.7));animation:heroIdle 4.5s ease-in-out infinite}
    .battlefield-hero-name{font:400 .68rem 'Lilita One',sans-serif;color:#fff0d1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .battlefield-hero-level{font:900 .5rem 'Nunito Sans',sans-serif;color:#ffce78;margin-top:2px}
    .battlefield-ai-seal{margin-left:auto;align-self:flex-start;display:flex;align-items:center;gap:8px;padding:9px 12px;border:1px solid rgba(255,166,95,.6);border-radius:11px;background:rgba(37,21,16,.72);color:#ffe1b4;font:900 .58rem 'Nunito Sans',sans-serif;letter-spacing:.12em}
    .battlefield-ai-orb{width:11px;height:11px;border-radius:50%;background:#ff8a43;box-shadow:0 0 0 5px rgba(255,138,67,.12),0 0 16px #ff683b;animation:orbPulse 2s ease-in-out infinite}
    .battle-ember{position:absolute;z-index:1;bottom:-18px;width:5px;height:5px;border-radius:50%;background:#ffb45f;box-shadow:0 0 10px 3px rgba(255,102,37,.68);animation:emberRise 5s linear infinite}
    .battle-ember.e1{left:12%;animation-delay:-1s}.battle-ember.e2{left:27%;animation-delay:-3s}.battle-ember.e3{left:44%;animation-delay:-.5s}.battle-ember.e4{left:63%;animation-delay:-2s}.battle-ember.e5{left:78%;animation-delay:-4s}.battle-ember.e6{left:91%;animation-delay:-1.8s}
    .battle-smoke{position:absolute;z-index:0;bottom:8%;width:150px;height:90px;border-radius:50%;background:rgba(22,24,22,.35);filter:blur(26px);animation:smokeDrift 9s ease-in-out infinite}
    .battle-smoke.s1{left:12%}.battle-smoke.s2{left:53%;animation-delay:-4s}.battle-smoke.s3{right:4%;animation-delay:-6s}
    @keyframes emberRise{0%{transform:translate3d(0,0,0) scale(.5);opacity:0}12%{opacity:.9}100%{transform:translate3d(25px,-440px,0) scale(1.25);opacity:0}}
    @keyframes smokeDrift{0%,100%{transform:translate3d(0,0,0) scale(.9);opacity:.24}50%{transform:translate3d(22px,-17px,0) scale(1.2);opacity:.5}}
    @keyframes heroIdle{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
    @keyframes orbPulse{0%,100%{transform:scale(.9);opacity:.8}50%{transform:scale(1.18);opacity:1}}
    .army-card{padding:9px 8px;border:1px solid rgba(255,208,116,.31);border-radius:12px;background:linear-gradient(150deg,#4b5a37,#27372a);text-align:center;min-height:138px}
    .army-card img{height:76px;width:100%;object-fit:contain;filter:drop-shadow(0 4px 7px rgba(0,0,0,.38))}
    .army-card-name{font:400 .78rem 'Lilita One',sans-serif;color:#fff0d3;min-height:31px;display:flex;align-items:center;justify-content:center}
    .spell-card{padding:8px 6px;border:1px solid rgba(188,139,255,.36);border-radius:11px;background:linear-gradient(150deg,#49365b,#282237);text-align:center;min-height:120px}
    .spell-card img{height:60px;width:100%;object-fit:contain;filter:drop-shadow(0 3px 7px rgba(0,0,0,.42))}
    .spell-card-name{font:400 .68rem 'Lilita One',sans-serif;color:#f5e9ff;min-height:30px;display:flex;justify-content:center;align-items:center}
    .attack-panel{padding:14px;border:1px solid rgba(255,198,118,.28);border-radius:14px;background:linear-gradient(150deg,rgba(83,53,36,.96),rgba(34,29,24,.98));box-shadow:0 10px 22px rgba(0,0,0,.25)}
    .advisor-card{border:1px solid rgba(200,159,255,.38);border-radius:15px;padding:14px;background:radial-gradient(circle at 10% 0%,rgba(180,119,255,.22),transparent 43%),linear-gradient(145deg,#403452,#201d2a);box-shadow:0 10px 24px rgba(0,0,0,.26)}
    .advisor-portrait{height:145px;width:100%;object-fit:contain;filter:drop-shadow(0 5px 10px rgba(0,0,0,.46));animation:heroIdle 5s ease-in-out infinite}
    .victory-preview{border:2px solid #ffe07b;border-radius:14px;padding:17px;background:radial-gradient(circle at 50% 100%,rgba(255,174,41,.28),transparent 55%),linear-gradient(145deg,#59421e,#2d291d);text-align:center;animation:victoryPop .5s cubic-bezier(.2,.9,.2,1) both}
    .victory-stars{font-size:2.4rem;letter-spacing:.2em;color:#ffe66f;text-shadow:0 2px 16px #ff8b24;animation:starGlow 1s ease-in-out infinite alternate}
    .victory-copy{font:400 1rem 'Lilita One',sans-serif;color:#fff2c9;margin-top:5px}
    @keyframes victoryPop{0%{transform:scale(.82);opacity:0}100%{transform:scale(1);opacity:1}}
    @keyframes starGlow{from{filter:brightness(.92);transform:scale(.99)}to{filter:brightness(1.25);transform:scale(1.04)}}
    .draft-status{padding:9px 11px;border:1px solid rgba(255,214,130,.3);border-radius:10px;background:rgba(0,0,0,.2);color:#f1dfbd;font:800 .68rem 'Nunito Sans',sans-serif}
    @media(max-width:800px){.room-banner{min-height:155px}.room-banner-copy{padding:20px}.room-banner-mark{display:none}.battlefield-stage{min-height:490px}.battlefield-stage-copy{padding:18px 17px 185px}.battlefield-hero-lineup{left:10px;right:10px;gap:6px}.battlefield-hero{width:82px;padding:6px 4px}.battlefield-hero img{height:67px}.battlefield-ai-seal{display:none}}
    a:focus-visible,button:focus-visible,input:focus-visible,textarea:focus-visible,[tabindex]:focus-visible,label:focus-within{outline:3px solid #ffe66f!important;outline-offset:2px!important}
    @media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}

    /* SCOUT fantasy-game design system */
    .room-banner{position:relative;isolation:isolate;overflow:hidden;min-height:178px;margin:4px 0 14px;border:2px solid rgba(255,214,112,.55);border-radius:18px;background:#263d2b;box-shadow:0 14px 28px rgba(0,0,0,.28),inset 0 1px rgba(255,255,255,.18)}
    .room-banner-art{position:absolute;inset:0;z-index:-3;background:linear-gradient(110deg,#354e30,#1c2c20)}
    .room-banner-image{width:100%;height:100%;position:absolute;inset:0;object-fit:cover;object-position:center 43%;filter:saturate(1.16) contrast(1.04) brightness(.78);transform:scale(1.015)}
    .room-banner-shade{position:absolute;inset:0;z-index:-2;background:linear-gradient(90deg,rgba(13,25,16,.94) 0%,rgba(15,28,17,.79) 42%,rgba(15,25,17,.12) 100%),linear-gradient(0deg,rgba(10,17,11,.35),transparent 65%)}
    .room-banner-copy{position:relative;z-index:2;padding:25px 28px;max-width:760px}
    .room-banner-eyebrow{font:900 .62rem 'Nunito Sans',sans-serif;letter-spacing:.19em;color:#ffe08b;text-transform:uppercase;margin-bottom:7px}
    .room-banner-title{font:400 clamp(1.65rem,3vw,2.7rem) 'Lilita One',sans-serif;line-height:.98;letter-spacing:.025em;color:#fff4d9;text-shadow:0 3px 12px rgba(0,0,0,.55)}
    .room-banner-description{font:700 .78rem 'Nunito Sans',sans-serif;color:#f0dfbf;margin-top:10px;max-width:570px;line-height:1.5;text-shadow:0 2px 6px rgba(0,0,0,.65)}
    .room-banner-mark{position:absolute;right:17px;bottom:13px;z-index:2;padding:7px 10px;border:1px solid rgba(255,224,140,.48);border-radius:8px;background:rgba(22,28,18,.54);color:#ffe49a;font:900 .55rem 'Nunito Sans',sans-serif;letter-spacing:.13em}
    .room-banner-mark span{display:block;color:#e3d0a7;font-size:.43rem;letter-spacing:.18em;margin-top:3px}
    .room-banner.workshop{border-color:#d6a36b}.room-banner.heroes{border-color:#e4c06b}.room-banner.arcane{border-color:#bda3fa}.room-banner.war{border-color:#db8060}.room-banner.codex{border-color:#8ecf9b}.room-banner.oracle{border-color:#a8b6ec}
    .section-heading{margin-top:1.25rem}
    .section-title{font-size:1.12rem!important}
    .game-panel,.resource-card,.hero-card,.codex-item-card,.codex-card,.room-banner,.battlefield-stage,.army-card,.spell-card{box-shadow:0 10px 22px rgba(0,0,0,.23),inset 0 1px rgba(255,255,255,.07)}
    .game-panel{border-width:1.5px}
    .hero-card,.codex-item-card,.codex-card,.army-card,.spell-card{transition:transform .2s cubic-bezier(.2,.8,.2,1),filter .2s,border-color .2s,box-shadow .2s}
    .hero-card:hover,.codex-item-card:hover,.codex-card:hover,.army-card:hover,.spell-card:hover{transform:translateY(-5px) scale(1.018);filter:saturate(1.12);box-shadow:0 15px 28px rgba(0,0,0,.32)}
    .stButton>button{min-height:2.55rem;border-radius:11px;background:linear-gradient(180deg,#ffe18a 0%,#e1a63e 52%,#b97026 100%);border:1px solid #ffe6a9;box-shadow:0 4px 0 #70431c,0 8px 15px rgba(0,0,0,.24);font-family:'Lilita One',sans-serif!important;font-size:.92rem!important;letter-spacing:.035em;transition:transform .15s,filter .15s,box-shadow .15s}
    .stButton>button:hover{transform:translateY(-2px);filter:brightness(1.08) saturate(1.1);box-shadow:0 6px 0 #70431c,0 12px 20px rgba(0,0,0,.28)}
    .stButton>button:active{transform:translateY(2px);box-shadow:0 2px 0 #70431c}
    .stTextInput input,.stNumberInput input,.stSelectbox div[data-baseweb="select"]>div,.stMultiSelect div[data-baseweb="select"]>div{border-radius:9px!important;border:1px solid rgba(255,211,112,.42)!important;box-shadow:inset 0 2px 7px rgba(0,0,0,.18)}
    .stCheckbox label p,.stRadio label p,.stMultiSelect label p,.stSelectbox label p,.stNumberInput label p{font-family:'Nunito Sans',sans-serif!important;font-weight:800!important;color:#f4e6c7!important}
    .battlefield-stage{position:relative;isolation:isolate;overflow:hidden;min-height:425px;border:2px solid rgba(255,171,90,.62);border-radius:18px;background:radial-gradient(ellipse at 52% 100%,#8a4127 0%,#492a20 42%,#15251d 100%);box-shadow:0 18px 36px rgba(0,0,0,.36);margin:8px 0 15px}
    .battlefield-scene{position:absolute;inset:0;z-index:-4;width:100%;height:100%;object-fit:cover;filter:brightness(.58) saturate(1.2) contrast(1.08)}
    .battlefield-target{position:absolute;inset:0;z-index:-4;width:100%;height:100%;object-fit:contain;background:#121a18}
    .battlefield-vignette{position:absolute;inset:0;z-index:-3;background:linear-gradient(90deg,rgba(11,16,14,.88),rgba(14,19,16,.36) 58%,rgba(15,19,17,.52)),linear-gradient(0deg,rgba(20,12,9,.74),transparent 55%,rgba(12,17,16,.32))}
    .battlefield-stage-copy{position:relative;z-index:3;padding:23px 25px 160px;max-width:700px}
    .battlefield-kicker{font:900 .62rem 'Nunito Sans',sans-serif;letter-spacing:.2em;color:#ffc27e;text-transform:uppercase}
    .battlefield-title{font:400 clamp(2rem,4.2vw,3.5rem) 'Lilita One',sans-serif;color:#fff0d6;line-height:.96;margin-top:8px;text-shadow:0 4px 17px #180d08}
    .battlefield-copy{font:800 .8rem 'Nunito Sans',sans-serif;color:#f3dfc1;margin-top:10px;max-width:480px;line-height:1.5;text-shadow:0 2px 8px #130c09}
    .battlefield-stamps{display:flex;flex-wrap:wrap;gap:7px;margin-top:14px}
    .battlefield-stamp{padding:7px 10px;border:1px solid rgba(255,220,165,.43);border-radius:8px;background:rgba(20,22,18,.57);font:900 .54rem 'Nunito Sans',sans-serif;letter-spacing:.08em;color:#ffe8c1}
    .battlefield-hero-lineup{position:absolute;z-index:4;left:20px;right:20px;bottom:15px;display:flex;align-items:flex-end;gap:12px}
    .battlefield-hero{width:98px;min-width:0;text-align:center;padding:8px 7px 6px;border:1px solid rgba(255,213,125,.44);border-radius:12px;background:linear-gradient(180deg,rgba(64,49,32,.6),rgba(15,22,17,.9));backdrop-filter:blur(6px)}
    .battlefield-hero img{height:82px;width:100%;object-fit:contain;filter:drop-shadow(0 5px 8px rgba(0,0,0,.7));animation:heroIdle 4.5s ease-in-out infinite}
    .battlefield-hero-name{font:400 .68rem 'Lilita One',sans-serif;color:#fff0d1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .battlefield-hero-level{font:900 .5rem 'Nunito Sans',sans-serif;color:#ffce78;margin-top:2px}
    .battlefield-ai-seal{margin-left:auto;align-self:flex-start;display:flex;align-items:center;gap:8px;padding:9px 12px;border:1px solid rgba(255,166,95,.6);border-radius:11px;background:rgba(37,21,16,.72);color:#ffe1b4;font:900 .58rem 'Nunito Sans',sans-serif;letter-spacing:.12em}
    .battlefield-ai-orb{width:11px;height:11px;border-radius:50%;background:#ff8a43;box-shadow:0 0 0 5px rgba(255,138,67,.12),0 0 16px #ff683b;animation:orbPulse 2s ease-in-out infinite}
    .battle-ember{position:absolute;z-index:1;bottom:-18px;width:5px;height:5px;border-radius:50%;background:#ffb45f;box-shadow:0 0 10px 3px rgba(255,102,37,.68);animation:emberRise 5s linear infinite}
    .battle-ember.e1{left:12%;animation-delay:-1s}.battle-ember.e2{left:27%;animation-delay:-3s}.battle-ember.e3{left:44%;animation-delay:-.5s}.battle-ember.e4{left:63%;animation-delay:-2s}.battle-ember.e5{left:78%;animation-delay:-4s}.battle-ember.e6{left:91%;animation-delay:-1.8s}
    .battle-smoke{position:absolute;z-index:0;bottom:8%;width:150px;height:90px;border-radius:50%;background:rgba(22,24,22,.35);filter:blur(26px);animation:smokeDrift 9s ease-in-out infinite}
    .battle-smoke.s1{left:12%}.battle-smoke.s2{left:53%;animation-delay:-4s}.battle-smoke.s3{right:4%;animation-delay:-6s}
    @keyframes emberRise{0%{transform:translate3d(0,0,0) scale(.5);opacity:0}12%{opacity:.9}100%{transform:translate3d(25px,-440px,0) scale(1.25);opacity:0}}
    @keyframes smokeDrift{0%,100%{transform:translate3d(0,0,0) scale(.9);opacity:.24}50%{transform:translate3d(22px,-17px,0) scale(1.2);opacity:.5}}
    @keyframes heroIdle{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}
    @keyframes orbPulse{0%,100%{transform:scale(.9);opacity:.8}50%{transform:scale(1.18);opacity:1}}
    .army-card{padding:9px 8px;border:1px solid rgba(255,208,116,.31);border-radius:12px;background:linear-gradient(150deg,#4b5a37,#27372a);text-align:center;min-height:138px}
    .army-card img{height:76px;width:100%;object-fit:contain;filter:drop-shadow(0 4px 7px rgba(0,0,0,.38))}
    .army-card-name{font:400 .78rem 'Lilita One',sans-serif;color:#fff0d3;min-height:31px;display:flex;align-items:center;justify-content:center}
    .spell-card{padding:8px 6px;border:1px solid rgba(188,139,255,.36);border-radius:11px;background:linear-gradient(150deg,#49365b,#282237);text-align:center;min-height:120px}
    .spell-card img{height:60px;width:100%;object-fit:contain;filter:drop-shadow(0 3px 7px rgba(0,0,0,.42))}
    .spell-card-name{font:400 .68rem 'Lilita One',sans-serif;color:#f5e9ff;min-height:30px;display:flex;justify-content:center;align-items:center}
    .attack-panel{padding:14px;border:1px solid rgba(255,198,118,.28);border-radius:14px;background:linear-gradient(150deg,rgba(83,53,36,.96),rgba(34,29,24,.98));box-shadow:0 10px 22px rgba(0,0,0,.25)}
    .advisor-card{border:1px solid rgba(200,159,255,.38);border-radius:15px;padding:14px;background:radial-gradient(circle at 10% 0%,rgba(180,119,255,.22),transparent 43%),linear-gradient(145deg,#403452,#201d2a);box-shadow:0 10px 24px rgba(0,0,0,.26)}
    .advisor-portrait{height:145px;width:100%;object-fit:contain;filter:drop-shadow(0 5px 10px rgba(0,0,0,.46));animation:heroIdle 5s ease-in-out infinite}
    .victory-preview{border:2px solid #ffe07b;border-radius:14px;padding:17px;background:radial-gradient(circle at 50% 100%,rgba(255,174,41,.28),transparent 55%),linear-gradient(145deg,#59421e,#2d291d);text-align:center;animation:victoryPop .5s cubic-bezier(.2,.9,.2,1) both}
    .victory-stars{font-size:2.4rem;letter-spacing:.2em;color:#ffe66f;text-shadow:0 2px 16px #ff8b24;animation:starGlow 1s ease-in-out infinite alternate}
    .victory-copy{font:400 1rem 'Lilita One',sans-serif;color:#fff2c9;margin-top:5px}
    @keyframes victoryPop{0%{transform:scale(.82);opacity:0}100%{transform:scale(1);opacity:1}}
    @keyframes starGlow{from{filter:brightness(.92);transform:scale(.99)}to{filter:brightness(1.25);transform:scale(1.04)}}
    .draft-status{padding:9px 11px;border:1px solid rgba(255,214,130,.3);border-radius:10px;background:rgba(0,0,0,.2);color:#f1dfbd;font:800 .68rem 'Nunito Sans',sans-serif}
    @media(max-width:800px){.room-banner{min-height:155px}.room-banner-copy{padding:20px}.room-banner-mark{display:none}.battlefield-stage{min-height:490px}.battlefield-stage-copy{padding:18px 17px 185px}.battlefield-hero-lineup{left:10px;right:10px;gap:6px}.battlefield-hero{width:82px;padding:6px 4px}.battlefield-hero img{height:67px}.battlefield-ai-seal{display:none}}
    @media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important}}
    </style>
    """,
    unsafe_allow_html=True,
)

# Install the shared fantasy UI theme once for the whole app.
ui.inject_theme()


# Original village panorama illustration. Authentic hero/spell/equipment PNGs
# are loaded from the locally-installed Supercell Fan Kit-derived asset pack.
VILLAGE_SCENE = """
<svg viewBox="0 0 1200 290" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
<defs>
 <linearGradient id="sky" x2="0" y2="1"><stop stop-color="#92bd74"/><stop offset="1" stop-color="#d6ca80"/></linearGradient>
 <linearGradient id="hill" x2="0" y2="1"><stop stop-color="#79a653"/><stop offset="1" stop-color="#335f36"/></linearGradient>
 <linearGradient id="roof" x2="0" y2="1"><stop stop-color="#d77c37"/><stop offset="1" stop-color="#853b26"/></linearGradient>
</defs>
<rect width="1200" height="290" fill="url(#sky)"/>
<circle cx="970" cy="47" r="35" fill="#ffe89b" opacity=".6"/>
<g class="cloud" fill="#fff2c7" opacity=".48"><ellipse cx="180" cy="54" rx="74" ry="17"/><ellipse cx="218" cy="45" rx="38" ry="23"/><ellipse cx="805" cy="67" rx="70" ry="15"/></g>
<g class="cloud c2" fill="#fff4d2" opacity=".32"><ellipse cx="485" cy="36" rx="82" ry="15"/><ellipse cx="526" cy="31" rx="42" ry="21"/></g>
<path d="M0 178Q170 95 350 178T720 160T1200 166V290H0Z" fill="#719851"/>
<path d="M0 218Q190 135 390 214T800 205T1200 194V290H0Z" fill="url(#hill)"/>
<g fill="#2e6136"><path d="M25 198l35-71 35 71z"/><path d="M75 214l29-59 29 59z"/><path d="M1050 195l43-82 43 82z"/><path d="M1110 215l32-66 32 66z"/></g>
<g opacity=".55" stroke="#e6c978" stroke-width="5" fill="none"><path d="M0 247q230-30 435 0t440 0 325-4"/></g>
<g transform="translate(470 93)">
 <rect x="0" y="64" width="250" height="126" rx="8" fill="#9b7448" stroke="#f5d487" stroke-width="5"/>
 <path d="M-15 69L125 0 265 69Z" fill="url(#roof)" stroke="#ffda8c" stroke-width="5"/>
 <rect x="88" y="112" width="73" height="78" rx="8" fill="#4b3022" stroke="#e8bd6c" stroke-width="5"/>
 <path d="M105 112v-25h40v25" fill="#e7bd67"/>
 <rect x="24" y="91" width="42" height="47" rx="7" fill="#4b3224" stroke="#f4d28a" stroke-width="4"/>
 <rect x="187" y="91" width="42" height="47" rx="7" fill="#4b3224" stroke="#f4d28a" stroke-width="4"/>
 <path d="M125 1v-42" stroke="#6b4325" stroke-width="5"/><path d="M128-39l59 18-59 20z" fill="#d74735" stroke="#f5d58b" stroke-width="3"/>
 <rect x="110" y="-10" width="30" height="33" rx="7" fill="#c28e42" stroke="#ffe1a0" stroke-width="3"/>
</g>
<g transform="translate(250 154)">
 <rect x="0" y="36" width="105" height="72" fill="#b48b5a" stroke="#f2cd84" stroke-width="4"/>
 <path d="M-8 38L52-2 113 38Z" fill="#a74a2b" stroke="#ffce79" stroke-width="4"/>
 <rect x="39" y="70" width="29" height="38" fill="#523522"/>
 <path d="M52-3v-27" stroke="#6b4325" stroke-width="4"/><path d="M55-28l34 10-34 11z" fill="#b62f2a"/>
</g>
<g transform="translate(790 150)">
 <rect x="0" y="42" width="116" height="68" fill="#9f784a" stroke="#f2cc7c" stroke-width="4"/>
 <path d="M-10 43L58 0 126 43Z" fill="#7a4c32" stroke="#f2cc7c" stroke-width="4"/>
 <rect x="42" y="70" width="31" height="40" fill="#3d281d"/>
</g>
<g fill="#9f763a" stroke="#f5d38a" stroke-width="3">
 <circle cx="410" cy="209" r="20"/><circle cx="730" cy="216" r="17"/><circle cx="935" cy="220" r="22"/>
</g>
<g fill="#f3cb72" opacity=".55"><circle cx="145" cy="222" r="5"/><circle cx="180" cy="202" r="4"/><circle cx="1010" cy="237" r="5"/><circle cx="1060" cy="225" r="4"/></g>
<path d="M0 263q200-17 400 2t400-2 400 0v27H0Z" fill="#244c2d" opacity=".5"/>
</svg>
"""


# ---------------------------------------------------------------------------
# Shared state / navigation / top HUD
# ---------------------------------------------------------------------------

state = load_state()
meta = state.get("meta") if isinstance(state.get("meta"), dict) else {}
player = state.get("player") if isinstance(state.get("player"), dict) else {}
resources = state.get("resources") if isinstance(state.get("resources"), dict) else {}
builders = state.get("builders") if isinstance(state.get("builders"), dict) else {}
laboratory = state.get("laboratory") if isinstance(state.get("laboratory"), dict) else {}
heroes = [h for h in state.get("heroes", []) if isinstance(h, dict)] if isinstance(state.get("heroes", []), list) else []
wars = [w for w in state.get("wars", []) if isinstance(w, dict)] if isinstance(state.get("wars", []), list) else []
recommendations = [r for r in state.get("recommendations", []) if isinstance(r, dict)] if isinstance(state.get("recommendations", []), list) else []
origin_label, origin_copy = data_origin(meta)

player_name = player.get("name", "Chief")
town_hall = player.get("town_hall_level", "—")

PAGES = [
    "🏰  Command Centre",
    "🛠️  Base Intelligence",
    "🦸  Hero Hall",
    "🧙  Strategy Lab",
    "⚔️  Battle Intelligence",
    "📚  Game Codex",
    "🧠  AI Dispatches",
    "🔥  Attack",
]

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brandcrest">⚔</div><div><div class="brandname">S.C.O.U.T.</div>'
        '<div class="brandsub">Strategic Clash Operations</div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="section-kicker" style="margin:0 0 8px 3px">YOUR COMMAND DECK</div>', unsafe_allow_html=True)
    page = st.radio("Navigation", PAGES, label_visibility="collapsed")
    st.markdown(
        '<div class="sidebar-status"><b>● KINGDOM SYSTEM ONLINE</b><span>Local JSON loaded · Offline capable</span></div>'
        '<div class="sidebar-foot">⚔ BATTLE INTELLIGENCE<br>Computer Vision integration point<br><br>'
        '⚒ VILLAGE INTELLIGENCE<br>Economy and war scheduling<br><br>👑 CHIEF’S AUTHORITY<br>Every action requires player approval</div>',
        unsafe_allow_html=True,
    )

top_left, top_right = st.columns([1.1, .9], gap="small")
with top_left:
    st.markdown(
        f'<div class="topbar"><div><div class="top-kicker">MULTI-AGENT HYBRID AI WAR ROOM</div>'
        f'<div class="top-title">KINGDOM COMMAND</div><div class="top-sub">Welcome back, {esc(player_name)} · Your next move starts here</div></div></div>',
        unsafe_allow_html=True,
    )
with top_right:
    search = st.text_input("Search your kingdom", placeholder="Search heroes, upgrades, spells…", label_visibility="collapsed", key="global_search")
    st.markdown(
        f'<div style="display:flex;justify-content:flex-end;gap:6px;flex-wrap:wrap;margin-top:5px">'
        f'<span class="top-badge green">● LOCAL MODE</span><span class="top-badge gold">{esc(origin_label)}</span>'
        f'<span class="top-badge">TH {esc(town_hall)}</span></div>',
        unsafe_allow_html=True,
    )

resource_cols = st.columns(3, gap="small")
with resource_cols[0]:
    resource_card("GOLD", "gold", resources.get("gold"), resources.get("gold_capacity"))
with resource_cols[1]:
    resource_card("ELIXIR", "elixir", resources.get("elixir"), resources.get("elixir_capacity"))
with resource_cols[2]:
    resource_card("DARK ELIXIR", "dark", resources.get("dark_elixir"), resources.get("dark_elixir_capacity"))

# Search is deliberately a filter, not an API call or a source of new game facts.
if search.strip():
    q = search.strip().casefold()
    hits: list[tuple[str, str]] = []
    for hero in heroes:
        if q in str(hero.get("name", "")).casefold():
            hits.append(("Hero", f'{hero.get("name")} · Level {hero.get("level", "—")}'))
    for item in builders.get("active_upgrades", []) if isinstance(builders.get("active_upgrades", []), list) else []:
        if isinstance(item, dict) and q in str(item.get("name", "")).casefold():
            hits.append(("Upgrade", f'{item.get("name")} · {remaining(item.get("completion_at"))}'))
    for war in wars:
        if q in str(war.get("name", "")).casefold():
            hits.append(("War", f'{war.get("name")} · {date_label(war.get("start_at"))}'))
    for item in recommendations:
        if q in (str(item.get("title", "")) + " " + str(item.get("reason", ""))).casefold():
            hits.append(("Recommendation", str(item.get("title", ""))))
    if hits:
        st.markdown('<div class="game-panel" style="margin:5px 0 10px"><div class="panel-tag">KINGDOM SEARCH</div>', unsafe_allow_html=True)
        for kind, detail in hits[:8]:
            st.markdown(f'<div class="feed-row"><div class="feed-icon">⌕</div><div><div class="feed-name">{esc(kind)}</div><div class="feed-copy">{esc(detail)}</div></div></div>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    else:
        st.info("No matching records in the local village state.")

# Dynamic countdown panel refreshes independently every 30 seconds.
@st.fragment(run_every="30s")
def live_countdown(label: str, value: Any, style: str = "timer"):
    st.markdown(f'<div class="{esc(style)}">{esc(label)} · {esc(remaining(value))}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Kingdom Overview
# ---------------------------------------------------------------------------

if page == PAGES[0]:
    room_banner("HOME VILLAGE", "COMMAND CENTRE", "A calm view of your kingdom, economy and next move.", "game/sceneries/classic_scenery.webp", "command")
    section("KINGDOM OVERVIEW", "THE KINGDOM IS ALIVE", "Your village command deck · local account state")
    king_image = image_html("heroes/barbarian_king.png", "Barbarian King", "banner-king", "INSTALL GAME ART")
    queen_image = image_html("heroes/archer_queen.png", "Archer Queen", "banner-queen", "INSTALL GAME ART")
    st.markdown(
        f'<div class="kingdom-banner"><div class="banner-village">{VILLAGE_SCENE}</div>'
        f'<div class="kingdom-copy"><div class="kingdom-kicker">⚜ WELCOME TO YOUR KINGDOM</div>'
        f'<div class="kingdom-title">CHIEF {esc(player_name).upper()}<br>YOUR VILLAGE AWAITS.</div>'
        f'<div class="kingdom-desc">A living view of your resources, heroes, builders, research and war schedule. '
        f'Your AI strategist watches the details; you make the decisions.</div>'
        f'<div class="kingdom-tags"><span class="top-badge gold">TOWN HALL {esc(town_hall)}</span>'
        f'<span class="top-badge">{esc(origin_label)}</span><span class="top-badge">STRATEGIC COMMAND</span></div></div>'
        f'<div class="kingdom-art"><div style="height:100%;display:flex;align-items:flex-end;gap:-10px">{king_image}{queen_image}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="notice"><b>{esc(origin_label)}:</b> {esc(origin_copy)} Nothing here is a live sync with the game client.</div>', unsafe_allow_html=True)

    # AI coach and kingdom readiness.
    advisor, readiness = st.columns([1.1, .9], gap="medium")
    with advisor:
        section("THE ROYAL COUNCIL", "YOUR GRAND STRATEGIST", "Character-led intelligence · agent integration slot", "purple")
        first = recommendations[0] if recommendations else None
        ai_title = first.get("title", "No urgent orders, Chief!") if first else "Your strategist is ready."
        ai_reason = first.get("reason", "No reason was supplied.") if first else "When the economy and war agents connect, this space will explain the next best upgrade and flag hero conflicts."
        warden = image_html("heroes/grand_warden.png", "Grand Warden", "advisor-image", "INSTALL GAME ART")
        st.markdown(
            f'<div class="game-panel ai"><div class="ai-layout"><div class="ai-portrait">{warden}</div><div>'
            f'<div class="ai-kicker">✦ THE GRAND STRATEGIST · AI COACH</div><div class="ai-title">{esc(ai_title)}</div>'
            f'<div class="ai-body">{esc(ai_reason)}</div><div style="margin-top:9px">{pill("LOCAL RECOMMENDATION" if first else "ORCHESTRATION PENDING", "medium" if first else "neutral")}</div>'
            f'</div></div></div>',
            unsafe_allow_html=True,
        )
        p1, p2, p3 = st.columns(3)
        prompts = ["Prioritize my builders", "Check hero war conflicts", "Explain my next upgrade"]
        for col, prompt in zip([p1, p2, p3], prompts, strict=False):
            with col:
                if st.button(prompt, key=f"coach_{prompt}", use_container_width=True):
                    st.session_state["coach_prompt"] = prompt
        if st.session_state.get("coach_prompt"):
            st.caption(f'Prompt prepared: {st.session_state["coach_prompt"]} · connect the AI Orchestration interface to generate a response.')
    with readiness:
        section("KINGDOM READINESS", "HOW'S THE VILLAGE LOOKING?", "Calculated only from fields present in the JSON")
        available = builders.get("available")
        total = builders.get("total")
        try:
            occupied = max(0, int(total) - int(available)) if available is not None and total is not None else None
        except (ValueError, TypeError):
            occupied = None
        upgrading_heroes = sum(1 for hero in heroes if hero.get("upgrading"))
        st.markdown(
            f'<div class="game-panel"><div class="panel-tag">LIVE VILLAGE SNAPSHOT</div>'
            f'<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:9px">'
            f'<div class="mini-stat"><div class="mini-value">{esc(str(available) if available is not None else "—")}/{esc(str(total) if total is not None else "—")}</div><div class="mini-label">BUILDERS FREE</div></div>'
            f'<div class="mini-stat"><div class="mini-value">{esc(str(occupied) if occupied is not None else "—")}</div><div class="mini-label">BUILDERS BUSY</div></div>'
            f'<div class="mini-stat"><div class="mini-value">{upgrading_heroes}</div><div class="mini-label">HEROES UPGRADING</div></div>'
            f'<div class="mini-stat"><div class="mini-value">{len(wars)}</div><div class="mini-label">WAR RECORDS</div></div>'
            f'</div><div class="panel-copy" style="margin-top:10px">Laboratory · {esc("Available" if laboratory.get("available") else "Research in progress")}<br>'
            f'Current research · {esc(laboratory.get("current_upgrade", "Not supplied"))}</div></div>',
            unsafe_allow_html=True,
        )

    section("YOUR KINGDOM", "THE FOUR CORNERS OF YOUR EMPIRE", "Choose a room from the command deck to inspect it")
    q1, q2, q3, q4 = st.columns(4, gap="small")

    attack_rate = player.get("performance", {}).get("attack_win_rate") if isinstance(player.get("performance"), dict) else None
    with q1:
        st.markdown(
            f'<div class="quad red"><div class="quad-icon">🏹</div><div class="quad-kicker">ATTACK INTELLIGENCE</div>'
            f'<div class="quad-value">{esc(str(attack_rate)+"%" if attack_rate is not None else "—")}</div>'
            f'<div class="quad-title">Battle win rate</div><div class="quad-note">{"Player data provided" if attack_rate is not None else "Attack history not synced"}</div></div>',
            unsafe_allow_html=True,
        )
    with q2:
        st.markdown(
            f'<div class="quad"><div class="quad-icon">⚒</div><div class="quad-kicker">BUILDER GUILD</div>'
            f'<div class="quad-value">{esc(str(occupied) if occupied is not None else "—")}</div>'
            f'<div class="quad-title">Builders at work</div><div class="quad-note">{esc(str(available) if available is not None else "—")} free · {esc(str(total) if total is not None else "—")} total</div></div>',
            unsafe_allow_html=True,
        )
    with q3:
        st.markdown(
            f'<div class="quad purple"><div class="quad-icon">🧪</div><div class="quad-kicker">ARCANE LAB</div>'
            f'<div class="quad-value">{esc("READY" if laboratory.get("available") else "BUSY")}</div>'
            f'<div class="quad-title">Research chamber</div><div class="quad-note">{esc(laboratory.get("current_upgrade", "No task supplied"))}</div></div>',
            unsafe_allow_html=True,
        )
    with q4:
        st.markdown(
            f'<div class="quad"><div class="quad-icon">🛡</div><div class="quad-kicker">HERO HALL</div>'
            f'<div class="quad-value">{len(heroes)}</div><div class="quad-title">Heroes in local state</div>'
            f'<div class="quad-note">{upgrading_heroes} marked as upgrading</div></div>',
            unsafe_allow_html=True,
        )

    left, right = st.columns([1.05, .95], gap="medium")
    with left:
        section("BUILDERS' GUILD", "WHAT'S UNDER CONSTRUCTION", "Timers refresh automatically while this panel is open")
        active = builders.get("active_upgrades", []) if isinstance(builders.get("active_upgrades", []), list) else []
        if active:
            for item in active:
                if not isinstance(item, dict):
                    continue
                st.markdown(
                    f'<div class="builder-card"><div class="builder-icon">⚒</div><div class="builder-info">'
                    f'<div class="builder-name">{esc(item.get("name", "Unnamed upgrade"))}</div>'
                    f'<div class="builder-date">Finish · {esc(date_label(item.get("completion_at")))}</div></div>'
                    f'<div class="builder-count">{esc(remaining(item.get("completion_at")))}</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            empty_panel("THE BUILDERS ARE WAITING", "No active upgrades have been entered in village_state.json.", "⚒")
    with right:
        section("HERO GARRISON", "YOUR GUARDIANS", "Actual portraits · levels/status from local data", "red")
        if heroes:
            hero_html = '<div class="game-panel">'
            for hero in heroes:
                hero_name = str(hero.get("name", "Unknown hero"))
                path = HERO_ASSETS.get(hero_name, "")
                art = image_html(path, hero_name, "roster-mini", "NO ART")
                upgrading = bool(hero.get("upgrading"))
                hero_html += (
                    f'<div class="feed-row"><div style="width:45px;height:47px;display:flex;align-items:center;justify-content:center">{art}</div>'
                    f'<div style="flex:1"><div class="feed-name">{esc(hero_name)} · Lvl {esc(hero.get("level", "—"))}</div>'
                    f'<div class="feed-copy">{esc(remaining(hero.get("completion_at")) if upgrading else "No active upgrade recorded")}</div></div>'
                    f'{pill("UPGRADING" if upgrading else "AVAILABLE", "medium" if upgrading else "good")}</div>'
                )
            hero_html += "</div>"
            st.markdown(hero_html, unsafe_allow_html=True)
        else:
            empty_panel("NO HERO DATA", "Hero names, levels and upgrade state are not present in your local JSON.", "🛡")

    # Laboratory and war radar
    lab_col, war_col = st.columns([.9, 1.1], gap="medium")
    with lab_col:
        section("ARCANE LABORATORY", "SPELL RESEARCH", "Current task and completion timer", "purple")
        lab_name = str(laboratory.get("current_upgrade", "Research not supplied"))
        icon_path = "spells/lightning.png" if "lightning" in lab_name.casefold() else "spells/rage.png"
        spell_icon = image_html(icon_path, lab_name, "lab-spell-art", "INSTALL GAME ART")
        st.markdown(
            f'<div class="game-panel ai"><div style="display:flex;align-items:center;gap:12px">'
            f'<div style="width:90px;height:90px;display:flex;align-items:center;justify-content:center">{spell_icon}</div>'
            f'<div><div class="panel-tag">CURRENT RESEARCH</div><div class="panel-title">{esc(lab_name)}</div>'
            f'{pill("AVAILABLE" if laboratory.get("available") else "BUSY", "good" if laboratory.get("available") else "medium")}'
            f'<div class="panel-copy" style="margin-top:6px">{esc(remaining(laboratory.get("completion_at")))}</div></div></div></div>',
            unsafe_allow_html=True,
        )
    with war_col:
        section("WAR RADAR", "NEXT CLAN ENGAGEMENT", "Schedule from local state", "red")
        if wars:
            war = wars[0]
            start_at = war.get("start_at")
            st.markdown(
                f'<div class="game-panel battle"><div class="panel-tag">CLAN WAR · SCHEDULED</div>'
                f'<div class="panel-title">{esc(war.get("name", "Clan War"))}</div>'
                f'<div class="panel-copy">Starts · {esc(date_label(start_at))}<br>Ends · {esc(date_label(war.get("end_at")))}</div>',
                unsafe_allow_html=True,
            )
            live_countdown("WAR START", start_at, "timer war-timer")
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            empty_panel("NO WAR SCHEDULED", "Enter a known war start and end time to populate the radar.", "⚔")

    section("KEEP NOTICEBOARD", "LATEST INTELLIGENCE", "Recent recommendations and known events")
    notices: list[tuple[str, str, str, str]] = []
    for rec in recommendations[:3]:
        notices.append(("✦", str(rec.get("title", "Recommendation")), str(rec.get("reason", "")), str(rec.get("priority", "Info"))))
    for war in wars[:2]:
        notices.append(("⚔", str(war.get("name", "Clan War")), f"Starts · {date_label(war.get('start_at'))}", "WAR"))
    if notices:
        for icon, heading, copy, priority in notices[:5]:
            tone = "high" if priority.lower() == "high" else "medium" if priority.lower() in {"medium", "war"} else "neutral"
            st.markdown(
                f'<div class="feed-row"><div class="feed-icon">{esc(icon)}</div><div style="flex:1">'
                f'<div class="feed-name">{esc(heading)}</div><div class="feed-copy">{esc(copy)}</div></div>'
                f'{pill(priority.upper(), tone)}</div>',
                unsafe_allow_html=True,
            )
    else:
        empty_panel("THE NOTICEBOARD IS QUIET", "No recommendations or events have been recorded.")


# ---------------------------------------------------------------------------
# Village Intelligence
# ---------------------------------------------------------------------------

elif page == PAGES[1]:
    room_banner("BUILDER'S WORKSHOP", "BASE INTELLIGENCE", "Builder queues, research capacity and village readiness.", "game/sceneries/toy_workshop_scenery.webp", "workshop")
    section("VILLAGE INTELLIGENCE", "YOUR VILLAGE, UP CLOSE", "Resource stores · builders · research · heroes · war calendar")
    st.markdown(f'<div class="notice"><b>{esc(origin_label)}:</b> {esc(origin_copy)}</div>', unsafe_allow_html=True)
    left, right = st.columns([1.03, .97], gap="medium")
    with left:
        section("CONSTRUCTION YARD", "BUILDER STATUS", "Active construction and availability")
        c1, c2 = st.columns(2)
        c1.metric("Builders available", builders.get("available", "—"))
        c2.metric("Total builders", builders.get("total", "—"))
        active = builders.get("active_upgrades", []) if isinstance(builders.get("active_upgrades", []), list) else []
        if active:
            for item in active:
                if isinstance(item, dict):
                    st.markdown(
                        f'<div class="builder-card"><div class="builder-icon">⚒</div><div class="builder-info">'
                        f'<div class="builder-name">{esc(item.get("name", "Upgrade"))}</div>'
                        f'<div class="builder-date">Finish · {esc(date_label(item.get("completion_at")))}</div></div>'
                        f'<div class="builder-count">{esc(remaining(item.get("completion_at")))}</div></div>',
                        unsafe_allow_html=True,
                    )
        else:
            empty_panel("NO BUILDER QUEUE", "No active builder upgrades are listed.")
    with right:
        section("ARCANE LAB", "RESEARCH STATUS", "Current research and countdown", "purple")
        lab_busy = not bool(laboratory.get("available"))
        st.markdown(
            f'<div class="game-panel ai"><div class="panel-tag">LABORATORY</div>'
            f'<div class="panel-title">{esc(laboratory.get("current_upgrade", "No research supplied"))}</div>'
            f'{pill("BUSY" if lab_busy else "AVAILABLE", "medium" if lab_busy else "good")}'
            f'<div class="panel-copy" style="margin-top:10px">Expected completion · {esc(date_label(laboratory.get("completion_at")))}</div>',
            unsafe_allow_html=True,
        )
        live_countdown("RESEARCH TIMER", laboratory.get("completion_at"))
        st.markdown("</div>", unsafe_allow_html=True)

    section("HERO GARRISON", "MEET YOUR HEROES", "Game portraits · current level and availability", "red")
    if heroes:
        hero_cols = st.columns(min(4, len(heroes)), gap="small")
        for idx, hero in enumerate(heroes):
            with hero_cols[idx % len(hero_cols)]:
                name = str(hero.get("name", "Unknown hero"))
                path = HERO_ASSETS.get(name, "")
                art = image_html(path, name, "village-hero-img", "INSTALL GAME ART")
                upgrading = bool(hero.get("upgrading"))
                st.markdown(
                    f'<div class="hero-card {"upgrading" if upgrading else ""}"><div class="hero-image">{art}</div>'
                    f'<div class="hero-name">{esc(name)}</div><div class="hero-meta"><span class="hero-level">LVL {esc(hero.get("level", "—"))}</span>'
                    f'{pill("UPGRADING" if upgrading else "AVAILABLE", "medium" if upgrading else "good")}</div>'
                    f'<div class="hero-timer">{esc(remaining(hero.get("completion_at")) if upgrading else "No active upgrade recorded")}</div></div>',
                    unsafe_allow_html=True,
                )
    else:
        empty_panel("HEROES NOT SYNCED", "Add hero name, level and upgrade status to village_state.json.", "🦸")

    section("CLAN WAR CALENDAR", "KNOWN WAR WINDOWS", "Only the dates recorded in the local state", "red")
    if wars:
        for war in wars:
            st.markdown(
                f'<div class="game-panel battle" style="margin-bottom:8px"><div class="panel-tag">CLAN WAR</div>'
                f'<div class="panel-title">{esc(war.get("name", "Clan War"))}</div>'
                f'<div class="panel-copy">START · {esc(date_label(war.get("start_at")))}<br>END · {esc(date_label(war.get("end_at")))}</div></div>',
                unsafe_allow_html=True,
            )
    else:
        empty_panel("NO WAR WINDOW", "No upcoming war details are entered.")


# ---------------------------------------------------------------------------
# Hero Hall
# ---------------------------------------------------------------------------

elif page == PAGES[2]:
    room_banner("HALL OF CHAMPIONS", "HERO HALL", "Meet the guardians recorded in your village and inspect their equipment.", "game/sceneries/champion_scenery.webp", "heroes")
    section("HERO HALL", "THE GUARDIANS OF YOUR KINGDOM", "Inspect player heroes, upgrade state and equipped items", "red")
    if not heroes:
        empty_panel("NO HERO DATA", "The local village state does not contain hero records.", "🦸")
    else:
        hero_names = [str(h.get("name", "Unknown hero")) for h in heroes]
        selected_name = st.selectbox("Inspect a hero", hero_names)
        selected = find_hero(selected_name, heroes) or heroes[0]
        hero_path = HERO_ASSETS.get(selected_name, "")
        large_art = image_html(hero_path, selected_name, "hero-detail-art", "INSTALL GAME ART")
        upgrading = bool(selected.get("upgrading"))
        left, right = st.columns([.85, 1.15], gap="large")
        with left:
            st.markdown(
                f'<div class="hero-card {"upgrading" if upgrading else ""}" style="min-height:330px">'
                f'<div class="hero-image" style="height:235px">{large_art}</div><div class="hero-name">{esc(selected_name)}</div>'
                f'<div class="hero-meta"><span class="hero-level">LEVEL {esc(selected.get("level", "—"))}</span>'
                f'{pill("UPGRADING" if upgrading else "AVAILABLE", "medium" if upgrading else "good")}</div></div>',
                unsafe_allow_html=True,
            )
        with right:
            section("HERO PROFILE", selected_name.upper(), "Player-entered hero state")
            st.markdown(
                f'<div class="game-panel"><div class="mini-stat"><div class="mini-value">LEVEL {esc(selected.get("level", "—"))}</div>'
                f'<div class="mini-label">CURRENT LEVEL IN LOCAL STATE</div></div>'
                f'<div class="panel-copy" style="margin-top:11px">Status · {esc("Upgrading" if upgrading else "Not marked as upgrading")}<br>'
                f'Completion · {esc(date_label(selected.get("completion_at")))}</div></div>',
                unsafe_allow_html=True,
            )
            if upgrading:
                live_countdown("UPGRADE TIMER", selected.get("completion_at"))
            section("EQUIPMENT LOADOUT", "YOUR EQUIPPED GEAR", "Only equipment explicitly present in this hero's JSON record", "purple")
            equipped = hero_equipment(selected)
            if equipped:
                cols = st.columns(2)
                for idx, gear in enumerate(equipped[:2]):
                    if isinstance(gear, dict):
                        gear_name = str(gear.get("name", "Equipment"))
                        level = gear.get("level")
                    else:
                        gear_name, level = str(gear), None
                    known_path = None
                    for label, path, _owner in EQUIPMENT_ASSETS:
                        if label.casefold() == gear_name.casefold():
                            known_path = path
                            break
                    with cols[idx % 2]:
                        art = image_html(known_path, gear_name, "equipment-art", "NO MATCHING ART") if known_path else '<div class="asset-fallback equipment-art"><span>?</span><small>NO MATCHING ART</small></div>'
                        st.markdown(
                            f'<div class="codex-card"><div class="codex-image">{art}</div><div class="codex-name">{esc(gear_name)}</div>'
                            f'<div class="codex-meta">Level {esc(level if level is not None else "Not supplied")}</div>{pill("PLAYER DATA", "good")}</div>',
                            unsafe_allow_html=True,
                        )
            else:
                empty_panel("LOADOUT NOT SYNCED", "No equipped items were supplied. Browse the gear codex for reference artwork, not an ownership claim.", "🧰")
    section("HERO INTELLIGENCE", "ROSTER SUMMARY", "Numbers are calculated from the supplied hero records")
    c1, c2, c3 = st.columns(3)
    c1.metric("Heroes recorded", len(heroes))
    c2.metric("Upgrading", sum(1 for h in heroes if h.get("upgrading")))
    c3.metric("Not upgrading", sum(1 for h in heroes if not h.get("upgrading")))


# ---------------------------------------------------------------------------
# Upgrade Forge
# ---------------------------------------------------------------------------

elif page == PAGES[3]:
    room_banner("ARCANE RESEARCH", "STRATEGY LAB", "Test upgrade affordability and inspect research capacity using supplied values.", "game/sceneries/crystal_caverns_scenery.webp", "arcane")
    st.markdown("### War-aware upgrade schedule")
    now = datetime.now().astimezone()
    schedule = plan_upgrades(state, now)
    problems = verify_schedule(state, schedule, now)
    for alert in schedule["alerts"]:
        st.warning(alert)
    if problems:
        st.error("Chief Reviewer rejected the schedule: " + " ".join(problems))
    else:
        st.success("Chief Reviewer checked builders, Laboratory, funds and war timing.")
        st.markdown("**Start now**")
        _display_text_list(
            [f"{u['name']}: {u['cost']:,} {u['resource'].replace('_', ' ')}, {u['duration_hours']} h"
             for u in schedule["start"]],
            "Nothing can safely start right now.",
        )
    st.markdown("**Deferred**")
    _display_text_list(
        [f"{u['name']}: {u['reason']}" for u in schedule["deferred"]], "Nothing deferred."
    )
    section("UPGRADE & ECONOMY AGENT", "THE UPGRADE FORGE", "Affordability · idle builders · resource allocation")
    st.markdown('<div class="notice"><b>DATA RULE:</b> The scheduled upgrades, prices and durations in the bundled data are demo values. The quick calculator below evaluates only values you enter; it does not claim to know Clash upgrade prices.</div>', unsafe_allow_html=True)
    active = builders.get("active_upgrades", []) if isinstance(builders.get("active_upgrades", []), list) else []
    idle = builders.get("available")
    a, b, c = st.columns(3)
    a.metric("Idle builders", idle if idle is not None else "—")
    b.metric("Gold balance", num(resources.get("gold")))
    c.metric("Elixir balance", num(resources.get("elixir")))
    left, right = st.columns([1.05, .95], gap="medium")
    with left:
        section("QUICK AFFORDABILITY CHECK", "TEST A CANDIDATE UPGRADE", "Enter a candidate cost from a trusted source")
        with st.form("upgrade_affordability"):
            candidate_name = st.text_input("Upgrade name", placeholder="e.g. Archer Tower")
            currency = st.selectbox("Required resource", ["gold", "elixir", "dark_elixir"])
            cost = st.number_input("Cost", min_value=0, step=100000, value=0)
            duration = st.text_input("Expected duration (optional)", placeholder="e.g. 2d 12h")
            submitted = st.form_submit_button("CHECK AFFORDABILITY", use_container_width=True)
        if submitted:
            balance = resources.get(currency)
            if not candidate_name.strip():
                st.warning("Enter a name for this candidate.")
            elif not isinstance(balance, (int, float)):
                st.warning(f"{currency.title()} balance is not available in local state.")
            elif cost <= 0:
                st.warning("Enter a cost greater than zero.")
            elif balance >= cost:
                st.success(f"Affordable based on entered values: {candidate_name} · remaining {num(balance - cost)} {currency}.")
                st.session_state["upgrade_preview"] = {"name": candidate_name, "cost": int(cost), "currency": currency, "duration": duration}
            else:
                st.error(f"Not affordable from the recorded balance. Shortfall: {num(cost - balance)} {currency}.")
                st.session_state["upgrade_preview"] = None
        preview = st.session_state.get("upgrade_preview")
        if preview:
            st.markdown(
                f'<div class="game-panel"><div class="panel-tag">LOCAL PREVIEW · NOT SAVED TO GAME</div>'
                f'<div class="panel-title">{esc(preview["name"])}</div><div class="panel-copy">Cost · {num(preview["cost"])} {esc(preview["currency"])}<br>'
                f'Duration · {esc(preview["duration"] or "Not supplied")}<br>Action · Player decides; no game action is triggered.</div></div>',
                unsafe_allow_html=True,
            )
    with right:
        section("BUILDER ALLOCATION", "CONSTRUCTION CAPACITY", "Use the queue to spot idle capacity")
        if idle is None:
            empty_panel("BUILDER STATE MISSING", "Enter available and total builder counts.")
        elif int(idle) > 0:
            st.markdown(
                f'<div class="game-panel"><div class="panel-tag">CAPACITY OPPORTUNITY</div>'
                f'<div class="mini-value">{esc(idle)} BUILDER(S) AVAILABLE</div>'
                f'<div class="panel-copy">There is recorded idle construction capacity. A specific building recommendation requires verified candidate costs, durations and prerequisites.</div></div>',
                unsafe_allow_html=True,
            )
        else:
            empty_panel("ALL BUILDERS OCCUPIED", "No idle builder was recorded in the village state.", "⚒")
        section("LABORATORY", "RESEARCH CAPACITY", "Current research status", "purple")
        st.markdown(
            f'<div class="game-panel ai"><div class="panel-title">{esc(laboratory.get("current_upgrade", "No research supplied"))}</div>'
            f'{pill("AVAILABLE" if laboratory.get("available") else "BUSY", "good" if laboratory.get("available") else "medium")}'
            f'<div class="panel-copy" style="margin-top:7px">{esc(date_label(laboratory.get("completion_at")))}</div></div>',
            unsafe_allow_html=True,
        )
    section("AGENT REQUIREMENTS", "WHAT'S NEEDED FOR PRIORITIZED RECOMMENDATIONS", "This module will consume verified reference data")
    reqs = [
        ("UPGRADE CATALOGUE", "Candidate buildings, troops, spells and levels"),
        ("VERIFIED COSTS", "Resource cost per next-level upgrade"),
        ("DURATIONS", "Build or research time"),
        ("PREREQUISITES", "Town Hall and unlock restrictions"),
    ]
    cols = st.columns(4)
    for col, (head, body) in zip(cols, reqs, strict=False):
        with col:
            with col:
                st.markdown(f'<div class="game-panel"><div class="panel-tag">{esc(head)}</div><div class="panel-copy" style="margin-top:7px">{esc(body)}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# War Planner
# ---------------------------------------------------------------------------

elif page == PAGES[4]:
    room_banner("CLAN WAR ROOM", "BATTLE INTELLIGENCE", "Protect hero availability and prepare around recorded war windows.", "game/sceneries/dark_ages_scenery.webp", "war")
    section("WAR SCHEDULER AGENT", "THE CLAN WAR WAR-ROOM", "Protect hero availability before battle begins", "red")
    st.markdown('<div class="notice"><b>HOW CONFLICTS ARE CHECKED:</b> recorded hero completion timestamps are compared with the recorded war start. It is a local scheduling projection, not live game telemetry.</div>', unsafe_allow_html=True)
    if not wars:
        empty_panel("NO WAR WINDOWS", "Enter war start_at and end_at values in village_state.json to activate the schedule checker.", "⚔")
    for index, war in enumerate(wars, 1):
        start = dt(war.get("start_at"))
        end = dt(war.get("end_at"))
        section(f"ENGAGEMENT {index:02d}", str(war.get("name", "Clan War")), f'{date_label(war.get("start_at"))} → {date_label(war.get("end_at"))}', "red")
        if not start or not end:
            st.markdown('<div class="conflict alert"><div class="conflict-title">Incomplete war timing</div><div class="conflict-copy">Both start_at and end_at must be valid timestamps.</div></div>', unsafe_allow_html=True)
            continue
        live_countdown("WAR BEGINS", war.get("start_at"), "timer war-timer")
        if not heroes:
            empty_panel("HERO RECORDS MISSING", "Cannot determine hero-upgrade conflicts without hero state.")
        for hero in heroes:
            name = hero.get("name", "Unknown hero")
            if not hero.get("upgrading"):
                status, tone, reason, alert = "NO UPGRADE CONFLICT RECORDED", "good", "The local data does not mark this hero as upgrading.", ""
            else:
                finish = dt(hero.get("completion_at"))
                if not finish:
                    status, tone, reason, alert = "COMPLETION UNKNOWN", "medium", "Hero is marked upgrading, but no valid completion timestamp is available.", ""
                elif finish <= start:
                    status, tone, reason, alert = "PROJECTED READY BEFORE WAR", "good", f'Recorded finish is {date_label(hero.get("completion_at"))}.', ""
                elif finish <= end:
                    status, tone, reason, alert = "POTENTIAL WAR CONFLICT", "high", f'Hero is projected to finish after war begins: {date_label(hero.get("completion_at"))}.', " alert"
                else:
                    status, tone, reason, alert = "UPGRADE EXTENDS PAST WAR", "high", f'Hero is projected to finish after the war window: {date_label(hero.get("completion_at"))}.', " alert"
            st.markdown(
                f'<div class="conflict{alert}"><div style="display:flex;justify-content:space-between;align-items:center;gap:7px">'
                f'<div class="conflict-title">{esc(name)} · Level {esc(hero.get("level", "—"))}</div>{pill(status, tone)}</div>'
                f'<div class="conflict-copy">{esc(reason)}</div></div>',
                unsafe_allow_html=True,
            )
    st.markdown("""<div class="game-panel ai"><div class="panel-tag">CHIEF'S AUTHORITY</div><div class="panel-title">S.C.O.U.T. advises. You command.</div><div class="panel-copy">Alternative schedules can be recommended after the player confirms their war window. No upgrade is ever started, cancelled or changed automatically.</div></div>""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Full Game Codex — locally installed image catalogue
# ---------------------------------------------------------------------------

elif page == PAGES[5]:
    room_banner("THE ARCHIVE", "GAME CODEX", "A searchable library of troops, heroes, spells, equipment and defences.", "game/sceneries/clashy_constructs_scenery.webp", "codex")
    section("THE CLASH CODEX", "THE COMPLETE GAME ARMOURY", "Actual game art · searchable reference library · local images")
    st.markdown(
        '<div class="notice"><b>UNOFFICIAL REFERENCE LIBRARY:</b> Artwork and catalogue entries are community-maintained references. '
        'They are not proof that items are unlocked, owned, equipped or available at this player account level. '
        'No game-client connection or automation is used.</div>',
        unsafe_allow_html=True,
    )
    codex = load_game_codex()
    if not codex:
        st.warning("The local image catalogue has not been installed yet.")
        st.code("python scripts/sync_game_codex.py", language="powershell")
        st.caption("Run the installer once. It downloads static reference data and image files into assets/game/; nothing is hotlinked at runtime.")
    else:
        all_items = [item for item in codex.get("items", []) if isinstance(item, dict)]
        section_order = ["ATTACK", "DEFENSE", "VILLAGE & ITEMS", "OTHER BASES"]
        section_choice = st.radio(
            "CODEX ROOM",
            section_order,
            horizontal=True,
            key="codex_section",
            format_func=lambda value: {
                "ATTACK": "⚔ ATTACK",
                "DEFENSE": "🛡 DEFENSE",
                "VILLAGE & ITEMS": "🏰 VILLAGE & ITEMS",
                "OTHER BASES": "🌐 OTHER BASES",
            }.get(value, value),
        )
        section_items = [item for item in all_items if item.get("section") == section_choice]
        groups = sorted({str(item.get("group", "Other")) for item in section_items})
        f1, f2 = st.columns([.62, .38], gap="small")
        with f1:
            group_choice = st.selectbox("COLLECTION", ["All collections"] + groups, key="codex_group")
        with f2:
            search_term = st.text_input("FIND AN ITEM", placeholder="Search troops, defenses, spells…", key="codex_search")

        filtered = section_items
        if group_choice != "All collections":
            filtered = [item for item in filtered if item.get("group") == group_choice]
        if search_term.strip():
            needle = search_term.strip().casefold()
            filtered = [
                item for item in filtered
                if needle in str(item.get("name", "")).casefold()
                or needle in str(item.get("description", "")).casefold()
                or needle in str(item.get("hero", "")).casefold()
                or needle in str(item.get("building", "")).casefold()
            ]
        filtered.sort(key=lambda item: (str(item.get("group", "")), str(item.get("name", "")).casefold()))

        m1, m2, m3 = st.columns(3)
        m1.metric("ITEMS IN ROOM", len(section_items))
        m2.metric("MATCHING ITEMS", len(filtered))
        m3.metric("IMAGES INSTALLED", sum(1 for item in filtered if item.get("image_available")))

        if not filtered:
            empty_panel("NO MATCHING ITEMS", "Try another collection or search term.", "⌕")
        else:
            page_size = 20
            page_count = (len(filtered) + page_size - 1) // page_size
            page_key = f"codex_page_{section_choice}_{group_choice}"
            current_page = st.session_state.get(page_key, 0)
            current_page = max(0, min(current_page, page_count - 1))
            page_items = filtered[current_page * page_size:(current_page + 1) * page_size]
            pg1, pg2, pg3 = st.columns([.2, .6, .2])
            with pg1:
                if st.button("◀ PREVIOUS", disabled=current_page == 0, key=f"{page_key}_prev"):
                    st.session_state[page_key] = max(0, current_page - 1)
                    st.rerun()
            with pg2:
                st.markdown(
                    f'<div style="text-align:center;color:#e8d5ad;font-size:.62rem;padding:.55rem">'
                    f'PAGE {current_page + 1} OF {page_count} · SHOWING {len(page_items)} ITEMS</div>',
                    unsafe_allow_html=True,
                )
            with pg3:
                if st.button("NEXT ▶", disabled=current_page >= page_count - 1, key=f"{page_key}_next"):
                    st.session_state[page_key] = min(page_count - 1, current_page + 1)
                    st.rerun()

            cols = st.columns(4, gap="small")
            for index, item in enumerate(page_items):
                with cols[index % 4]:
                    render_codex_item_card(item, index)

        selected_id = st.session_state.get("codex_selected_id")
        selected = next((item for item in all_items if str(item.get("id")) == str(selected_id)), None)
        if selected:
            st.divider()
            section("ITEM INSPECTION", str(selected.get("name", "Unknown item")).upper(), str(selected.get("group", "Game reference")))
            left, right = st.columns([.38, .62], gap="large")
            with left:
                art = image_html(selected.get("image") or "", str(selected.get("name", "Item")), "codex-detail-art", "IMAGE NOT INSTALLED")
                st.markdown(f'<div class="codex-detail">{art}</div>', unsafe_allow_html=True)
            with right:
                st.markdown(
                    f'<div class="codex-detail"><div class="panel-tag">{esc(selected.get("section", "REFERENCE"))} · {esc(selected.get("dataset", ""))}</div>'
                    f'<div class="panel-title" style="font-size:1.15rem">{esc(selected.get("name", "Unknown item"))}</div>'
                    f'<div class="panel-copy">{esc(selected.get("description") or "No description supplied in the local catalogue.")}</div>'
                    f'<div style="display:flex;gap:6px;flex-wrap:wrap;margin:10px 0">'
                    f'{pill(str(selected.get("group", "REFERENCE")), "medium")}'
                    f'{pill(str(selected.get("rarity") or "NO RARITY DATA"), "neutral")}'
                    f'{pill("IMAGE READY" if selected.get("image_available") else "IMAGE MISSING", "good" if selected.get("image_available") else "neutral")}'
                    f'</div><div class="panel-copy">Village · {esc(selected.get("village") or "Not specified")}<br>'
                    f'Production building · {esc(selected.get("building") or "Not specified")}<br>'
                    f'Hero association · {esc(selected.get("hero") or "Not specified")}<br>'
                    f'Levels in source data · {esc(selected.get("levels_count", 0))}<br>'
                    f'Max level in source snapshot · {esc(selected.get("max_level") or "Not supplied")}</div></div>',
                    unsafe_allow_html=True,
                )
                latest_stats = selected.get("latest_stats") if isinstance(selected.get("latest_stats"), dict) else {}
                stat_pairs = [(k, v) for k, v in latest_stats.items() if k != "max_level_in_source"]
                if stat_pairs:
                    stat_cols = st.columns(min(4, len(stat_pairs)))
                    for idx, (key, value) in enumerate(stat_pairs[:4]):
                        label, shown = codex_stat_label(key, value)
                        with stat_cols[idx]:
                            st.markdown(
                                f'<div class="codex-stat"><div class="codex-stat-label">{esc(label)}</div>'
                                f'<div class="codex-stat-value">{esc(shown)}</div></div>',
                                unsafe_allow_html=True,
                            )
                if st.button("CLOSE INSPECTION", key="close_codex_inspection"):
                    st.session_state["codex_selected_id"] = None
                    st.rerun()

        st.caption(
            f'Catalogue generated {codex.get("generated_at", "unknown time")} · '
            f'{codex.get("total_items", len(all_items))} reference entries · '
            f'{codex.get("images_installed", 0)} local images installed'
        )


# ---------------------------------------------------------------------------
# AI Dispatches
# ---------------------------------------------------------------------------

elif page == PAGES[6]:
    room_banner("ORACLE CHAMBER", "AI DISPATCHES", "Evidence-led priorities from the agents, with player approval always in control.", "game/sceneries/space_scenery.webp", "oracle")
    section("THE STRATEGIST'S DESK", "AI DISPATCHES", "Priorities, reasons, evidence and player approval", "purple")
    st.markdown(f'<div class="notice"><b>{esc(origin_label)}:</b> {esc(origin_copy)} Confidence and evidence appear only when supplied by an agent.</div>', unsafe_allow_html=True)
    if not recommendations:
        empty_panel("NO DISPATCHES RECEIVED", "The local recommendations list is empty. Connect the orchestration agent to populate this room.", "✦")
    for index, item in enumerate(recommendations, 1):
        priority = str(item.get("priority", "Unranked"))
        tone = "high" if priority.lower() == "high" else "medium" if priority.lower() in {"medium", "normal"} else "neutral"
        st.markdown(
            f'<div class="feed-row"><div class="feed-icon">{index:02d}</div><div style="flex:1">'
            f'<div class="feed-name">{esc(item.get("title", "Recommendation"))}</div>'
            f'<div class="feed-copy">{esc(item.get("reason", "No reason was supplied."))}</div></div>{pill(priority.upper(), tone)}</div>',
            unsafe_allow_html=True,
        )
        confidence = item.get("confidence")
        evidence = item.get("evidence")
        evidence_text = "; ".join(map(str, evidence)) if isinstance(evidence, list) else evidence
        st.caption(f'Confidence · {confidence if confidence is not None else "Not supplied"}  |  Evidence · {evidence_text if evidence_text else "Not supplied"}')
    st.markdown('<div class="game-panel"><div class="panel-tag">PLAYER APPROVAL GATE</div><div class="panel-title">No automatic actions.</div><div class="panel-copy">This report is read-only. Approval/action tracking will be connected after the shared Pydantic interface is agreed with the AI Orchestration Lead.</div></div>', unsafe_allow_html=True)



# ---------------------------------------------------------------------------
# Attack — burning battlefield and local composition planner
# ---------------------------------------------------------------------------

else:
    # Attack screen styling is scoped by this page's own layout.
    st.title("🔥 Attack")
    
    st.markdown(
        '<div class="notice"><b>PLAYER-CONTROLLED PLANNING:</b> '
        'Upload a target base, assemble a draft army and review the available intelligence. '
        'S.C.O.U.T. never controls the game client.</div>',
        unsafe_allow_html=True,
    )

    # Target image is used only as a local visual background in the battlefield.
    uploaded = st.file_uploader(
        "UPLOAD ENEMY BASE SCREENSHOT",
        type=["png", "jpg", "jpeg", "webp"],
        key="attack_base_upload",
        help="The image is sent to Gemini only when you press ANALYZE BASE. It is not sent automatically.",
    )
    battlefield_background = None
    if uploaded:
        upload_bytes = uploaded.getvalue()
        try:
            upload_mime = detect_image_type(upload_bytes)
        except ValueError as exc:
            st.error(str(exc))
            uploaded = None
    if uploaded:
        battlefield_background = (
            f"data:{upload_mime};base64,{base64.b64encode(upload_bytes).decode('ascii')}"
        )

    # Use only real attack-related recommendations already present in local state.
    attack_recommendations = [
        item for item in recommendations
        if any(
            term in (
                str(item.get("title", "")) + " " +
                str(item.get("reason", ""))
            ).casefold()
            for term in ("attack", "base", "troop", "spell", "battle", "target")
        )
    ]

    if attack_recommendations:
        first_note = attack_recommendations[0]
        advice_text = (
            f"{first_note.get('title', 'Attack note')}: "
            f"{first_note.get('reason', 'No reason supplied.')}"
        )
    else:
        advice_text = (
            "No attack-specific recommendation is connected yet. "
            "Awaiting Computer Vision and Orchestration results, Chief."
        )

    # Reserve the battlefield's position now; populate it after army selectors
    # have been evaluated so it always reflects the current draft.
    battlefield_slot = st.empty()

    st.caption(
        "TARGET IMAGE LOADED · LOCAL PREVIEW"
        if uploaded
        else "WAR ARENA · UPLOAD A TARGET BASE TO BEGIN"
    )

    attack_left, attack_right = st.columns([1.42, .78], gap="medium")
    with attack_left:
        section(
            "ARMY CAMP",
            "BUILD YOUR ATTACK FORCE",
            "Set quantities for your own draft · no game action is triggered",
            "red",
        )
        player_th = st.number_input(
            "Your Town Hall level",
            min_value=1,
            max_value=20,
            value=1,
            step=1,
            key="attack_player_town_hall",
            help="Enter your actual Town Hall level. Bundled demo village data is not treated as your account.",
        )

        troop_catalog = load_attack_catalog("troops")
        spell_catalog = load_attack_catalog("spells")
        if not troop_catalog or not spell_catalog:
            st.warning(
                "The game catalogue could not be loaded. Check that "
                "assets/game_codex.json exists."
            )

        # The current codex does not contain reliable first-unlock TH or
        # per-TH level progression fields. Show supported Home Village
        # categories and ask the player to verify availability in-game.
        st.caption(
            f"HOME VILLAGE CATALOGUE · TH {int(player_th)} · "
            "Choose only units and levels currently unlocked in your village."
        )
        st.info(
            "Town Hall unlock filtering will become exact when the game data "
            "includes verified unlock-TH and per-TH level progression. "
            "The current catalogue's required_townhall field is a max-level "
            "stat reference, not a first-unlock level."
        )

        troop_groups = {
            "Elixir Troops": [],
            "Dark Elixir Troops": [],
            "Super Troops": [],
            "Siege Machines": [],
            "Event & Special Troops": [],
        }
        for item in troop_catalog:
            troop_groups.setdefault(item.get("group", "Other"), []).append(item)

        selected_army_units = []
        troop_total = 0
        selected_troop_names = []
        for group_name, group_items in troop_groups.items():
            if not group_items:
                continue
            with st.expander(f"{group_name} · {len(group_items)} available", expanded=(group_name in {"Elixir Troops", "Dark Elixir Troops"})):
                names = [item["name"] for item in group_items]
                chosen = st.multiselect(
                    f"Choose {group_name.lower()}",
                    names,
                    key=f"attack_troop_select_{re.sub(r'[^a-z0-9]+', '_', group_name.casefold()).strip('_')}",
                )
                selected_troop_names.extend(chosen)
                by_name = {item["name"]: item for item in group_items}
                for troop_name in chosen:
                    item = by_name[troop_name]
                    safe_key = re.sub(r"[^a-z0-9]+", "_", troop_name.casefold()).strip("_")
                    image_path = item.get("image", "")
                    troop_image = image_html(image_path, troop_name, "army-troop-image", "NO ART")
                    st.markdown(
                        f'<div class="army-card">{troop_image}'
                        f'<div class="army-card-name">{esc(troop_name)}</div></div>',
                        unsafe_allow_html=True,
                    )
                    qty_col, level_col = st.columns(2)
                    with qty_col:
                        count = st.number_input(
                            f"{troop_name} quantity", min_value=0, value=0, step=1,
                            key=f"attack_troop_{safe_key}",
                        )
                    with level_col:
                        level = st.number_input(
                            f"{troop_name} level", min_value=1,
                            max_value=max(1, int(item.get("max_level") or item.get("levels_count") or 1)),
                            value=1, step=1, key=f"attack_troop_level_{safe_key}",
                            help="Enter the level currently available in your village.",
                        )
                    troop_total += int(count)
                    if int(count) > 0:
                        selected_army_units.append({
                            "name": troop_name,
                            "level": int(level),
                            "quantity": int(count),
                            "source": "manual",
                        })

        st.markdown("#### PLAYER ARMY VERIFICATION")
        army_verified = st.checkbox(
            "I have checked these troop quantities, troop levels and my Town Hall level in-game.",
            key="attack_army_verified",
            value=False,
        )

        section(
            "SPELL FACTORY",
            "BUILD YOUR SPELL INVENTORY",
            "Choose spells and enter the quantity and level you currently have",
            "purple",
        )
        spell_groups = {
            "Elixir Spells": [],
            "Dark Spells": [],
        }
        for item in spell_catalog:
            spell_groups.setdefault(item.get("group", "Other"), []).append(item)

        selected_spells = []
        spell_total = 0
        for group_name, group_items in spell_groups.items():
            if not group_items:
                continue
            with st.expander(f"{group_name} · {len(group_items)} available", expanded=True):
                names = [item["name"] for item in group_items]
                chosen_spells = st.multiselect(
                    f"Choose {group_name.lower()}",
                    names,
                    key=f"attack_spell_select_{re.sub(r'[^a-z0-9]+', '_', group_name.casefold()).strip('_')}",
                )
                by_name = {item["name"]: item for item in group_items}
                for spell_name in chosen_spells:
                    item = by_name[spell_name]
                    safe_key = re.sub(r"[^a-z0-9]+", "_", spell_name.casefold()).strip("_")
                    spell_image = image_html(item.get("image", ""), spell_name, "army-spell-image", "NO ART")
                    st.markdown(
                        f'<div class="spell-card">{spell_image}'
                        f'<div class="spell-card-name">{esc(spell_name)}</div></div>',
                        unsafe_allow_html=True,
                    )
                    qty_col, level_col = st.columns(2)
                    with qty_col:
                        count = st.number_input(
                            f"{spell_name} quantity", min_value=0, value=0, step=1,
                            key=f"attack_spell_{safe_key}",
                        )
                    with level_col:
                        level = st.number_input(
                            f"{spell_name} level", min_value=1,
                            max_value=max(1, int(item.get("max_level") or item.get("levels_count") or 1)),
                            value=1, step=1, key=f"attack_spell_level_{safe_key}",
                            help="Enter the level currently available in your village.",
                        )
                    spell_total += int(count)
                    if int(count) > 0:
                        selected_spells.append({
                            "name": spell_name,
                            "level": int(level),
                            "quantity": int(count),
                            "source": "manual",
                        })

        hero_names = [str(hero.get("name", "Unknown hero")) for hero in heroes]
        default_heroes = [
            name for name in hero_names
            if not (find_hero(name, heroes) or {}).get("upgrading")
        ]
        selected_heroes = st.multiselect(
            "HERO DEPLOYMENT",
            hero_names,
            default=default_heroes,
            key="attack_hero_selection",
            help="Only heroes present in your local village state are listed.",
        ) if hero_names else []

        # Populate the battlefield with the player's actual selected draft.
        battle_hero_entries = []
        for hero_name in selected_heroes:
            hero_data = find_hero(hero_name, heroes) or {}
            hero_asset = HERO_ASSETS.get(hero_name, "")
            battle_hero_entries.append({
                "name": hero_name,
                "level": int(hero_data.get("level", 1) or 1),
                "uri": ui.asset_uri(hero_asset) if hero_asset else None,
            })

        troop_lookup = {item.get("name"): item for item in troop_catalog}
        battle_troop_entries = []
        for unit in selected_army_units:
            catalogue_item = troop_lookup.get(unit["name"], {})
            asset_path = catalogue_item.get("image", "")
            battle_troop_entries.append({
                "name": unit["name"],
                "count": int(unit["quantity"]),
                "uri": ui.asset_uri(asset_path) if asset_path else None,
            })

        spell_lookup = {item.get("name"): item for item in spell_catalog}
        battle_spell_entries = []
        for spell in selected_spells:
            catalogue_item = spell_lookup.get(spell["name"], {})
            asset_path = catalogue_item.get("image", "")
            spell_id = re.sub(r"[^a-z0-9]+", "_", spell["name"].casefold()).strip("_")
            battle_spell_entries.append({
                "id": spell_id,
                "name": spell["name"],
                "uri": ui.asset_uri(asset_path) if asset_path else None,
            })

        with battlefield_slot.container():
            ui.battlefield(
                advice=advice_text,
                hero_entries=battle_hero_entries,
                troop_entries=battle_troop_entries,
                spell_entries=battle_spell_entries,
                background_uri=battlefield_background,
                has_target=bool(uploaded),
                status_label=(
                    "TARGET IMAGE LOADED · LOCAL PREVIEW"
                    if uploaded else "WAR ARENA · UPLOAD A TARGET BASE TO BEGIN"
                ),
                height=600,
            )

        summary_cols = st.columns(3)
        summary_cols[0].metric("Troops in draft", troop_total)
        summary_cols[1].metric("Spells in draft", spell_total)
        summary_cols[2].metric("Heroes selected", len(selected_heroes))

        draft_col, clear_col = st.columns([.68, .32])
        with draft_col:
            if st.button("SAVE LOCAL ARMY DRAFT", key="save_attack_draft", use_container_width=True):
                st.session_state["attack_draft"] = {
                    "troops": {unit["name"]: unit["quantity"] for unit in selected_army_units},
                    "troop_levels": {unit["name"]: unit["level"] for unit in selected_army_units},
                    "player_town_hall_level": int(player_th),
                    "verified_by_player": bool(army_verified),
                    "spells": list(selected_spells),
                    "heroes": list(selected_heroes),
                    "target_name": uploaded.name if uploaded else None,
                    "saved_at": datetime.now().astimezone().isoformat(),
                }
        with clear_col:
            if st.button("CLEAR SAVED DRAFT", key="clear_attack_draft", use_container_width=True):
                # Clear the saved summary only; leave widget-bound keys alone.
                st.session_state["attack_draft"] = None

        analyze_clicked = st.button(
            "ANALYZE BASE · RUN WAR ROOM",
            key="run_attack_war_room",
            type="primary",
            use_container_width=True,
            disabled=not bool(uploaded),
        )
        if analyze_clicked:
            if not army_verified:
                st.error("Verify your Town Hall, troop levels and quantities before requesting an attack plan.")
            elif not selected_army_units:
                st.error("Add at least one troop with a quantity greater than zero.")
            else:
                try:
                    with st.spinner("Scout is reading the base image. The War Room agents are reviewing the plan..."):
                        scout_report = analyze_base_screenshot(
                            image_bytes=upload_bytes,
                            mime_type=upload_mime,
                        )
                        player_army_payload = {
                            "town_hall_level": int(player_th),
                            "units": selected_army_units,
                            "spells": selected_spells,
                            "total_capacity": None,
                            "available_spell_capacity": None,
                            "verified_by_player": True,
                        }
                        PlayerArmy.model_validate(player_army_payload)
                        orchestrator = ScoutOrchestrator()
                        orchestrator.register_agent("battle_tactician", BattleTactician())
                        orchestrator.register_agent("critic", Critic())
                        orchestrator.register_agent("chief_reviewer", ChiefReviewer())
                        results = orchestrator.run_war_room(
                            scout_report.model_dump(),
                            player_army_payload,
                        )
                        st.session_state["attack_war_room_results"] = results
                        st.session_state["attack_war_room_error"] = None
                except Exception as exc:
                    st.session_state["attack_war_room_results"] = None
                    st.session_state["attack_war_room_error"] = public_error(exc)

        war_room_error = st.session_state.get("attack_war_room_error")
        if war_room_error:
            st.error(f"War Room could not complete: {war_room_error}")
        war_room_results = st.session_state.get("attack_war_room_results")
        if war_room_results:
            scout_data = war_room_results.get("scout_report", {}) or {}
            battle = war_room_results.get("battle_tactician", {}) or {}
            plan = battle.get("attack_plan", {}) or {}
            critic = war_room_results.get("critic", {}) or {}
            final = war_room_results.get("chief_reviewer", {}) or {}

            st.markdown("---")
            st.markdown("## 🗺️ THE ENEMY BASE · SCOUT INTELLIGENCE")
            annotated = annotate_scout_base(upload_bytes, scout_data) if uploaded else None
            if annotated:
                st.image(
                    annotated,
                    caption="SCOUT ESTIMATED THREAT MARKERS · Positions are model estimates, not exact building footprints or defense ranges.",
                    use_container_width=True,
                )
            elif uploaded:
                st.image(uploaded, caption="Uploaded enemy base · no threat overlay could be rendered", use_container_width=True)

            scout_cols = st.columns(3)
            scout_cols[0].metric("Threats detected", len(scout_data.get("threats", []) or []))
            scout_cols[1].metric("Enemy Town Hall", scout_data.get("town_hall_level") or "Unknown")
            scout_cols[2].metric("Base archetype", scout_data.get("base_archetype") or "Unclassified")
            st.write(scout_data.get("scout_summary") or "Scout did not return a written summary.")
            threats = scout_data.get("threats", []) or []
            if threats:
                st.markdown("### Detected defensive threats")
                for threat in threats:
                    st.markdown(
                        f"**{escape_markdown(threat.get('id', 'Threat'))} · {escape_markdown(threat.get('type', 'Unknown defense'))}** "
                        f"— Mode: {escape_markdown(threat.get('mode', 'Not reported'))} · "
                        f"Estimated image position: ({float(threat.get('x', 0)):.2f}, {float(threat.get('y', 0)):.2f})"
                    )
            else:
                st.info("Scout did not identify any threats confidently enough to report.")

            st.markdown("---")
            st.markdown("## ⚔️ BATTLE TACTICIAN · PROPOSED STRATEGY")
            if battle.get("status") == "success" and plan:
                army_plan = plan.get("army", []) or []
                if army_plan:
                    st.markdown("**Recommended army deployment**")
                    army_cols = st.columns(min(4, max(1, len(army_plan))))
                    for idx, unit in enumerate(army_plan):
                        with army_cols[idx % len(army_cols)]:
                            st.metric(str(unit.get("name", "Troop")), f"x{unit.get('quantity', 0)}")

                st.markdown(f"**Entry direction:** {escape_markdown(plan.get('entry_point', 'Not specified'))}")
                st.markdown("**Spell plan**")
                _display_text_list(plan.get("spell_plan", []), "No spell placements were specified.")
                st.markdown("**Funneling**")
                st.write(escape_markdown(plan.get("funneling") or "Not specified"))
                st.markdown("**Live raid callouts**")
                _display_text_list(plan.get("live_callouts", []), "No callouts were returned.")
                st.markdown("**Why this strategy?**")
                st.write(plan.get("reasoning") or "No reasoning was returned.")
                target_ids = plan.get("target_threats", []) or []
                threat_names = {
                    item.get("id"): item.get("type", item.get("id"))
                    for item in threats
                }
                if target_ids:
                    st.markdown("**Threats this plan addresses**")
                    _display_text_list(
                        [f"{threat_id} · {threat_names.get(threat_id, 'Threat ID not found in Scout report')}" for threat_id in target_ids],
                        "No target threats specified.",
                    )
                assumptions = plan.get("assumptions", []) or []
                if assumptions:
                    st.warning("Assumptions that need player confirmation")
                    _display_text_list(assumptions, "No assumptions listed.")
            else:
                st.error(f"Battle Tactician could not produce a validated plan: {battle.get('error', 'No plan returned.')}")
            st.caption("The current plan schema provides a text entry direction, not precise deployment coordinates. No attack arrows or spell zones are fabricated on the image.")

            st.markdown("---")
            st.markdown("## 🛡️ THE WAR ROOM CHALLENGE · CRITIC REVIEW")
            st.markdown("### YOUR PLAN IS UNDER FIRE.")
            st.write(critic.get("review") or "The Critic did not return a summary.")

            findings = critic.get("ai_findings", []) or []
            blocking = critic.get("blocking_issues", []) or []
            warnings = critic.get("warnings", []) or []
            if findings:
                st.markdown("### The Critic's objections")
                for finding in findings:
                    severity = str(finding.get("severity", "info")).casefold()
                    category = finding.get("category", "Tactical objection")
                    message = finding.get("finding", "No explanation supplied.")
                    recommendation = finding.get("recommendation", "No counter-strategy supplied.")
                    heading = f"{str(severity).upper()} · {category}"
                    body = f"**Challenge:** {message}\n\n**Counter-move:** {recommendation}"
                    if severity in ("critical", "high"):
                        st.error(f"**{heading}**\n\n{body}")
                    elif severity == "medium":
                        st.warning(f"**{heading}**\n\n{body}")
                    else:
                        st.info(f"**{heading}**\n\n{body}")
            if blocking:
                st.error("**HARD STOP · Validation objections**")
                _display_text_list(blocking, "No blocking issues.")
            if warnings:
                st.warning("**WATCH YOUR STEP · Tactical warnings**")
                _display_text_list(warnings, "No warnings.")
            if not findings and not blocking and not warnings:
                st.success("The Critic reported no unresolved objections. Human review is still required.")

            st.markdown("---")
            st.markdown("## 👑 CHIEF REVIEWER · FINAL COMMAND")
            decision = str(final.get("decision", "unknown")).casefold()
            verdict_labels = {
                "ready_for_human_review": ("READY FOR YOUR REVIEW", "success"),
                "needs_review": ("REVISE BEFORE DEPLOYMENT", "warning"),
                "rejected": ("HOLD · PLAN REJECTED", "error"),
                "incomplete": ("PLAN INCOMPLETE", "warning"),
            }
            verdict, verdict_kind = verdict_labels.get(decision, (decision.replace("_", " ").upper(), "info"))
            if verdict_kind == "success":
                st.success(f"**{verdict}**\n\n{final.get('reason', 'No final explanation returned.')}")
            elif verdict_kind == "error":
                st.error(f"**{verdict}**\n\n{final.get('reason', 'No final explanation returned.')}")
            elif verdict_kind == "warning":
                st.warning(f"**{verdict}**\n\n{final.get('reason', 'No final explanation returned.')}")
            else:
                st.info(f"**{verdict}**\n\n{final.get('reason', 'No final explanation returned.')}")
            if final.get("top_concern"):
                st.markdown(f"**Top concern:** {esc(final.get('top_concern'))}")
            st.caption("S.C.O.U.T. is advisory-only. The final attack decision and all deployment actions remain with the player.")

            with st.expander("Technical details · raw Scout, Tactician, Critic and Chief Reviewer data"):
                st.json(war_room_results)

        saved_draft = st.session_state.get("attack_draft")
        if saved_draft:
            drafted_units = sum(saved_draft.get("troops", {}).values())
            st.markdown(
                f'<div class="draft-status">LOCAL DRAFT READY · {drafted_units} TROOPS · '
                f'{len(saved_draft.get("spells", []))} SPELLS · '
                f'{len(saved_draft.get("heroes", []))} HEROES · NOT SENT TO GAME OR AGENT</div>',
                unsafe_allow_html=True,
            )

    with attack_right:
        section(
            "TACTICAL ORACLE",
            "AI ATTACK ADVISOR",
            "Agent outputs only · no invented battle analysis",
            "purple",
        )
        grand_warden = image_html(
            "heroes/grand_warden.png",
            "Grand Warden",
            "advisor-portrait",
            "NO PORTRAIT",
        )
        advisor_message = (
            advice_text if attack_recommendations
            else "Upload a base, verify your army, then run Scout → Battle Tactician → Critic → Chief Reviewer."
        )
        latest_results = st.session_state.get("attack_war_room_results") or {}
        latest_final = latest_results.get("chief_reviewer", {})
        if latest_final:
            advisor_message = str(latest_final.get("reason") or advisor_message)
        st.markdown(
            f'<div class="advisor-card"><div style="display:flex;align-items:center;gap:10px">'
            f'<div style="width:104px;flex:none">{grand_warden}</div><div>'
            '<div class="panel-tag">THE GRAND STRATEGIST</div>'
            '<div class="panel-title">Your advisor is listening.</div>'
            f'<div class="panel-copy">{esc(advisor_message)}</div>'
            '</div></div></div>',
            unsafe_allow_html=True,
        )

        section("INTELLIGENCE PIPELINE", "BATTLE ANALYSIS", "Current integration state", "red")
        completed_results = st.session_state.get("attack_war_room_results") or {}
        scout_done = bool(completed_results.get("scout_report"))
        tactic_done = completed_results.get("battle_tactician", {}).get("status") == "success"
        critic_done = bool(completed_results.get("critic"))
        chief_done = bool(completed_results.get("chief_reviewer"))
        stages = [
            ("01", "BASE IMAGE INTAKE", "Target screenshot uploaded" if uploaded else "Awaiting target screenshot", bool(uploaded)),
            ("02", "BUILDING DETECTION", "Scout report received" if scout_done else "Awaiting Scout analysis", scout_done),
            ("03", "THREAT ASSESSMENT", "Threat report available" if scout_done else "Awaiting threat map", scout_done),
            ("04", "ATTACK STRATEGY", "Battle Tactician plan generated" if tactic_done else "Awaiting Orchestration output", tactic_done),
            ("05", "TACTICAL REVIEW", "Chief Reviewer report received" if chief_done and critic_done else "Awaiting tactical review", chief_done and critic_done),
        ]
        for number, name, desc, complete in stages:
            status_pill = pill("INPUT RECEIVED", "good") if complete else pill("PENDING", "neutral")
            st.markdown(
                f'<div class="builder-card"><div class="builder-icon">{number}</div>'
                f'<div class="builder-info"><div class="builder-name">{esc(name)}</div>'
                f'<div class="builder-date">{esc(desc)}</div></div>{status_pill}</div>',
                unsafe_allow_html=True,
            )

        section(
            "VERIFIED DISPATCHES",
            "ATTACK NOTES",
            "Only attack-specific recommendations from local agent data",
            "purple",
        )
        if attack_recommendations:
            for item in attack_recommendations:
                st.markdown(
                    f'<div class="conflict"><div class="conflict-title">'
                    f'{esc(item.get("title", "Attack note"))}</div>'
                    f'<div class="conflict-copy">'
                    f'{esc(item.get("reason", "No reason supplied."))}</div></div>',
                    unsafe_allow_html=True,
                )
        else:
            empty_panel(
                "NO ATTACK DISPATCHES",
                "No attack-specific agent recommendation is present in the local state.",
                "✦",
            )

    section(
        "AFTER-ACTION RECORD",
        "BATTLE HISTORY",
        "History is displayed only when it exists in the local state",
        "red",
    )
    battle_history = state.get("battle_history", state.get("attack_history", []))
    if isinstance(battle_history, list) and battle_history:
        for entry in battle_history[:8]:
            if not isinstance(entry, dict):
                continue
            st.markdown(
                f'<div class="conflict"><div class="conflict-title">'
                f'{esc(entry.get("name", entry.get("opponent", "Recorded battle")))}</div>'
                f'<div class="conflict-copy">Date · '
                f'{esc(entry.get("date", entry.get("at", "Not supplied")))} · '
                f'Result · {esc(entry.get("result", "Not supplied"))} · '
                f'Stars · {esc(entry.get("stars", "Not supplied"))}</div></div>',
                unsafe_allow_html=True,
            )
    else:
        empty_panel(
            "NO BATTLE HISTORY RECORDED",
            "Connect or enter verified battle records to populate this timeline. No sample results are invented.",
            "⚔",
        )

    victory_col, info_col = st.columns([.42, .58], gap="medium")
    with victory_col:
        if st.button("PREVIEW 3-STAR CELEBRATION", key="preview_victory_fx", use_container_width=True):
            st.session_state["scout_victory_preview"] = True
            st.balloons()
    with info_col:
        st.caption(
            "Celebration is a visual preview only. It does not represent a completed attack or a predicted result."
        )
    if st.session_state.get("scout_victory_preview"):
        st.markdown(
            '<div class="victory-preview"><div class="victory-stars">★ ★ ★</div>'
            '<div class="victory-copy">TRIPLE-STAR VICTORY · VISUAL PREVIEW ONLY</div></div>',
            unsafe_allow_html=True,
        )

st.markdown(
    f'<div class="footer">S.C.O.U.T. · SOURCE {esc(meta.get("source", "unspecified"))} · '
    f'UPDATED {esc(meta.get("updated_at") or "NOT RECORDED")} · '
    'NON-COMMERCIAL STUDENT FAN PROJECT · PLAYER APPROVAL REQUIRED · NO GAME-CLIENT AUTOMATION</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="fan-disclaimer">This material is unofficial and is not endorsed by Supercell. '
    'For more information see Supercell’s Fan Content Policy: '
    '<a href="https://www.supercell.com/fan-content-policy/" target="_blank">www.supercell.com/fan-content-policy</a>.</div>',
    unsafe_allow_html=True,
)

