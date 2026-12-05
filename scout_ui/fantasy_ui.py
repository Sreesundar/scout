"""scout_ui.fantasy_ui — Cartoon-fantasy design system for S.C.O.U.T.

Transforms Streamlit into an interactive, Clash-of-Clans-inspired fantasy
strategy interface with:
- Page-specific living backgrounds (drifting clouds + atmospheric effects on
  normal pages; full burning fire + ember + smoke overlay on Attack).
- Animated Clash character side companions using powers & playing on the flanks.
- Custom game-weapon SVG cursor (golden broadsword + flaming war-blade on Attack)
  with click-slash sparks and magnetic buttons.
- Contextual wood, stone, parchment, and arcane crystal UI surfaces.
- Animated resource counters, bouncy troop/hero cards, interactive analytics
  charts, 3-star victory confetti celebration, and an interactive Attack
  battlefield canvas with click-to-cast spells and animated AI advisor.

Presentation only: every function consumes data produced by app.py's existing
Python logic and local JSON files.
"""
from __future__ import annotations

import base64
import html
import json
import mimetypes
from pathlib import Path
from typing import Any
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components

ASSET_DIR = Path(__file__).resolve().parents[1] / "assets"

# ---------------------------------------------------------------------------
# Design tokens
# ---------------------------------------------------------------------------

T = {
    "wood_dark": "#331c0a",
    "wood_edge": "#4e2d13",
    "wood": "#7a4a22",
    "wood_light": "#a96b32",
    "parchment_bright": "#fbf0cf",
    "parchment": "#f3dfb0",
    "parchment_edge": "#d8b36d",
    "ink": "#38200c",
    "ink_soft": "#63401f",
    "grass": "#5cb338",
    "grass_deep": "#2f7d32",
    "gold": "#ffc83d",
    "gold_deep": "#c67d19",
    "flame": "#ff7a1a",
    "flame_red": "#e23c24",
    "sky": "#3fa7ff",
    "magic": "#9b5cff",
    "magic_deep": "#3a1d86",
    "stone_light": "#939aa6",
    "stone": "#646b77",
    "stone_dark": "#2d323b",
}

FONT_LINK = (
    "https://fonts.googleapis.com/css2?family=Lilita+One&"
    "family=Nunito+Sans:wght@600;700;800;900&"
    "family=Barlow+Condensed:wght@700;800&display=swap"
)

# ---------------------------------------------------------------------------
# Cached local asset helpers
# ---------------------------------------------------------------------------


@st.cache_data(show_spinner=False)
def asset_data_uri(relative_path: str, modified_ns: int = 0) -> str | None:
    """Return a base64 data URI for an image inside assets/, or None if missing."""
    if not relative_path:
        return None
    path = ASSET_DIR / relative_path
    if not path.is_file():
        return None
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def asset_uri(relative_path: str) -> str | None:
    """Resolve a local asset path with mtime cache busting."""
    if not relative_path:
        return None
    path = ASSET_DIR / relative_path
    modified_ns = path.stat().st_mtime_ns if path.is_file() else 0
    return asset_data_uri(relative_path, modified_ns)


def img_tag(
    relative_path: str,
    alt: str,
    css_class: str = "asset-img",
    fallback: str = "IMAGE NOT INSTALLED",
) -> str:
    """Render an <img> using a cached local data URI or a styled fallback."""
    uri = asset_uri(relative_path)
    if uri:
        return (
            f'<img class="{html.escape(css_class)}" src="{uri}" '
            f'alt="{html.escape(alt)}" loading="lazy">'
        )
    return (
        f'<div class="asset-fallback {html.escape(css_class)}">'
        f"<span>{html.escape(alt[:1].upper())}</span>"
        f"<small>{html.escape(fallback)}</small></div>"
    )


# ---------------------------------------------------------------------------
# Custom Game-Weapon SVG Cursors
# ---------------------------------------------------------------------------

def _svg_cursor_uri(svg: str) -> str:
    """Encode a compact 32x32 SVG cursor for reliable cross-browser CSS cursor."""
    return f"data:image/svg+xml;utf8,{quote(svg, safe='')}"


_SWORD_CURSOR_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
    '<path d="M3 3 L11 4 L21 15 L15 21 L4 11 Z" fill="#e6f2ff" stroke="#331c0a" stroke-width="2" stroke-linejoin="round"/>'
    '<path d="M3 3 L18 18" stroke="#ffffff" stroke-width="1.4" stroke-linecap="round"/>'
    '<path d="M13 22 L22 13 L24 15 L15 24 Z" fill="#ffc83d" stroke="#331c0a" stroke-width="1.8" stroke-linejoin="round"/>'
    '<path d="M19 19 L27 27" stroke="#7a4a22" stroke-width="4" stroke-linecap="round"/>'
    '<circle cx="27" cy="27" r="3" fill="#ffc83d" stroke="#331c0a" stroke-width="1.6"/>'
    "</svg>"
)

_FLAME_SWORD_CURSOR_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
    '<path d="M2 2 L12 4 L21 15 L15 21 L4 12 Z" fill="#ffe169" stroke="#5a1c0a" stroke-width="2" stroke-linejoin="round"/>'
    '<path d="M4 4 L17 17" stroke="#ff5e1a" stroke-width="2.2" stroke-linecap="round"/>'
    '<path d="M13 22 L22 13 L24 15 L15 24 Z" fill="#ff7a1a" stroke="#331c0a" stroke-width="1.8" stroke-linejoin="round"/>'
    '<path d="M19 19 L27 27" stroke="#4e2d13" stroke-width="4" stroke-linecap="round"/>'
    '<circle cx="27" cy="27" r="3" fill="#ff3b1f" stroke="#ffd75e" stroke-width="1.5"/>'
    "</svg>"
)

_AXE_POINTER_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
    '<path d="M3 3 L14 6 C18 9 18 14 14 18 L6 14 Z" fill="#8fd8ff" stroke="#331c0a" stroke-width="2" stroke-linejoin="round"/>'
    '<path d="M3 3 L11 11" stroke="#ffffff" stroke-width="1.6" stroke-linecap="round"/>'
    '<path d="M12 12 L27 27" stroke="#7a4a22" stroke-width="4.2" stroke-linecap="round"/>'
    '<circle cx="27" cy="27" r="3.2" fill="#ffc83d" stroke="#331c0a" stroke-width="1.6"/>'
    "</svg>"
)

SWORD_CURSOR_URI = _svg_cursor_uri(_SWORD_CURSOR_SVG)
FLAME_SWORD_CURSOR_URI = _svg_cursor_uri(_FLAME_SWORD_CURSOR_SVG)
AXE_POINTER_URI = _svg_cursor_uri(_AXE_POINTER_SVG)


# ---------------------------------------------------------------------------
# Environment profiles for every page
# ---------------------------------------------------------------------------

PAGE_ENVIRONMENTS: dict[str, dict[str, Any]] = {
    "command": {
        "scenery": "game/sceneries/classic_scenery.webp",
        "sky_top": "#4ca8e8",
        "sky_mid": "#75c36b",
        "sky_bottom": "#254826",
        "accent": "#ffc83d",
        "mode": "clouds",
        "particle": "firefly",
        "left_char": ("heroes/barbarian_king.png", "Barbarian King", "Rage Aura", "rage"),
        "right_char": ("heroes/archer_queen.png", "Archer Queen", "Frost Volley", "frost"),
    },
    "workshop": {
        "scenery": "game/sceneries/toy_workshop_scenery.webp",
        "sky_top": "#4c95d1",
        "sky_mid": "#5c7d4b",
        "sky_bottom": "#2b2117",
        "accent": "#ffb547",
        "mode": "clouds",
        "particle": "gear",
        "left_char": ("game/helpers/builder's_apprentice.webp", "Builder's Apprentice", "Hammering!", "hammer"),
        "right_char": ("troops/pekka.png", "P.E.K.K.A", "Armored Guard", "slash"),
    },
    "heroes": {
        "scenery": "game/sceneries/champion_scenery.webp",
        "sky_top": "#5d7fe0",
        "sky_mid": "#4c5b3b",
        "sky_bottom": "#261f18",
        "accent": "#ffd447",
        "mode": "clouds",
        "particle": "sparkle",
        "left_char": ("heroes/royal_champion.png", "Royal Champion", "Seeking Shield", "electric"),
        "right_char": ("heroes/grand_warden.png", "Grand Warden", "Eternal Tome", "arcane"),
    },
    "arcane": {
        "scenery": "game/sceneries/crystal_caverns_scenery.webp",
        "sky_top": "#4c389b",
        "sky_mid": "#32245f",
        "sky_bottom": "#19152c",
        "accent": "#b97aff",
        "mode": "clouds",
        "particle": "arcane",
        "left_char": ("game/troops/wizard.webp", "Wizard", "Fireball Cast", "fireball"),
        "right_char": ("game/helpers/lab_assistant.webp", "Lab Assistant", "Brewing Elixir", "potion"),
    },
    "war": {
        "scenery": "game/sceneries/dark_ages_scenery.webp",
        "sky_top": "#3e4866",
        "sky_mid": "#352e2b",
        "sky_bottom": "#1c1614",
        "accent": "#ff8748",
        "mode": "clouds",
        "particle": "torch",
        "left_char": ("troops/electro_dragon.png", "Electro Dragon", "Chain Lightning", "electric"),
        "right_char": ("heroes/barbarian_king.png", "Barbarian King", "War Cry", "rage"),
    },
    "codex": {
        "scenery": "art/hero_upgrade_keyart.webp",
        "sky_top": "#4c9ec4",
        "sky_mid": "#4b7146",
        "sky_bottom": "#242c1e",
        "accent": "#8ef08d",
        "mode": "clouds",
        "particle": "dust",
        "left_char": ("game/helpers/alchemist.webp", "Alchemist", "Gold Transmute", "potion"),
        "right_char": ("troops/hog_rider.png", "Hog Rider", "Hog Jump!", "hammer"),
    },
    "oracle": {
        "scenery": "game/sceneries/space_scenery.webp",
        "sky_top": "#2b2870",
        "sky_mid": "#2c1e4a",
        "sky_bottom": "#141026",
        "accent": "#a58bff",
        "mode": "clouds",
        "particle": "star",
        "left_char": ("game/pets/electro_owl.webp", "Electro Owl", "Scout Vision", "electric"),
        "right_char": ("heroes/grand_warden.png", "Grand Warden", "Oracle Chant", "arcane"),
    },
    "attack": {
        "scenery": "game/sceneries/war_arena_scenery.webp",
        "sky_top": "#662013",
        "sky_mid": "#3b1710",
        "sky_bottom": "#180b08",
        "accent": "#ff6a26",
        "mode": "fire",
        "particle": "ember",
        "left_char": ("troops/dragon.png", "Dragon", "Inferno Breath", "fireball"),
        "right_char": ("troops/pekka.png", "P.E.K.K.A", "Battle Charge", "slash"),
    },
}


# ---------------------------------------------------------------------------
# Theme & Living Background Injection
# ---------------------------------------------------------------------------

def inject_theme(scene_key: str = "command") -> None:
    """Inject the cartoon-fantasy CSS theme, custom weapon cursor, living
    environment background, and interactive FX script. Call once at top of page.
    """
    env = PAGE_ENVIRONMENTS.get(scene_key, PAGE_ENVIRONMENTS["command"])
    is_attack = env["mode"] == "fire"
    scenery_uri = asset_uri(env["scenery"]) or ""
    cursor_default = FLAME_SWORD_CURSOR_URI if is_attack else SWORD_CURSOR_URI
    cursor_pointer = AXE_POINTER_URI

    css = _build_css(env, scenery_uri, cursor_default, cursor_pointer, is_attack)
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    _render_living_environment(scene_key, env)
    _inject_interactive_fx(is_attack=is_attack)


def _build_css(
    env: dict[str, Any],
    scenery_uri: str,
    cursor_default: str,
    cursor_pointer: str,
    is_attack: bool,
) -> str:
    bg_layer = (
        f'background-image:url("{scenery_uri}");'
        if scenery_uri
        else ""
    )
    return f"""
@import url('{FONT_LINK}');
:root {{
  {''.join(f'--{k.replace("_", "-")}:{v};' for k, v in T.items())}
  --env-top: {env["sky_top"]};
  --env-mid: {env["sky_mid"]};
  --env-bottom: {env["sky_bottom"]};
  --env-accent: {env["accent"]};
  --font-display: 'Lilita One', 'Arial Rounded MT Bold', Impact, sans-serif;
  --font-body: 'Nunito Sans', 'Trebuchet MS', Arial, sans-serif;
  --font-data: 'Barlow Condensed', 'Arial Narrow', sans-serif;
}}

/* Custom Clash Weapon Cursor */
html, body, .stApp, [data-testid="stAppViewContainer"] {{
  font-family: var(--font-body) !important;
  color: #fff6e2;
  cursor: url("{cursor_default}") 3 3, auto !important;
}}
a, button, [role="button"], input[type="checkbox"], input[type="radio"],
select, summary, .f-card, .hero-card, .army-card, .spell-card,
.codex-item-card, .codex-card, .quad, .stButton>button, .stDownloadButton>button,
[data-testid="stSidebar"] [role="radiogroup"] label {{
  cursor: url("{cursor_pointer}") 3 3, pointer !important;
}}

/* Living App Canvas Background */
.stApp {{
  background:
    radial-gradient(1200px 540px at 50% -10%, color-mix(in srgb, var(--env-top) 75%, transparent), transparent 65%),
    linear-gradient(180deg, var(--env-top) 0%, var(--env-mid) 44%, var(--env-bottom) 100%) fixed !important;
  overflow-x: hidden;
}}

[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stToolbar"] {{ right: 1rem; }}
.block-container {{
  max-width: 1220px;
  padding: 1rem 2.2rem 3rem;
  animation: roomEnter .36s ease-out both;
}}
@media (min-width: 1120px) {{
  .block-container {{
    padding-right: 138px;
  }}
}}
.block-container > div {{
  position: relative;
  z-index: 3;
}}
@keyframes roomEnter {{
  from {{ opacity: 0; }}
  to {{ opacity: 1; }}
}}

/* Ambient Scenery Backdrop */
.scout-scenery-backdrop {{
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  {bg_layer}
  background-size: cover;
  background-position: center 40%;
  opacity: {"0.28" if is_attack else "0.24"};
  filter: saturate(1.22) contrast(1.06) {"brightness(0.75)" if is_attack else "brightness(0.88)"};
  transform: scale(1.03);
}}
.scout-scenery-tint {{
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background:
    radial-gradient(ellipse at 50% 18%, transparent 32%, rgba(16, 12, 8, 0.62) 100%),
    linear-gradient(180deg, rgba(16, 22, 18, 0.25) 0%, rgba(18, 13, 9, 0.56) 100%);
}}

/* Drifting Clouds on Normal Pages */
.scout-cloud-layer {{
  position: fixed;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  overflow: hidden;
}}
.scout-cloud {{
  position: absolute;
  opacity: 0.42;
  filter: drop-shadow(0 8px 12px rgba(0, 0, 0, 0.16));
  animation: scoutCloudFloat linear infinite;
}}
.scout-cloud.c1 {{ top: 4%; left: -18%; width: 220px; animation-duration: 52s; }}
.scout-cloud.c2 {{ top: 14%; left: -24%; width: 280px; opacity: 0.30; animation-duration: 74s; animation-delay: -24s; }}
.scout-cloud.c3 {{ top: 9%; left: -14%; width: 170px; opacity: 0.36; animation-duration: 44s; animation-delay: -11s; }}
.scout-cloud.c4 {{ top: 24%; left: -20%; width: 210px; opacity: 0.22; animation-duration: 64s; animation-delay: -38s; }}
@keyframes scoutCloudFloat {{
  0% {{ transform: translateX(-10vw) translateY(0); }}
  50% {{ transform: translateX(65vw) translateY(7px); }}
  100% {{ transform: translateX(135vw) translateY(0); }}
}}

/* Ambient Particles on Normal Pages */
.scout-mote {{
  position: fixed;
  z-index: 1;
  pointer-events: none;
  border-radius: 50%;
  animation: scoutMoteFloat 7s ease-in-out infinite;
}}
@keyframes scoutMoteFloat {{
  0%, 100% {{ transform: translate3d(0, 0, 0) scale(.85); opacity: 0.18; }}
  50% {{ transform: translate3d(18px, -32px, 0) scale(1.25); opacity: 0.78; }}
}}

/* ATTACK PAGE BURNING FIRE OVERLAY */
.scout-fire-overlay {{
  position: fixed;
  inset: 0;
  z-index: 1;
  pointer-events: none;
  overflow: hidden;
}}
.scout-fire-vignette {{
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 50% 108%, rgba(255, 106, 28, 0.42) 0%, rgba(255, 58, 12, 0.14) 38%, transparent 72%),
    radial-gradient(circle at 0% 95%, rgba(255, 118, 25, 0.28), transparent 40%),
    radial-gradient(circle at 100% 95%, rgba(255, 92, 18, 0.28), transparent 40%);
  animation: fireBreath 2.6s ease-in-out infinite alternate;
}}
@keyframes fireBreath {{
  from {{ opacity: 0.72; filter: saturate(1.0); }}
  to {{ opacity: 1; filter: saturate(1.25); }}
}}
.scout-flame-wall {{
  position: absolute;
  left: -4%;
  right: -4%;
  bottom: -20px;
  height: 120px;
  display: flex;
  justify-content: space-around;
  align-items: flex-end;
  opacity: 0.55;
}}
.scout-flame-tongue {{
  width: 110px;
  height: 150px;
  border-radius: 50% 50% 30% 30% / 75% 75% 25% 25%;
  background: radial-gradient(circle at 50% 78%, #fff6aa 0%, #ffad33 34%, #ff4d12 72%, transparent 100%);
  filter: blur(8px);
  transform-origin: bottom center;
  animation: flameLick 1.4s ease-in-out infinite alternate;
}}
.scout-flame-tongue:nth-child(2n) {{ height: 185px; width: 130px; animation-duration: 1.85s; animation-delay: -.5s; }}
.scout-flame-tongue:nth-child(3n) {{ height: 125px; width: 90px; animation-duration: 1.15s; animation-delay: -.9s; }}
@keyframes flameLick {{
  0% {{ transform: scaleY(.82) skewX(-4deg); opacity: .62; }}
  50% {{ transform: scaleY(1.06) skewX(3deg); opacity: .9; }}
  100% {{ transform: scaleY(.92) skewX(-2deg); opacity: .75; }}
}}
.scout-overlay-ember {{
  position: absolute;
  bottom: -14px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #ffd45e;
  box-shadow: 0 0 12px 4px rgba(255, 102, 24, 0.85);
  animation: overlayEmberRise 4.4s linear infinite;
}}
@keyframes overlayEmberRise {{
  0% {{ transform: translate3d(0, 0, 0) scale(.5); opacity: 0; }}
  14% {{ opacity: .95; }}
  80% {{ opacity: .7; }}
  100% {{ transform: translate3d(36px, -96vh, 0) scale(1.2); opacity: 0; }}
}}

/* Living Side Character Companions (Characters Using Powers & Playing) */
.scout-side-companions {{
  position: fixed;
  inset: 0;
  z-index: 2;
  pointer-events: none;
}}
.scout-companion {{
  position: fixed;
  bottom: 18px;
  width: 118px;
  text-align: center;
  filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.52));
  transition: transform .25s ease;
}}
.scout-companion.right {{ right: 14px; }}
.scout-companion.left {{ left: 274px; }}
@media (max-width: 1580px) {{
  .scout-companion.left {{ display: none; }}
}}
@media (max-width: 1119px) {{
  .scout-companion {{ display: none; }}
}}
.scout-companion-stage {{
  position: relative;
  width: 108px;
  height: 108px;
  margin: 0 auto;
  display: grid;
  place-items: center;
}}
.scout-companion-aura {{
  position: absolute;
  inset: 8px;
  border-radius: 50%;
  z-index: 0;
}}
.scout-companion img {{
  position: relative;
  z-index: 2;
  width: 96px;
  height: 96px;
  object-fit: contain;
}}
.scout-companion-tag {{
  display: inline-block;
  margin-top: 2px;
  padding: 2px 9px;
  border: 2px solid var(--wood-dark);
  border-radius: 999px;
  background: var(--parchment);
  color: var(--ink);
  font: 900 .55rem var(--font-body);
  letter-spacing: .06em;
  text-transform: uppercase;
  box-shadow: 0 3px 0 var(--wood-dark);
}}

/* Power-specific animations for side characters */
.power-rage .scout-companion-aura {{
  background: radial-gradient(circle, rgba(255, 196, 46, .65), rgba(255, 82, 24, .18) 65%, transparent 72%);
  animation: powerPulse 1.3s ease-in-out infinite;
}}
.power-rage img {{ animation: heroPlayBounce 1.8s ease-in-out infinite; }}

.power-frost .scout-companion-aura {{
  background: radial-gradient(circle, rgba(114, 221, 255, .62), rgba(63, 167, 255, .15) 68%, transparent 75%);
  animation: powerSpin 4.5s linear infinite;
  border: 2px dashed rgba(173, 240, 255, 0.7);
}}
.power-frost img {{ animation: heroFloatPlay 2.6s ease-in-out infinite; }}

.power-arcane .scout-companion-aura {{
  background: radial-gradient(circle, rgba(190, 128, 255, .7), rgba(110, 50, 220, .2) 65%, transparent 74%);
  border: 2px solid rgba(226, 184, 255, .65);
  animation: powerSpin 5s linear infinite;
}}
.power-arcane img {{ animation: heroFloatPlay 2.3s ease-in-out infinite; }}

.power-electric .scout-companion-aura {{
  background: radial-gradient(circle, rgba(84, 220, 255, .7), rgba(45, 120, 255, .18) 68%, transparent 74%);
  animation: electricZap 1.1s steps(2, end) infinite;
}}
.power-electric img {{ animation: heroPlayBounce 2.1s ease-in-out infinite; }}

.power-fireball .scout-companion-aura {{
  background: radial-gradient(circle, rgba(255, 130, 36, .75), rgba(255, 50, 12, .2) 65%, transparent 75%);
  animation: powerPulse 1.1s ease-in-out infinite;
}}
.power-fireball img {{ animation: heroFloatPlay 1.9s ease-in-out infinite; }}

.power-hammer .scout-companion-aura {{
  background: radial-gradient(circle, rgba(255, 210, 96, .55), transparent 70%);
  animation: powerPulse 1.4s ease-in-out infinite;
}}
.power-hammer img {{ animation: hammerSwing 1.2s ease-in-out infinite; }}

.power-potion .scout-companion-aura {{
  background: radial-gradient(circle, rgba(162, 255, 120, .58), rgba(155, 92, 255, .25) 65%, transparent 75%);
  animation: powerPulse 1.8s ease-in-out infinite;
}}
.power-potion img {{ animation: heroFloatPlay 2.4s ease-in-out infinite; }}

.power-slash .scout-companion-aura {{
  background: radial-gradient(circle, rgba(255, 94, 70, .62), transparent 72%);
  animation: powerPulse 1.5s ease-in-out infinite;
}}
.power-slash img {{ animation: slashShake 2.2s ease-in-out infinite; }}

@keyframes heroPlayBounce {{
  0%, 100% {{ transform: translateY(0) scale(1); }}
  45% {{ transform: translateY(-10px) scale(1.05) rotate(-3deg); }}
  70% {{ transform: translateY(-4px) scale(1.02) rotate(3deg); }}
}}
@keyframes heroFloatPlay {{
  0%, 100% {{ transform: translateY(0) rotate(-1.5deg); }}
  50% {{ transform: translateY(-11px) rotate(2deg); }}
}}
@keyframes hammerSwing {{
  0%, 100% {{ transform: rotate(0deg) translateY(0); }}
  30% {{ transform: rotate(-11deg) translateY(-6px); }}
  55% {{ transform: rotate(9deg) translateY(2px) scale(1.04); }}
}}
@keyframes slashShake {{
  0%, 100% {{ transform: translateX(0) rotate(0); }}
  25% {{ transform: translateX(-4px) rotate(-4deg) scale(1.04); }}
  50% {{ transform: translateX(5px) rotate(4deg) scale(1.06); }}
}}
@keyframes powerPulse {{
  0%, 100% {{ transform: scale(.88); opacity: .7; }}
  50% {{ transform: scale(1.16); opacity: 1; }}
}}
@keyframes powerSpin {{
  from {{ transform: rotate(0deg) scale(.95); }}
  to {{ transform: rotate(360deg) scale(1.04); }}
}}
@keyframes electricZap {{
  0% {{ transform: scale(.92); opacity: .6; box-shadow: 0 0 12px #5ce1ff; }}
  50% {{ transform: scale(1.16); opacity: 1; box-shadow: 0 0 28px #5ce1ff; }}
  100% {{ transform: scale(1); opacity: .75; }}
}}

/* Typography */
h1, h2, h3, .f-title, .brandname, .top-title, .section-title,
.panel-title, .ai-title, .kingdom-title, .hero-name, .empty-title,
.codex-name, .codex-item-name, .room-banner-title, .battlefield-title {{
  font-family: var(--font-display) !important;
  font-weight: 400 !important;
  letter-spacing: 0.02em !important;
  color: #fff6dc;
  text-shadow: 0 3px 0 #331c0a, 0 5px 12px rgba(0, 0, 0, 0.48);
}}

/* Wooden Plank Sidebar */
section[data-testid="stSidebar"] {{
  background:
    repeating-linear-gradient(90deg, rgba(0, 0, 0, 0) 0 46px, rgba(0, 0, 0, 0.16) 46px 49px),
    linear-gradient(180deg, #8b5528 0%, #613817 55%, #3d210b 100%) !important;
  border-right: 5px solid var(--wood-dark) !important;
  box-shadow: inset -4px 0 0 rgba(255, 214, 130, 0.14), 8px 0 24px rgba(0, 0, 0, 0.4);
}}
section[data-testid="stSidebar"] > div:first-child {{ padding-top: 1.05rem; }}
section[data-testid="stSidebar"] .stRadio > label {{
  font-size: .62rem;
  color: #ffe39e !important;
  letter-spacing: .18em;
  font-weight: 900;
}}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] {{ gap: .38rem; }}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] label {{
  border: 3px solid var(--wood-dark);
  border-radius: 14px;
  background: linear-gradient(180deg, #6b3f1b, #4a2a10);
  padding: .52rem .72rem;
  margin: 0;
  box-shadow: 0 4px 0 #261306, inset 0 1px 0 rgba(255, 224, 150, 0.2);
  transition: transform .16s cubic-bezier(.3, 1.9, .5, 1), filter .16s, border-color .16s;
}}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] label:hover {{
  transform: translateX(4px) scale(1.02);
  border-color: var(--gold);
  filter: brightness(1.1);
}}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] label:has(input:checked) {{
  background: linear-gradient(180deg, #ffd75e 0%, #ef9828 100%);
  border-color: var(--wood-dark);
  box-shadow: 0 4px 0 var(--wood-dark), inset 0 2px 0 #fff7c2;
}}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] label p {{
  color: #fff3d2 !important;
  font-family: var(--font-display) !important;
  font-size: .92rem !important;
  text-shadow: 0 2px 0 #331c0a;
}}
section[data-testid="stSidebar"] .stRadio [role="radiogroup"] label:has(input:checked) p {{
  color: #38200c !important;
  text-shadow: 0 1px 0 #fff2b2 !important;
}}

.brand {{ display: flex; align-items: center; gap: 11px; padding: 0 0 .9rem; }}
.brandcrest {{
  width: 50px; height: 53px; display: grid; place-items: center;
  clip-path: polygon(50% 0, 95% 15%, 88% 72%, 50% 100%, 12% 72%, 5% 15%);
  background: linear-gradient(145deg, #fff2a6, #ffc83d 55%, #b96d18);
  color: #38200c; font-size: 1.55rem;
  filter: drop-shadow(0 4px 0 #2b1608);
}}
.brandname {{ font-size: 1.4rem !important; color: #fff5d6; }}
.brandsub {{ font-size: .56rem; font-weight: 900; letter-spacing: .12em; color: #f6d99a; text-transform: uppercase; }}
.sidebar-status {{
  padding: 10px 12px;
  border: 3px solid #23471f;
  background: linear-gradient(180deg, #4b8f39, #2f6524);
  border-radius: 14px;
  margin-top: .85rem;
  box-shadow: 0 4px 0 #1b3818, inset 0 1px 0 rgba(255,255,255,.25);
}}
.sidebar-status b {{ display: block; color: #e9ffdc; font-size: .65rem; letter-spacing: .1em; }}
.sidebar-status span {{ font-size: .62rem; color: #d5f6c4; font-weight: 700; }}
.sidebar-foot {{
  border-top: 2px dashed rgba(255, 224, 155, 0.25);
  margin-top: 14px;
  padding-top: 12px;
  color: #eed6a7;
  font-size: .62rem;
  line-height: 1.65;
  font-weight: 700;
}}

/* Chunky Game Buttons */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
  min-height: 2.75rem;
  font-family: var(--font-display) !important;
  font-size: 1.02rem !important;
  letter-spacing: .03em !important;
  color: #fff !important;
  text-shadow: 0 2px 0 #4d2208 !important;
  border: 3px solid var(--wood-dark) !important;
  border-radius: 14px !important;
  background: linear-gradient(180deg, #ffe066 0%, #ff9b26 60%, #e06b12 100%) !important;
  box-shadow: 0 5px 0 var(--wood-dark), inset 0 2px 0 rgba(255, 255, 255, 0.45) !important;
  transition: transform .15s cubic-bezier(.3, 2, .5, 1), filter .15s, box-shadow .15s !important;
}}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
  transform: translateY(-3px) scale(1.03);
  filter: brightness(1.08) saturate(1.1);
  box-shadow: 0 8px 0 var(--wood-dark), 0 12px 20px rgba(0, 0, 0, 0.3), inset 0 2px 0 rgba(255, 255, 255, 0.55) !important;
}}
.stButton > button:active, .stDownloadButton > button:active, .stFormSubmitButton > button:active {{
  transform: translateY(3px);
  box-shadow: 0 2px 0 var(--wood-dark) !important;
}}
.stButton > button:disabled {{
  opacity: 0.48 !important;
  filter: grayscale(0.4);
}}

/* Topbar & HUD Badges */
.topbar {{
  display: flex; justify-content: space-between; align-items: center; gap: 1rem;
  padding: 4px 0 10px;
  border-bottom: 3px solid rgba(51, 28, 10, 0.45);
  margin-bottom: 12px;
}}
.top-kicker {{ font-size: .6rem; font-weight: 900; letter-spacing: .2em; color: #ffe07d; text-shadow: 0 2px 0 #331c0a; }}
.top-title {{ font-size: 1.7rem !important; line-height: 1.05; }}
.top-sub {{ font-size: .74rem; font-weight: 800; color: #f9ebc9; text-shadow: 0 1px 0 #331c0a; margin-top: 3px; }}
.top-badges {{ display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 7px; }}
.top-badge {{
  border: 3px solid var(--wood-dark);
  background: linear-gradient(180deg, #8b5528, #583113);
  border-radius: 999px;
  padding: 5px 12px;
  color: #fff3d2;
  font-size: .6rem;
  font-weight: 900;
  letter-spacing: .07em;
  box-shadow: 0 3px 0 #261306;
}}
.top-badge.green {{
  background: linear-gradient(180deg, #67c443, #368124);
  color: #fff;
}}
.top-badge.gold {{
  background: linear-gradient(180deg, #ffe066, #d9881d);
  color: #38200c;
}}

/* Section Headings */
.section-heading {{
  display: flex; align-items: center; gap: 11px;
  margin: 1.35rem 0 .7rem;
  padding: 7px 14px;
  border: 3px solid var(--wood-dark);
  border-radius: 14px;
  background: linear-gradient(90deg, rgba(94, 55, 22, 0.92), rgba(56, 32, 12, 0.72));
  box-shadow: 0 4px 0 rgba(36, 18, 6, 0.8), inset 0 1px 0 rgba(255, 224, 150, 0.25);
}}
.section-gem {{
  width: 13px; height: 13px; transform: rotate(45deg); flex: none;
  border: 2px solid var(--wood-dark);
  background: var(--gold);
  box-shadow: 0 0 12px rgba(255, 200, 61, 0.75);
}}
.section-gem.purple {{ background: #c582ff; box-shadow: 0 0 14px rgba(155, 92, 255, 0.85); }}
.section-gem.red {{ background: #ff693c; box-shadow: 0 0 14px rgba(255, 90, 40, 0.85); }}
.section-kicker {{ font-size: .58rem; color: #ffe07d; letter-spacing: .16em; font-weight: 900; }}
.section-title {{ font-size: 1.24rem !important; line-height: 1.1; }}
.section-note {{ font-size: .7rem; font-weight: 700; color: #f2dfb8; margin-top: 2px; }}

/* Animated Resource Chips / Cards */
@property --n {{ syntax: '<integer>'; initial-value: 0; inherits: false; }}
.resource-card {{
  border: 4px solid var(--wood-dark);
  border-radius: 18px;
  padding: 12px 15px 11px;
  min-height: 118px;
  background:
    repeating-linear-gradient(90deg, rgba(255,255,255,.03) 0 32px, rgba(0,0,0,.06) 32px 35px),
    linear-gradient(180deg, #985e2a 0%, #633816 100%);
  box-shadow: 0 6px 0 var(--wood-dark), 0 12px 20px rgba(0,0,0,.32), inset 0 2px 0 rgba(255,235,175,.3);
  position: relative;
  overflow: hidden;
  transition: transform .22s cubic-bezier(.3, 2, .5, 1), filter .2s;
}}
.resource-card:hover {{ transform: translateY(-5px) scale(1.02); filter: brightness(1.06); }}
.resource-card.elixir {{
  background: linear-gradient(180deg, #8647ad 0%, #4e226e 100%);
  border-color: #2c1042;
  box-shadow: 0 6px 0 #2c1042, 0 12px 20px rgba(0,0,0,.34), inset 0 2px 0 rgba(247,205,255,.3);
}}
.resource-card.dark {{
  background: linear-gradient(180deg, #4b556b 0%, #2a303f 100%);
  border-color: #171b24;
  box-shadow: 0 6px 0 #171b24, 0 12px 20px rgba(0,0,0,.34), inset 0 2px 0 rgba(205,220,255,.26);
}}
.resource-head {{
  display: flex; align-items: center; flex-wrap: wrap; gap: 7px;
  color: #fff2cf; font-size: .66rem; font-weight: 900; letter-spacing: .1em;
}}
.resource-head img, .resource-head svg {{
  width: 32px; height: 32px; object-fit: contain;
  filter: drop-shadow(0 3px 0 rgba(0,0,0,.45));
  animation: coinBob 3s ease-in-out infinite;
}}
@keyframes coinBob {{ 50% {{ transform: translateY(-3px) rotate(4deg); }} }}
.resource-head .pill {{ margin-left: auto; }}
.resource-value {{
  font-family: var(--font-display) !important;
  font-size: clamp(1.25rem, 2.2vw, 2rem);
  color: #ffe26b;
  line-height: 1.08;
  margin-top: 4px;
  text-shadow: 0 3px 0 #331c0a;
  overflow-wrap: anywhere;
}}
.resource-card.elixir .resource-value {{ color: #f6c4ff; text-shadow: 0 3px 0 #2a1040; }}
.resource-card.dark .resource-value {{ color: #d2e0ff; text-shadow: 0 3px 0 #121722; }}
.resource-count-num {{
  display: inline-block;
  animation: cnt 1.1s ease-out forwards;
  counter-reset: n var(--n);
}}
.resource-count-num::after {{ content: counter(n); }}
@keyframes cnt {{ from {{ --n: 0; }} to {{ --n: var(--to); }} }}

.storage-track {{
  height: 11px;
  background: rgba(0,0,0,.42);
  border: 2px solid rgba(255,255,255,.16);
  border-radius: 999px;
  overflow: hidden;
  margin-top: 8px;
}}
.storage-fill {{
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #df9118, #ffe77a);
  box-shadow: inset 0 2px 0 rgba(255,255,255,.45);
  transition: width .8s cubic-bezier(.2,.9,.2,1);
}}
.storage-fill.elixir {{ background: linear-gradient(90deg, #8e38c2, #f1adff); }}
.storage-fill.dark {{ background: linear-gradient(90deg, #4b6194, #b9ceff); }}
.storage-meta {{
  display: flex; justify-content: space-between;
  color: #f5dfb2; font-size: .56rem; font-weight: 800; letter-spacing: .07em; margin-top: 5px;
}}

/* Contextual Surfaces: Wood, Parchment, Stone, Magic, Battle */
.f-panel {{
  position: relative;
  border: 4px solid var(--wood-dark);
  border-radius: 18px;
  padding: 15px 18px 16px;
  margin: 8px 0 12px;
  box-shadow: 0 7px 0 var(--wood-dark), 0 12px 24px rgba(0,0,0,.28), inset 0 2px 0 rgba(255,255,255,.24);
}}
.f-panel.wood, .game-panel {{
  border: 4px solid var(--wood-dark);
  border-radius: 18px;
  padding: 15px 16px;
  background:
    repeating-linear-gradient(90deg, rgba(255,255,255,.025) 0 40px, rgba(0,0,0,.05) 40px 43px),
    linear-gradient(180deg, #8a5428 0%, #5c3414 100%);
  color: #fff6e0;
  box-shadow: 0 7px 0 var(--wood-dark), 0 14px 24px rgba(0,0,0,.28), inset 0 2px 0 rgba(255,232,175,.28);
}}
.f-panel.parchment {{
  background-color: var(--parchment);
  background: radial-gradient(circle at 50% 20%, #fff7db, var(--parchment) 72%, var(--parchment-edge));
  color: var(--ink);
  box-shadow: 0 7px 0 var(--wood-dark), 0 12px 22px rgba(0,0,0,.25), inset 0 0 0 2px rgba(169,107,50,.35);
}}
.f-panel.parchment h4, .f-panel.parchment .panel-title {{
  color: var(--ink) !important;
  text-shadow: 0 1px 0 rgba(255,255,255,.65) !important;
}}
.f-panel.parchment .panel-copy {{ color: var(--ink-soft) !important; }}
.f-panel.stone {{
  background: linear-gradient(180deg, #88909e 0%, #565d6a 100%);
  border-color: var(--stone-dark);
  color: #fff;
  box-shadow: 0 7px 0 var(--stone-dark), 0 12px 24px rgba(0,0,0,.3), inset 0 2px 0 rgba(255,255,255,.32);
}}
.f-panel.magic, .game-panel.ai, .advisor-card {{
  background:
    radial-gradient(circle at 12% 8%, rgba(212, 160, 255, 0.25), transparent 45%),
    linear-gradient(180deg, #6e3fd1 0%, #3b1d85 100%) !important;
  border: 4px solid #230f54 !important;
  border-radius: 18px;
  color: #f8efff;
  box-shadow: 0 7px 0 #1e0c48, 0 14px 26px rgba(24, 8, 60, 0.42), inset 0 2px 0 rgba(232, 198, 255, 0.35) !important;
}}
.f-panel.battle, .game-panel.battle, .attack-panel {{
  background: linear-gradient(180deg, #983724 0%, #591c12 100%) !important;
  border: 4px solid #330d07 !important;
  border-radius: 18px;
  color: #fff2e4;
  box-shadow: 0 7px 0 #2b0904, 0 14px 26px rgba(0,0,0,.36), inset 0 2px 0 rgba(255,190,130,.3) !important;
}}

.panel-tag {{ font-size: .56rem; color: #ffe07d; letter-spacing: .16em; font-weight: 900; }}
.panel-title {{ font-size: 1.12rem !important; margin: .2rem 0 .35rem; }}
.panel-copy {{ color: #f6e7c6; font-size: .75rem; font-weight: 700; line-height: 1.52; }}

/* Parchment Notice Scroll */
.notice {{
  border: 3px solid var(--wood-dark);
  border-left: 10px solid var(--gold-deep);
  background: linear-gradient(180deg, #fbf0cf, #eed295);
  color: var(--ink) !important;
  border-radius: 14px;
  padding: 11px 14px;
  font-size: .74rem;
  font-weight: 800;
  line-height: 1.5;
  margin: .45rem 0 .9rem;
  box-shadow: 0 4px 0 rgba(51,28,10,.65), inset 0 1px 0 #fff9e6;
}}
.notice b {{ color: #7a2d0a; }}

/* Room Banner */
.room-banner {{
  position: relative; isolation: isolate; overflow: hidden;
  min-height: 186px; margin: 6px 0 14px;
  border: 4px solid var(--wood-dark);
  border-radius: 22px;
  background: #2b4a26;
  box-shadow: 0 8px 0 var(--wood-dark), 0 18px 32px rgba(0,0,0,.35), inset 0 2px 0 rgba(255,244,195,.35);
}}
.room-banner-art {{ position: absolute; inset: 0; z-index: -3; }}
.room-banner-image {{
  width: 100%; height: 100%; position: absolute; inset: 0;
  object-fit: cover; object-position: center 42%;
  filter: saturate(1.22) contrast(1.06) brightness(.84);
  transform: scale(1.02);
}}
.room-banner-shade {{
  position: absolute; inset: 0; z-index: -2;
  background: linear-gradient(90deg, rgba(24, 15, 7, 0.88) 0%, rgba(28, 19, 10, 0.62) 48%, rgba(16, 20, 14, 0.14) 100%);
}}
.room-banner-copy {{ position: relative; z-index: 2; padding: 24px 28px; max-width: 760px; }}
.room-banner-eyebrow {{
  display: inline-block; padding: 3px 10px; border-radius: 999px;
  border: 2px solid var(--wood-dark); background: var(--gold); color: var(--ink);
  font: 900 .6rem var(--font-body); letter-spacing: .16em; text-transform: uppercase; margin-bottom: 8px;
}}
.room-banner-title {{ font-size: clamp(1.85rem, 3.2vw, 2.9rem) !important; line-height: .96; }}
.room-banner-description {{
  font: 800 .82rem var(--font-body); color: #f8ead0;
  margin-top: 9px; max-width: 560px; line-height: 1.48;
  text-shadow: 0 2px 4px rgba(0,0,0,.75);
}}
.room-banner-mark {{
  position: absolute; right: 18px; bottom: 14px; z-index: 2;
  padding: 7px 12px; border: 3px solid var(--wood-dark); border-radius: 12px;
  background: var(--parchment); color: var(--ink);
  font: 900 .62rem var(--font-body); letter-spacing: .1em;
  box-shadow: 0 4px 0 var(--wood-dark);
}}
.room-banner-mark span {{ display: block; color: var(--ink-soft); font-size: .46rem; letter-spacing: .14em; margin-top: 2px; }}

/* Kingdom Panorama Banner */
.kingdom-banner {{
  position: relative; overflow: hidden;
  border: 4px solid var(--wood-dark);
  border-radius: 22px; min-height: 256px;
  background: linear-gradient(180deg, #87d6ff 0%, #6bc456 58%, #3c862c 100%);
  box-shadow: 0 8px 0 var(--wood-dark), 0 18px 34px rgba(0,0,0,.35);
}}
.kingdom-copy {{ position: relative; z-index: 3; padding: 24px 28px; width: 61%; }}
.kingdom-kicker {{
  display: inline-block; padding: 3px 10px; border-radius: 999px;
  background: var(--wood-dark); color: var(--gold);
  font-size: .58rem; font-weight: 900; letter-spacing: .16em;
}}
.kingdom-title {{ font-size: clamp(1.9rem, 2.8vw, 2.8rem) !important; line-height: 1.02; margin: .5rem 0; }}
.kingdom-desc {{ color: #fff8e4; font-size: .78rem; font-weight: 800; line-height: 1.55; max-width: 490px; text-shadow: 0 2px 4px rgba(0,0,0,.6); }}
.kingdom-tags {{ display: flex; gap: 7px; flex-wrap: wrap; margin-top: 13px; }}
.kingdom-art {{
  position: absolute; right: 6px; bottom: -4px; width: 42%; height: 100%;
  display: flex; align-items: flex-end; justify-content: flex-end; z-index: 2;
  filter: drop-shadow(0 8px 12px rgba(0,0,0,.4));
}}
.kingdom-art img {{ height: 100%; max-height: 246px; width: auto; max-width: 100%; object-fit: contain; animation: floatHero 4.4s ease-in-out infinite; }}
.banner-village {{ position: absolute; inset: 0; opacity: .92; z-index: 1; pointer-events: none; }}
.banner-village svg {{ width: 100%; height: 100%; object-fit: cover; }}
@keyframes floatHero {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-7px); }} }}

/* Pills */
.pill {{
  display: inline-block; border-radius: 999px; padding: 4px 9px;
  font-size: .54rem; font-weight: 900; letter-spacing: .08em; white-space: nowrap;
  border: 2px solid var(--wood-dark);
  box-shadow: 0 2px 0 rgba(0,0,0,.3);
}}
.pill.high {{ color: #fff; background: #e0422d; }}
.pill.medium {{ color: #38200c; background: #ffd447; }}
.pill.good {{ color: #fff; background: #43a835; }}
.pill.neutral {{ color: #38200c; background: #ead3a1; }}

/* Bouncy Interactive Cards (Troops, Heroes, Spells, Codex, Quads) */
.f-card, .hero-card, .army-card, .spell-card, .codex-item-card, .codex-card, .quad {{
  position: relative;
  border: 4px solid var(--wood-dark) !important;
  border-radius: 20px !important;
  transition: transform .24s cubic-bezier(.3, 2.2, .5, 1), box-shadow .24s, filter .2s !important;
  box-shadow: 0 7px 0 var(--wood-dark), 0 12px 22px rgba(0,0,0,.28), inset 0 2px 0 rgba(255,255,255,.35) !important;
}}
.f-card:hover, .hero-card:hover, .army-card:hover, .spell-card:hover,
.codex-item-card:hover, .codex-card:hover, .quad:hover {{
  transform: translateY(-8px) rotate(-1.2deg) scale(1.035) !important;
  box-shadow: 0 14px 0 var(--wood-dark), 0 20px 30px rgba(0,0,0,.35) !important;
  filter: saturate(1.14);
}}

/* Hero Cards */
.hero-card {{
  overflow: hidden; min-height: 230px; padding: 13px;
  background: radial-gradient(circle at 50% 24%, rgba(255,222,102,.32), transparent 52%),
              linear-gradient(180deg, #5d8d3b 0%, #2f5727 100%) !important;
}}
.hero-card.upgrading {{
  background: radial-gradient(circle at 50% 24%, rgba(195,130,255,.35), transparent 52%),
              linear-gradient(180deg, #68409f 0%, #361e5e 100%) !important;
}}
.hero-image {{ height: 138px; display: flex; align-items: center; justify-content: center; }}
.hero-image img {{
  height: 100%; width: 100%; object-fit: contain;
  filter: drop-shadow(0 6px 8px rgba(0,0,0,.45));
  transition: transform .26s cubic-bezier(.3, 2.2, .5, 1);
}}
.hero-card:hover .hero-image img {{ transform: scale(1.12) translateY(-5px) rotate(3deg); }}
.hero-name {{ font-size: .96rem !important; margin-top: 6px; }}
.hero-level {{ font-family: var(--font-display) !important; font-size: 1.25rem; color: #ffe066; text-shadow: 0 2px 0 #331c0a; }}
.hero-meta {{ display: flex; justify-content: space-between; align-items: center; gap: 6px; margin-top: 3px; }}
.hero-timer {{ font-size: .64rem; font-weight: 800; color: #f7e6bf; margin-top: 4px; }}

/* Army & Spell Cards (Parchment / Arcane) */
.army-card {{
  display: flex; flex-direction: column; align-items: center; justify-content: space-between;
  padding: 10px 8px;
  background: radial-gradient(circle at 50% 25%, #fff8dc, #f1da9e 75%, #d6b066) !important;
  text-align: center; min-height: 164px;
}}
.army-card img {{
  height: 80px; width: 100%; object-fit: contain;
  filter: drop-shadow(0 5px 6px rgba(51, 28, 10, 0.35));
  animation: bob 2.8s ease-in-out infinite;
}}
.army-card:hover img {{ animation: wiggle .48s ease-in-out infinite; }}
.army-card-name {{
  font-family: var(--font-display) !important;
  font-size: .86rem; color: var(--ink) !important;
  text-shadow: none !important;
  line-height: 1.15;
  min-height: 36px; display: flex; align-items: center; justify-content: center;
}}
.army-card-role {{
  display: inline-block; padding: 2px 7px; border-radius: 999px;
  background: var(--wood); color: #fff6de; font-size: .52rem; font-weight: 900; letter-spacing: .06em;
}}

.spell-card {{
  padding: 9px 7px;
  background: linear-gradient(180deg, #653ab8 0%, #351b6c 100%) !important;
  border-color: #210e48 !important;
  text-align: center; min-height: 132px;
}}
.spell-card.active-spell {{
  border-color: #ffe066 !important;
  box-shadow: 0 0 0 3px rgba(255, 224, 102, 0.5), 0 7px 0 #210e48 !important;
}}
.spell-card img {{
  height: 66px; width: 100%; object-fit: contain;
  filter: drop-shadow(0 4px 8px rgba(0,0,0,.5));
  transition: transform .22s ease;
}}
.spell-card:hover img {{ transform: scale(1.14) rotate(-6deg); }}
.spell-card-name {{
  font-family: var(--font-display) !important;
  font-size: .82rem; color: #fff2ff !important;
  text-shadow: 0 2px 0 #1c0b3d !important;
  min-height: 28px; display: flex; justify-content: center; align-items: center;
}}

/* Quads, Codex, Builder Cards, Conflicts */
.quad {{
  min-height: 134px; padding: 13px;
  background: linear-gradient(180deg, #5c9e3c 0%, #346827 100%);
}}
.quad.purple {{ background: linear-gradient(180deg, #7444c4 0%, #43227d 100%); }}
.quad.red {{ background: linear-gradient(180deg, #ba442a 0%, #6c2013 100%); }}
.quad-icon {{ font-size: 1.45rem; }}
.quad-kicker {{ font-size: .54rem; font-weight: 900; color: #ffe58a; letter-spacing: .12em; margin-top: 5px; }}
.quad-value {{ font-family: var(--font-display) !important; font-size: 1.7rem; color: #fff; text-shadow: 0 3px 0 #261306; margin-top: 2px; }}
.quad-title {{ font-size: .74rem; font-weight: 900; color: #fff6dc; }}
.quad-note {{ font-size: .64rem; font-weight: 700; color: #eedcb6; line-height: 1.4; margin-top: 3px; }}

.builder-card {{
  display: flex; align-items: center; gap: 10px; padding: 10px 12px;
  border: 3px solid var(--wood-dark);
  background: linear-gradient(180deg, #fbf0cf, #ecd298);
  color: var(--ink);
  border-radius: 14px; margin-bottom: 8px;
  box-shadow: 0 4px 0 rgba(51, 28, 10, 0.72);
}}
.builder-icon {{
  width: 38px; height: 38px; border-radius: 10px;
  background: linear-gradient(180deg, #ffd75e, #d4821c);
  border: 2px solid var(--wood-dark);
  display: grid; place-items: center; color: var(--ink); font-size: 1.05rem; font-weight: 900; flex: none;
}}
.builder-info {{ flex: 1; min-width: 0; }}
.builder-name {{ font-size: .8rem; font-weight: 900; color: var(--ink); }}
.builder-date {{ font-size: .64rem; font-weight: 700; color: var(--ink-soft); margin-top: 2px; }}
.builder-count {{ font-family: var(--font-data); font-size: .82rem; font-weight: 800; color: #8c3f0c; text-align: right; }}

.feed-row {{
  display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px;
  border: 2px solid rgba(51, 28, 10, 0.28);
  border-radius: 13px;
  background: rgba(255, 246, 214, 0.92);
  color: var(--ink);
  margin-bottom: 7px;
  box-shadow: 0 3px 0 rgba(51, 28, 10, 0.35);
}}
.feed-icon {{
  width: 32px; height: 32px; display: grid; place-items: center; border-radius: 10px;
  background: var(--gold); border: 2px solid var(--wood-dark); color: var(--ink); font-weight: 900; flex: none;
}}
.feed-name {{ font-size: .8rem; color: var(--ink); font-weight: 900; }}
.feed-copy {{ font-size: .7rem; color: var(--ink-soft); font-weight: 700; line-height: 1.45; margin-top: 2px; }}

.mini-stat {{
  padding: 10px 11px;
  background: linear-gradient(180deg, #525968, #383e49);
  border: 3px solid #1e222a;
  border-radius: 12px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.22);
}}
.mini-value {{ font-family: var(--font-display) !important; font-size: 1.55rem; color: #ffe066; text-shadow: 0 2px 0 #171a20; }}
.mini-label {{ font-size: .54rem; font-weight: 900; letter-spacing: .1em; color: #e8edf7; margin-top: 2px; }}

.codex-item-card, .codex-card {{
  background: radial-gradient(circle at 50% 22%, #fff8dc, #f1da9e 75%, #d6b066) !important;
  padding: 10px; min-height: 196px; text-align: center;
}}
.codex-item-art {{ height: 112px; display: flex; align-items: center; justify-content: center; margin-bottom: 5px; }}
.codex-card-image {{ width: 100%; height: 108px; object-fit: contain; filter: drop-shadow(0 5px 6px rgba(51,28,10,.34)); }}
.codex-image {{ height: 78px; display: flex; align-items: center; justify-content: center; }}
.equipment-art {{ max-width: 100%; max-height: 78px; object-fit: contain; filter: drop-shadow(0 4px 5px rgba(51,28,10,.35)); }}
.codex-item-name, .codex-name {{
  font-size: .86rem !important; color: var(--ink) !important; text-shadow: none !important;
  line-height: 1.18; min-height: 28px;
}}
.codex-item-meta, .codex-meta {{ font-size: .62rem; font-weight: 800; color: var(--ink-soft); margin: 3px 0 6px; }}
.codex-item-bottom {{ display: flex; align-items: center; justify-content: center; gap: 4px; flex-wrap: wrap; margin-top: 6px; }}
.codex-detail {{
  border: 4px solid var(--wood-dark); border-radius: 18px;
  background: linear-gradient(180deg, #8b5528, #5c3414);
  padding: 15px; box-shadow: 0 7px 0 var(--wood-dark);
}}
.codex-detail-art {{ height: 250px; width: 100%; object-fit: contain; filter: drop-shadow(0 8px 12px rgba(0,0,0,.4)); }}
.codex-stat {{
  border: 3px solid var(--wood-dark); background: var(--parchment); color: var(--ink);
  border-radius: 12px; padding: 8px;
}}
.codex-stat-label {{ font-size: .52rem; color: var(--ink-soft); font-weight: 900; letter-spacing: .09em; }}
.codex-stat-value {{ font-family: var(--font-display); font-size: 1.12rem; color: var(--ink); margin-top: 2px; overflow-wrap: anywhere; }}

.conflict {{
  border: 3px solid var(--wood-dark); border-radius: 14px; padding: 11px 13px;
  background: linear-gradient(180deg, #fbf0cf, #edd398); color: var(--ink);
  margin-bottom: 8px; box-shadow: 0 4px 0 rgba(51,28,10,.65);
}}
.conflict.alert {{
  border-color: #4f0e06;
  background: linear-gradient(180deg, #ffd6cc, #f39b8b);
  color: #3a0b04;
}}
.conflict-title {{ font-size: .82rem; font-weight: 900; }}
.conflict-copy {{ font-size: .7rem; font-weight: 700; line-height: 1.48; margin-top: 3px; opacity: .9; }}

.empty-panel {{
  padding: 20px 14px; text-align: center;
  border: 3px dashed #8b5528; border-radius: 16px;
  background: rgba(243, 223, 176, 0.92); color: var(--ink);
  box-shadow: inset 0 2px 8px rgba(100, 56, 18, 0.14);
}}
.empty-symbol {{ font-size: 1.65rem; color: #b85b14; }}
.empty-title {{ font-size: 1rem !important; color: var(--ink) !important; text-shadow: none !important; margin: .25rem 0; }}
.empty-copy {{ font-size: .72rem; font-weight: 700; color: var(--ink-soft); line-height: 1.48; }}

.draft-status {{
  padding: 10px 13px; border: 3px solid var(--wood-dark); border-radius: 12px;
  background: linear-gradient(180deg, #65c243, #378325); color: #fff;
  font: 900 .74rem var(--font-body); box-shadow: 0 4px 0 var(--wood-dark);
}}

/* Streamlit Metrics & Inputs */
[data-testid="stMetric"] {{
  border: 3px solid var(--wood-dark); border-radius: 16px;
  padding: 10px 14px;
  background: linear-gradient(180deg, #fbf0cf, #ead093);
  box-shadow: 0 5px 0 var(--wood-dark);
}}
[data-testid="stMetricLabel"] p {{ color: var(--ink-soft) !important; font-weight: 900 !important; }}
[data-testid="stMetricValue"] {{ color: var(--ink) !important; font-family: var(--font-display) !important; }}

.stTextInput input, .stNumberInput input,
[data-baseweb="input"], [data-baseweb="base-input"],
[data-baseweb="select"] > div, [data-baseweb="select"] > div > div {{
  background-color: #fff7df !important; color: #38200c !important;
  border-color: var(--wood-dark) !important;
  font-weight: 800 !important;
}}
.stTextInput [data-baseweb="base-input"],
.stNumberInput [data-baseweb="base-input"],
[data-baseweb="select"] > div {{
  border: 3px solid var(--wood-dark) !important;
  border-radius: 12px !important;
}}
[data-baseweb="select"] svg {{ fill: #38200c !important; color: #38200c !important; }}
.stTextInput input::placeholder, .stNumberInput input::placeholder, textarea::placeholder {{
  color: #7d5a35 !important;
  opacity: 1 !important;
}}
.stCheckbox label p, .stRadio label p, .stMultiSelect label p,
.stSelectbox label p, .stNumberInput label p, .stTextInput label p {{
  font-weight: 900 !important; color: #fff6dc !important;
  text-shadow: 0 2px 0 #331c0a;
}}
[data-testid="stFileUploader"] {{
  border: 3px dashed var(--gold) !important; border-radius: 16px !important;
  background: rgba(51, 28, 10, 0.55) !important; padding: 6px;
}}

/* Footer & Fan Content Policy */
.footer {{
  border-top: 3px solid rgba(51, 28, 10, 0.45);
  margin-top: 1.5rem; padding-top: 10px;
  color: #f6e4bc; font-size: .58rem; font-weight: 800; letter-spacing: .06em;
  text-shadow: 0 1px 0 #261306;
}}
.fan-disclaimer {{
  font-size: .68rem; font-weight: 700; line-height: 1.5; color: #f6e4bc;
  padding-top: 6px; margin-top: 6px;
}}
.fan-disclaimer a {{ color: #ffe066; font-weight: 900; }}

/* Tooltip Bubble for Interactive Cards */
.f-tip-wrap {{ position: relative; }}
.f-tip {{
  position: absolute; left: 50%; bottom: 103%;
  transform: translateX(-50%) scale(.86);
  opacity: 0; pointer-events: none; width: max-content; max-width: 220px;
  padding: 7px 11px; border-radius: 12px;
  border: 2px solid var(--gold);
  background: var(--wood-dark); color: var(--parchment);
  font-size: .7rem; font-weight: 800; z-index: 20;
  transition: .18s cubic-bezier(.3, 2, .5, 1);
  box-shadow: 0 6px 14px rgba(0,0,0,.4);
}}
.f-tip-wrap:hover .f-tip, .f-tip-wrap:focus-within .f-tip {{
  opacity: 1; transform: translateX(-50%) scale(1);
}}

/* Analytics Chart Cards */
.f-chart-card {{
  border: 4px solid var(--wood-dark);
  border-radius: 18px;
  padding: 14px 16px;
  background-color: var(--parchment);
  background: radial-gradient(circle at 50% 15%, #fff7db, var(--parchment) 75%, var(--parchment-edge));
  color: var(--ink);
  box-shadow: 0 7px 0 var(--wood-dark), 0 12px 24px rgba(0,0,0,.28);
  margin: 8px 0 12px;
}}
.f-chart-title {{ font-family: var(--font-display); font-size: 1.05rem; color: var(--ink); }}
.f-chart-sub {{ font-size: .66rem; font-weight: 800; color: var(--ink-soft); margin-bottom: 10px; }}
.f-bar-row {{ margin: 7px 0; }}
.f-bar-head {{ display: flex; justify-content: space-between; font-size: .72rem; font-weight: 900; color: var(--ink); margin-bottom: 3px; }}
.f-bar-track {{
  height: 15px; border-radius: 999px; border: 2px solid var(--wood-dark);
  background: #d3b882; overflow: hidden;
}}
.f-bar-fill {{
  height: 100%; border-radius: 999px;
  box-shadow: inset 0 2px 0 rgba(255,255,255,.45);
  transition: width .7s cubic-bezier(.2,.9,.2,1);
}}

@keyframes bob {{ 50% {{ transform: translateY(-6px); }} }}
@keyframes wiggle {{ 25% {{ transform: rotate(-7deg); }} 75% {{ transform: rotate(7deg); }} }}

.asset-img {{ max-width: 100%; object-fit: contain; }}
.asset-fallback {{
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
  border: 2px dashed var(--wood-edge); border-radius: 10px;
  background: rgba(51,28,10,.15); color: var(--gold); font-family: var(--font-display); font-size: 1.35rem;
}}
.asset-fallback small {{ font-family: var(--font-body); font-size: .5rem; font-weight: 800; color: var(--ink-soft); }}

@media (max-width: 980px) {{
  .block-container {{ padding-left: 1rem; padding-right: 1rem; }}
  .kingdom-copy {{ width: 78%; }}
  .kingdom-art {{ width: 38%; opacity: .82; }}
  .builder-card {{ flex-wrap: wrap; }}
  .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
    font-size: .84rem !important;
    padding: .4rem .6rem !important;
    white-space: normal !important;
    line-height: 1.15 !important;
  }}
}}
@media (max-width: 640px) {{
  .kingdom-art {{ opacity: .22; width: 55%; }}
  .kingdom-copy {{ width: 100%; padding: 18px; }}
  .topbar {{ flex-direction: column; align-items: flex-start; }}
  .room-banner-mark {{ display: none; }}
}}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{
    animation: none !important;
    transition: none !important;
    scroll-behavior: auto !important;
  }}
  .resource-count-num::after {{ content: attr(data-final); }}
}}
"""


def _cloud_svg(fill: str = "#fff8e8") -> str:
    return (
        f'<svg viewBox="0 0 220 90" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">'
        f'<path d="M26 70 Q10 70 10 54 Q10 38 28 38 Q36 16 62 18 Q84 6 112 20 '
        f'Q140 8 164 26 Q196 26 202 48 Q214 54 206 68 Q200 74 186 74 L32 74 Z" '
        f'fill="{fill}" stroke="#331c0a" stroke-width="4" stroke-linejoin="round"/></svg>'
    )


def _render_living_environment(scene_key: str, env: dict[str, Any]) -> None:
    """Render the page-specific ambient background, clouds or fire overlay, and
    side characters actively using powers and playing.
    """
    is_attack = env["mode"] == "fire"
    pieces: list[str] = [
        '<div class="scout-scenery-backdrop" aria-hidden="true"></div>',
        '<div class="scout-scenery-tint" aria-hidden="true"></div>',
    ]

    if is_attack:
        flames = "".join('<div class="scout-flame-tongue"></div>' for _ in range(11))
        embers = "".join(
            f'<span class="scout-overlay-ember" style="left:{(i * 9 + 4) % 97}%;'
            f'animation-delay:-{(i * 0.43):.2f}s;animation-duration:{3.2 + (i % 4) * 0.55:.2f}s"></span>'
            for i in range(14)
        )
        pieces.append(
            f'<div class="scout-fire-overlay" aria-hidden="true">'
            f'<div class="scout-fire-vignette"></div>'
            f'<div class="scout-flame-wall">{flames}</div>{embers}</div>'
        )
    else:
        cloud_fill = "#d9c8ff" if scene_key == "oracle" else "#fff8e8"
        clouds = "".join(
            f'<div class="scout-cloud c{i}">{_cloud_svg(cloud_fill)}</div>'
            for i in range(1, 5)
        )
        mote_colors = {
            "firefly": "#ffe86b",
            "gear": "#ffb84d",
            "sparkle": "#ffe87a",
            "arcane": "#cc8fff",
            "torch": "#ff8738",
            "dust": "#f7df99",
            "star": "#b5d6ff",
        }
        mcol = mote_colors.get(env["particle"], "#ffe86b")
        motes = "".join(
            f'<span class="scout-mote" style="left:{(i * 11 + 6) % 94}%;top:{(i * 13 + 12) % 82}%;'
            f'width:{5 + (i % 3) * 3}px;height:{5 + (i % 3) * 3}px;background:{mcol};'
            f'box-shadow:0 0 10px {mcol};animation-delay:-{i * 0.7:.1f}s"></span>'
            for i in range(10)
        )
        pieces.append(f'<div class="scout-cloud-layer" aria-hidden="true">{clouds}{motes}</div>')

    # Side companions (characters using their powers and playing on the flanks)
    left_path, left_name, left_power, left_anim = env["left_char"]
    right_path, right_name, right_power, right_anim = env["right_char"]
    left_uri = asset_uri(left_path)
    right_uri = asset_uri(right_path)

    companions: list[str] = []
    if left_uri:
        companions.append(
            f'<div class="scout-companion left power-{left_anim}">'
            f'<div class="scout-companion-stage"><div class="scout-companion-aura"></div>'
            f'<img src="{left_uri}" alt="" loading="lazy"></div>'
            f'<span class="scout-companion-tag">{html.escape(left_power)}</span></div>'
        )
    if right_uri:
        companions.append(
            f'<div class="scout-companion right power-{right_anim}">'
            f'<div class="scout-companion-stage"><div class="scout-companion-aura"></div>'
            f'<img src="{right_uri}" alt="" loading="lazy"></div>'
            f'<span class="scout-companion-tag">{html.escape(right_power)}</span></div>'
        )
    if companions:
        pieces.append(
            f'<div class="scout-side-companions" aria-hidden="true">{"".join(companions)}</div>'
        )

    st.markdown("".join(pieces), unsafe_allow_html=True)


def _inject_interactive_fx(is_attack: bool = False) -> None:
    """Attach magnetic buttons + weapon slash sparks into parent document."""
    spark_color = "#ff6a26" if is_attack else "#ffc83d"
    spark_glyph = "🔥" if is_attack else "✦"
    components.html(
        f"""<script>
        (function() {{
          const d = window.parent.document;
          const rm = window.parent.matchMedia('(prefers-reduced-motion: reduce)').matches;
          window.parent.__scoutSparkColor = {json.dumps(spark_color)};
          window.parent.__scoutSparkGlyph = {json.dumps(spark_glyph)};
          if (d.getElementById('scout-fx-installed') || rm) return;
          const mark = d.createElement('i');
          mark.id = 'scout-fx-installed';
          d.body.appendChild(mark);

          d.addEventListener('mousemove', function(e) {{
            d.querySelectorAll('.stButton>button, .stFormSubmitButton>button').forEach(function(b) {{
              const r = b.getBoundingClientRect();
              const dx = e.clientX - (r.x + r.width / 2);
              const dy = e.clientY - (r.y + r.height / 2);
              const dist = Math.hypot(dx, dy);
              b.style.translate = dist < 115 ? (dx * 0.16) + 'px ' + (dy * 0.16) + 'px' : '0 0';
            }});
            if (Math.random() < 0.22) {{
              const p = d.createElement('b');
              p.textContent = window.parent.__scoutSparkGlyph || '✦';
              p.style.cssText = 'position:fixed;left:' + e.clientX + 'px;top:' + e.clientY +
                'px;pointer-events:none;color:' + (window.parent.__scoutSparkColor || '#ffc83d') +
                ';font-size:12px;z-index:99999;transition:transform .65s ease-out,opacity .65s ease-out;opacity:.95';
              d.body.appendChild(p);
              requestAnimationFrame(function() {{
                p.style.transform = 'translate(' + ((Math.random() - .5) * 26) + 'px,' + (16 + Math.random() * 14) + 'px) scale(.25) rotate(35deg)';
                p.style.opacity = '0';
              }});
              setTimeout(function() {{ p.remove(); }}, 700);
            }}
          }}, {{ passive: true }});

          d.addEventListener('click', function(e) {{
            for (let i = 0; i < 6; i++) {{
              const s = d.createElement('span');
              const ang = (Math.PI * 2 * i) / 6 + Math.random() * 0.4;
              const dist = 20 + Math.random() * 22;
              s.style.cssText = 'position:fixed;left:' + e.clientX + 'px;top:' + e.clientY +
                'px;width:7px;height:7px;border-radius:50%;pointer-events:none;z-index:99999;' +
                'background:' + (window.parent.__scoutSparkColor || '#ffc83d') +
                ';box-shadow:0 0 8px #fff;transition:transform .42s ease-out,opacity .42s ease-out;opacity:1';
              d.body.appendChild(s);
              requestAnimationFrame(function() {{
                s.style.transform = 'translate(' + (Math.cos(ang) * dist) + 'px,' + (Math.sin(ang) * dist) + 'px) scale(.1)';
                s.style.opacity = '0';
              }});
              setTimeout(function() {{ s.remove(); }}, 450);
            }}
          }}, {{ passive: true }});
        }})();
        </script>""",
        height=0,
    )


# ---------------------------------------------------------------------------
# Reusable Fantasy UI Components
# ---------------------------------------------------------------------------

def panel(title: str, body_html: str, variant: str = "parchment", tag: str = "") -> None:
    """Render a themed fantasy panel.

    variant: wood | parchment | stone | magic | battle
    """
    tag_html = f'<div class="panel-tag">{html.escape(tag)}</div>' if tag else ""
    st.markdown(
        f'<div class="f-panel {html.escape(variant)}">{tag_html}'
        f"<h4>{html.escape(title)}</h4>{body_html}</div>",
        unsafe_allow_html=True,
    )


def resource_card_animated(
    label: str,
    kind: str,
    value: Any,
    capacity: Any = None,
    pill_html: str = "",
) -> None:
    """Animated resource counter card with genuine Clash resource icon."""
    icon_paths = {
        "gold": "game/resources/gold.webp",
        "elixir": "game/resources/elixir.webp",
        "dark": "game/resources/dark_elixir.webp",
    }
    icon = img_tag(icon_paths.get(kind, "game/resources/gold.webp"), label, "res-icon", label[:1])

    try:
        int_val = int(value)
        formatted = f"{int_val:,}"
        count_html = (
            f'<span class="resource-count-num" style="--to:{int_val}" '
            f'data-final="{html.escape(formatted)}"></span>'
        )
    except (TypeError, ValueError):
        count_html = "—"

    if capacity is not None:
        try:
            pct = max(0.0, min(100.0, float(value) / float(capacity) * 100))
            cap_str = f"{int(capacity):,}"
            meter = (
                f'<div class="storage-track"><div class="storage-fill {html.escape(kind)}" '
                f'style="width:{pct:.1f}%"></div></div>'
                f'<div class="storage-meta"><span>{pct:.0f}% STORAGE USED</span>'
                f"<span>CAPACITY {html.escape(cap_str)}</span></div>"
            )
        except (TypeError, ValueError, ZeroDivisionError):
            meter = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT VALID</span></div>'
    else:
        meter = '<div class="storage-meta"><span>PLAYER BALANCE</span><span>CAPACITY NOT SYNCED</span></div>'

    st.markdown(
        f'<div class="resource-card {html.escape(kind)}">'
        f'<div class="resource-head">{icon}<span>{html.escape(label)}</span>{pill_html}</div>'
        f'<div class="resource-value">{count_html}</div>{meter}</div>',
        unsafe_allow_html=True,
    )


def horizontal_bar_chart(
    title: str,
    subtitle: str,
    rows: list[tuple[str, float, str, str]],
    empty_msg: str = "No metrics recorded yet.",
) -> None:
    """Render an interactive parchment bar chart with real values.

    Each row in `rows` is (label, percentage_0_to_100, display_value, bar_color).
    """
    if not rows:
        st.markdown(
            f'<div class="f-chart-card"><div class="f-chart-title">{html.escape(title)}</div>'
            f'<div class="f-chart-sub">{html.escape(subtitle)}</div>'
            f'<div class="panel-copy" style="color:var(--ink-soft)">{html.escape(empty_msg)}</div></div>',
            unsafe_allow_html=True,
        )
        return

    bars_html = []
    for label, pct, shown, color in rows:
        clamped = max(3.0, min(100.0, float(pct)))
        bars_html.append(
            f'<div class="f-bar-row f-tip-wrap" tabindex="0">'
            f'<div class="f-bar-head"><span>{html.escape(label)}</span><span>{html.escape(shown)}</span></div>'
            f'<div class="f-bar-track"><div class="f-bar-fill" style="width:{clamped:.1f}%;background:{html.escape(color)}"></div></div>'
            f'<div class="f-tip" role="tooltip">{html.escape(label)}: {html.escape(shown)}</div></div>'
        )
    st.markdown(
        f'<div class="f-chart-card"><div class="f-chart-title">{html.escape(title)}</div>'
        f'<div class="f-chart-sub">{html.escape(subtitle)}</div>{"".join(bars_html)}</div>',
        unsafe_allow_html=True,
    )


def mission_card(
    opponent: str,
    stars: int | str,
    destruction: int | str,
    date_text: str,
    result_text: str,
    loot: dict[str, Any] | None = None,
) -> None:
    """Render an illustrated battle history mission card on parchment."""
    try:
        star_count = max(0, min(3, int(stars)))
        star_html = "".join(
            '<span style="color:#ffb81c;text-shadow:0 2px 0 #331c0a">★</span>'
            if i < star_count
            else '<span style="color:#8b724c">★</span>'
            for i in range(3)
        )
    except (TypeError, ValueError):
        star_html = f'<span style="font-size:1rem">{html.escape(str(stars))}</span>'

    loot_parts = [f"{html.escape(str(k))}: {html.escape(str(v))}" for k, v in (loot or {}).items()]
    loot_line = " · ".join(loot_parts) if loot_parts else result_text
    st.markdown(
        f'<div class="f-panel parchment" style="padding:12px 16px">'
        f'<div style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap">'
        f'<div><div style="font-family:var(--font-display);font-size:1.05rem;color:var(--ink)">'
        f'⚔ Raid vs {html.escape(str(opponent))}</div>'
        f'<div style="font-size:.7rem;font-weight:800;color:var(--ink-soft);margin-top:2px">'
        f'{html.escape(str(date_text))} · {html.escape(str(destruction))}% destruction · {loot_line}</div></div>'
        f'<div style="font-size:1.75rem;letter-spacing:3px">{star_html}</div></div></div>',
        unsafe_allow_html=True,
    )


def victory(stars: int = 3, height: int = 270) -> None:
    """Celebratory 3-star Clash victory pop + starburst + confetti canvas."""
    components.html(
        f"""
<link href="{FONT_LINK}" rel="stylesheet">
<style>
  body {{ margin:0; overflow:hidden; font-family:'Lilita One',sans-serif; text-align:center; background:transparent; }}
  .wrap {{
    position:relative; height:{height}px; border:4px solid #331c0a; border-radius:20px;
    background:radial-gradient(circle at 50% 45%, #fff2a6 0%, #c66f1a 45%, #3d1d0c 100%);
    overflow:hidden; box-shadow:inset 0 0 40px rgba(255,210,70,.35);
  }}
  .rays {{
    position:absolute; left:50%; top:46%; width:560px; height:560px;
    margin:-280px 0 0 -280px; opacity:.32;
    background:repeating-conic-gradient(from 0deg, #fff6b8 0deg 14deg, transparent 14deg 28deg);
    border-radius:50%; animation:spin 16s linear infinite;
  }}
  @keyframes spin {{ to {{ transform:rotate(360deg); }} }}
  .row {{ position:relative; z-index:2; display:flex; justify-content:center; gap:12px; margin-top:34px; }}
  svg {{
    width:90px; transform:scale(0) rotate(-42deg);
    filter:drop-shadow(0 6px 0 #331c0a);
    animation:pop .62s cubic-bezier(.3,2.4,.5,1) forwards;
  }}
  svg:nth-child(2) {{ animation-delay:.32s; width:122px; margin-top:-22px; }}
  svg:nth-child(3) {{ animation-delay:.64s; }}
  @keyframes pop {{ to {{ transform:scale(1) rotate(0); }} }}
  h2 {{
    position:relative; z-index:2; margin:8px 0 2px; color:#fff8d6; font-size:2.4rem;
    text-shadow:0 4px 0 #331c0a, 0 8px 18px rgba(0,0,0,.5);
    opacity:0; animation:fadeUp .5s .95s forwards;
  }}
  p {{
    position:relative; z-index:2; margin:0; font-family:'Nunito Sans',sans-serif;
    font-weight:900; font-size:.78rem; color:#ffe7a8; letter-spacing:.08em;
    opacity:0; animation:fadeUp .5s 1.1s forwards;
  }}
  @keyframes fadeUp {{ from {{ opacity:0; transform:translateY(8px); }} to {{ opacity:1; transform:translateY(0); }} }}
  canvas {{ position:absolute; inset:0; z-index:3; pointer-events:none; }}
  @media (prefers-reduced-motion:reduce) {{
    .rays, svg, h2, p {{ animation:none !important; transform:none !important; opacity:1 !important; }}
  }}
</style>
<div class="wrap">
  <div class="rays"></div>
  <div class="row">{''.join(
      f'<svg viewBox="0 0 24 24"><path d="M12 1.5l3 6.9 7.5.7-5.7 5 1.7 7.4L12 17.6 5.5 21.5l1.7-7.4-5.7-5 7.5-.7z" '
      f'fill="{"#ffd84d" if i < stars else "#6b5a45"}" stroke="#331c0a" stroke-width="1.5" stroke-linejoin="round"/></svg>'
      for i in range(3)
  )}</div>
  <h2>{"THREE-STAR VICTORY!" if stars == 3 else "VICTORY!" if stars else "DEFEAT"}</h2>
  <p>VISUAL CELEBRATION PREVIEW · PLAYER-CONTROLLED SIMULATION ONLY</p>
  <canvas id="c"></canvas>
</div>
<script>
if (!matchMedia('(prefers-reduced-motion:reduce)').matches && {stars} > 0) {{
  const c = document.getElementById('c'), x = c.getContext('2d');
  c.width = innerWidth; c.height = {height};
  const cols = ['#ffc83d', '#ff7a1a', '#3fa7ff', '#9b5cff', '#5cb338', '#fff4b8'];
  let P = Array.from({{length: {48 * stars}}}, () => ({{
    x: c.width / 2 + (Math.random() - .5) * 90,
    y: 95,
    vx: (Math.random() - .5) * 12,
    vy: -Math.random() * 10 - 3,
    r: Math.random() * 6 + 3,
    c: cols[Math.random() * cols.length | 0],
    a: Math.random() * 6.28
  }}));
  (function tick() {{
    x.clearRect(0, 0, c.width, c.height);
    P.forEach(p => {{
      p.vy += 0.24; p.x += p.vx; p.y += p.vy; p.a += 0.18;
      x.save(); x.translate(p.x, p.y); x.rotate(p.a);
      x.fillStyle = p.c; x.fillRect(-p.r, -p.r / 2, p.r * 2, p.r);
      x.restore();
    }});
    P = P.filter(p => p.y < c.height + 24);
    if (P.length) requestAnimationFrame(tick);
  }})();
}}
</script>""",
        height=height,
        scrolling=False,
    )


# ---------------------------------------------------------------------------
# Immersive Interactive Attack Battlefield Theatre
# ---------------------------------------------------------------------------

def battlefield(
    advice: str,
    hero_entries: list[dict[str, Any]],
    troop_entries: list[dict[str, Any]],
    spell_entries: list[dict[str, Any]],
    background_uri: str | None = None,
    has_target: bool = False,
    status_label: str = "WAR ARENA SCENERY · CLICK TO CAST SPELLS",
    advisor_uri: str | None = None,
    owl_uri: str | None = None,
    height: int = 590,
) -> None:
    """Render the full interactive Attack battlefield stage.

    Features:
    - Real scenery or player-uploaded target base screenshot.
    - Animated Cartoon Village Fortifications (when no screenshot uploaded)
      with flickering flames, rising embers, and drifting war smoke.
    - Deployed Draft Troops marching/hovering from the user's real army draft.
    - Interactive Hero Showcase strip: clicking a hero triggers their power
      burst on the battlefield!
    - Interactive Spell Casting toolbar: pick Lightning, Rage, Freeze, Heal,
      Earthquake, or Fireball Strike and click anywhere on the battlefield!
    - Animated AI Attack Advisor (Grand Warden + Electro Owl) with eye tracking
      and typewriter speech bubble displaying real advice.
    """
    if background_uri is None:
        background_uri = asset_uri("game/sceneries/war_arena_scenery.webp")
    if advisor_uri is None:
        advisor_uri = asset_uri("heroes/grand_warden.png")
    if owl_uri is None:
        owl_uri = asset_uri("game/pets/electro_owl.webp")

    cfg = json.dumps(
        {
            "advice": advice or "Upload an enemy base and draft your army, Chief. Click anywhere on the arena to test spell impacts!",
            "heroes": hero_entries,
            "troops": troop_entries,
            "spells": spell_entries,
            "bg": background_uri,
            "hasTarget": bool(has_target),
            "status": status_label,
            "advisor": advisor_uri,
            "owl": owl_uri,
        }
    )
    html_doc = (
        _BATTLEFIELD_HTML.replace("__CFG__", cfg).replace("__FONT__", FONT_LINK)
    )
    components.html(html_doc, height=height, scrolling=False)


_BATTLEFIELD_HTML = r"""
<link href="__FONT__" rel="stylesheet">
<style>
* { box-sizing: border-box; }
body { margin: 0; overflow: hidden; font-family: 'Nunito Sans', sans-serif; user-select: none; }
#w {
  position: relative; width: 100%; height: 100vh;
  border: 5px solid #331c0a; border-radius: 22px; overflow: hidden;
  background: radial-gradient(circle at 50% 25%, #8a3519, #3b170e 58%, #160b08 100%);
  box-shadow: inset 0 0 40px rgba(0,0,0,.55);
  transition: transform .04s;
}
#bgimg {
  position: absolute; inset: 0;
  background-size: cover; background-position: center;
  filter: brightness(.72) saturate(1.18) contrast(1.06);
}
#bgimg.target-mode {
  background-size: contain; background-repeat: no-repeat; background-color: #140f0c;
  filter: brightness(.9) contrast(1.05);
}
#vignette {
  position: absolute; inset: 0; pointer-events: none;
  background:
    linear-gradient(90deg, rgba(16,8,5,.84) 0%, rgba(18,10,7,.34) 46%, rgba(16,8,5,.58) 100%),
    linear-gradient(0deg, rgba(22,9,5,.86) 0%, transparent 48%, rgba(15,8,5,.36) 100%);
}
svg#arena-svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
canvas#fx { position: absolute; inset: 0; width: 100%; height: 100%; cursor: crosshair; z-index: 3; }

/* Header HUD */
#hud-top {
  position: absolute; left: 20px; top: 16px; right: 20px; z-index: 4;
  display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;
  pointer-events: none;
}
.kicker {
  display: inline-block; padding: 3px 10px; border-radius: 999px;
  background: #ff7a1a; border: 2px solid #331c0a; color: #fff;
  font: 900 11px 'Nunito Sans', sans-serif; letter-spacing: .16em;
}
.title {
  font: 400 clamp(26px, 3.8vw, 44px) 'Lilita One', sans-serif;
  color: #fff3d6; line-height: .96; margin: 7px 0 6px;
  text-shadow: 0 4px 0 #331c0a, 0 8px 18px rgba(0,0,0,.65);
}
.sub {
  max-width: 440px; font: 800 13px 'Nunito Sans', sans-serif;
  color: #f5dfbe; line-height: 1.45; text-shadow: 0 2px 6px #000;
}
.stamps { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 10px; }
.stamp {
  padding: 5px 10px; border: 2px solid #331c0a; border-radius: 999px;
  background: #f3dfb0; color: #38200c; font: 900 10px 'Nunito Sans', sans-serif;
  letter-spacing: .07em; box-shadow: 0 3px 0 #331c0a;
}

/* Interactive Spell Toolbar */
#spell-bar {
  pointer-events: auto;
  display: flex; flex-wrap: wrap; gap: 6px; justify-content: flex-end; max-width: 460px;
}
.sp-btn {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 5px 10px; border-radius: 12px;
  border: 3px solid #331c0a; background: linear-gradient(180deg, #5e38a8, #361c6b);
  color: #fff; font: 800 11px 'Nunito Sans', sans-serif; cursor: pointer;
  box-shadow: 0 4px 0 #210e48; transition: transform .14s cubic-bezier(.3,2,.5,1);
}
.sp-btn:hover { transform: translateY(-3px) scale(1.05); }
.sp-btn.active {
  background: linear-gradient(180deg, #ffe066, #ff8f26); color: #38200c;
  box-shadow: 0 4px 0 #331c0a, 0 0 14px rgba(255,204,61,.75);
}
.sp-btn img { width: 20px; height: 20px; object-fit: contain; }

/* Deployed Troops Row */
#troop-layer {
  position: absolute; left: 22px; right: 340px; bottom: 132px; z-index: 4;
  display: flex; flex-wrap: wrap; gap: 10px; align-items: center; pointer-events: none;
}
.deployed-troop {
  position: relative; display: flex; flex-direction: column; align-items: center;
  padding: 5px 7px; border-radius: 12px;
  background: rgba(34, 18, 9, 0.72); border: 2px solid #ffc83d;
  animation: troopBob 2.1s ease-in-out infinite;
}
.deployed-troop img { width: 46px; height: 46px; object-fit: contain; filter: drop-shadow(0 4px 5px #000); }
.deployed-troop span {
  position: absolute; top: -7px; right: -7px;
  padding: 1px 6px; border-radius: 999px; border: 2px solid #331c0a;
  background: #ff7a1a; color: #fff; font: 900 10px 'Nunito Sans', sans-serif;
}
@keyframes troopBob { 50% { transform: translateY(-7px); } }

/* Hero Lineup */
#heroes {
  position: absolute; left: 18px; bottom: 16px; z-index: 5;
  display: flex; gap: 10px; align-items: flex-end;
}
.hero-chip {
  width: 92px; padding: 6px 6px 5px; text-align: center; cursor: pointer;
  border: 3px solid #331c0a; border-radius: 14px;
  background: linear-gradient(180deg, #744620, #3f220d);
  box-shadow: 0 5px 0 #261306;
  transition: transform .2s cubic-bezier(.3,2.3,.5,1), filter .18s;
  animation: heroFloat 2.6s ease-in-out infinite;
}
.hero-chip:hover { animation: none; transform: translateY(-10px) scale(1.09) rotate(-2deg); filter: brightness(1.15); }
.hero-chip img { width: 68px; height: 68px; object-fit: contain; filter: drop-shadow(0 4px 6px #0009); }
.hero-chip .hn { font: 400 11px 'Lilita One', sans-serif; color: #fff3d6; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hero-chip .hl { font: 900 9px 'Nunito Sans', sans-serif; color: #ffd45e; }
@keyframes heroFloat { 50% { transform: translateY(-5px); } }

/* Animated AI Advisor */
#adv {
  position: absolute; right: 16px; bottom: 16px; z-index: 5;
  display: flex; align-items: flex-end; gap: 10px; max-width: 47%;
  pointer-events: none;
}
#bub {
  background: linear-gradient(180deg, #fbf0cf, #edd194);
  border: 4px solid #331c0a; border-radius: 18px;
  padding: 10px 14px; color: #38200c; font: 800 13px 'Nunito Sans', sans-serif;
  line-height: 1.38; min-height: 54px; position: relative;
  box-shadow: 0 5px 0 #331c0a, 0 10px 18px rgba(0,0,0,.4);
}
#bub::after {
  content: ''; position: absolute; right: -16px; bottom: 18px;
  border: 9px solid transparent; border-left-color: #331c0a;
}
#adv-chars { position: relative; width: 106px; height: 118px; flex: none; }
#adv-warden {
  position: absolute; right: 0; bottom: 0; width: 96px; height: 106px; object-fit: contain;
  filter: drop-shadow(0 6px 8px rgba(0,0,0,.6));
  animation: heroFloat 2.9s ease-in-out infinite;
}
#adv-owl {
  position: absolute; left: -6px; top: -6px; width: 52px; height: 52px; object-fit: contain;
  filter: drop-shadow(0 4px 6px rgba(0,0,0,.55));
  animation: owlHover 2.1s ease-in-out infinite;
}
@keyframes owlHover { 50% { transform: translateY(-9px) rotate(-6deg); } }

#hint {
  position: absolute; left: 50%; top: 54%; transform: translate(-50%, -50%); z-index: 4;
  padding: 7px 15px; border-radius: 999px; border: 3px solid #331c0a;
  background: rgba(255, 224, 102, 0.94); color: #38200c;
  font: 400 16px 'Lilita One', sans-serif; pointer-events: none;
  box-shadow: 0 4px 0 #331c0a;
  animation: hintPulse 1.6s ease-in-out infinite;
}
@keyframes hintPulse { 50% { transform: translate(-50%, -54%) scale(1.05); } }

@media (max-width: 780px) {
  #hud-top { flex-direction: column; gap: 8px; }
  #spell-bar { justify-content: flex-start; max-width: 100%; }
  .sub { display: none; }
  #hint { top: 64%; font-size: 13px; padding: 5px 11px; }
  #adv { max-width: 56%; }
  #bub { font-size: 11px; padding: 8px 10px; }
  #adv-chars { width: 76px; height: 86px; }
  #adv-warden { width: 68px; height: 76px; }
  #adv-owl { width: 38px; height: 38px; }
  #heroes { flex-wrap: wrap; max-width: 42%; gap: 6px; }
  .hero-chip { width: 64px; padding: 4px; }
  .hero-chip img { width: 42px; height: 42px; }
  .hero-chip .hn { font-size: 10px; }
  #troop-layer { display: none; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
</style>

<div id="w" role="region" aria-label="Interactive Battlefield Theatre. Click anywhere to cast spells or trigger explosions.">
  <div id="bgimg"></div>
  <svg id="arena-svg" viewBox="0 0 1100 590" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <g id="village-forts"></g>
  </svg>
  <div id="vignette"></div>
  <canvas id="fx"></canvas>

  <div id="hud-top">
    <div>
      <span class="kicker">🔥 S.C.O.U.T. ATTACK THEATRE</span>
      <div class="title">PLAN THE PERFECT STRIKE.</div>
      <div class="sub">Click anywhere on the battlefield to cast your chosen spell &amp; test explosions. Click a Hero below to trigger their signature power!</div>
      <div class="stamps">
        <span class="stamp" id="st-status"></span>
        <span class="stamp">CV PIPELINE · STANDBY</span>
      </div>
    </div>
    <div id="spell-bar" aria-label="Spell caster selector"></div>
  </div>

  <div id="hint">⚔ Click Battlefield to Cast!</div>
  <div id="troop-layer"></div>
  <div id="heroes"></div>

  <div id="adv">
    <div id="bub" aria-live="polite"></div>
    <div id="adv-chars">
      <img id="adv-owl" alt="Electro Owl" style="display:none">
      <img id="adv-warden" alt="Grand Warden" style="display:none">
    </div>
  </div>
</div>

<script>
const C = __CFG__;
const RM = matchMedia('(prefers-reduced-motion: reduce)').matches;
const W = document.getElementById('w');
const cv = document.getElementById('fx');
const g = cv.getContext('2d');

// Background image
const bgEl = document.getElementById('bgimg');
if (C.bg) {
  bgEl.style.backgroundImage = `url(${C.bg})`;
  if (C.hasTarget) bgEl.classList.add('target-mode');
}
document.getElementById('st-status').textContent = C.status;
if (C.advisor) { const w = document.getElementById('adv-warden'); w.src = C.advisor; w.style.display = 'block'; }
if (C.owl) { const o = document.getElementById('adv-owl'); o.src = C.owl; o.style.display = 'block'; }

// Procedural illustrated fortifications when no target screenshot is uploaded
const fires = [];
const forts = document.getElementById('village-forts');
if (!C.hasTarget) {
  function drawTower(x, y, s, burning) {
    forts.insertAdjacentHTML('beforeend',
      `<g transform="translate(${x} ${y}) scale(${s})" stroke="#2a1508" stroke-width="4" stroke-linejoin="round">` +
      `<rect x="-26" y="-108" width="52" height="114" rx="5" fill="#7d8491"/>` +
      `<path d="M-34 -108 L-34 -128 L-18 -128 L-18 -116 L-6 -116 L-6 -128 L6 -128 L6 -116 L18 -116 L18 -128 L34 -128 L34 -108 Z" fill="#a7aeb9"/>` +
      `<rect x="-9" y="-76" width="18" height="28" rx="9" fill="#231208"/>` +
      `</g>`
    );
    if (burning) fires.push([x, y - 124 * s, s * 1.25]);
  }
  function drawHall(x, y, s, roof, wall, burning) {
    forts.insertAdjacentHTML('beforeend',
      `<g transform="translate(${x} ${y}) scale(${s})" stroke="#2a1508" stroke-width="4" stroke-linejoin="round">` +
      `<rect x="-36" y="-38" width="72" height="44" rx="4" fill="${wall}"/>` +
      `<path d="M-46 -34 L0 -80 L46 -34 Z" fill="${roof}"/>` +
      `<rect x="-10" y="-18" width="20" height="24" rx="8" fill="#3a1e0c"/>` +
      `<rect x="15" y="-28" width="11" height="11" fill="#ffd25e"/>` +
      `</g>`
    );
    if (burning) fires.push([x, y - 76 * s, s]);
  }
  drawHall(230, 415, 1.0, '#c63b23', '#dfb877', true);
  drawTower(410, 398, 1.05, true);
  drawHall(585, 420, 1.28, '#9b5cff', '#f0cf8e', true);
  drawTower(765, 395, 1.0, false);
  drawHall(925, 418, 0.96, '#d97a1f', '#d5ad68', true);
} else {
  // Subtle ambient edge embers even with target screenshot
  fires.push([140, 490, 0.9], [950, 480, 0.9]);
}

// Deployed draft troops from user's local draft
const troopLayer = document.getElementById('troop-layer');
(C.troops || []).forEach((t, idx) => {
  if (!t.count || t.count <= 0) return;
  const el = document.createElement('div');
  el.className = 'deployed-troop';
  el.style.animationDelay = `-${idx * 0.35}s`;
  el.innerHTML = (t.uri ? `<img src="${t.uri}" alt="">` : '') + `<span>x${t.count}</span>`;
  troopLayer.appendChild(el);
});

// Active spell toolbar
let activeSpell = 'fire';
const spellBar = document.getElementById('spell-bar');
const baseActions = [
  { id: 'fire', name: '💥 Strike', uri: null },
  { id: 'lightning', name: '⚡ Lightning', uri: null },
  { id: 'rage', name: '🟣 Rage', uri: null },
  { id: 'freeze', name: '❄️ Freeze', uri: null },
  { id: 'heal', name: '💛 Heal', uri: null },
];
const spellButtons = (C.spells && C.spells.length)
  ? [{ id: 'fire', name: '💥 Strike', uri: null }].concat(C.spells)
  : baseActions;

spellButtons.forEach((sp, idx) => {
  const b = document.createElement('button');
  b.type = 'button';
  b.className = 'sp-btn' + (idx === 0 ? ' active' : '');
  b.innerHTML = (sp.uri ? `<img src="${sp.uri}" alt="">` : '') + `<span>${sp.name}</span>`;
  b.onclick = (ev) => {
    ev.stopPropagation();
    activeSpell = sp.id;
    spellBar.querySelectorAll('.sp-btn').forEach(x => x.classList.remove('active'));
    b.classList.add('active');
  };
  spellBar.appendChild(b);
});

// Hero chips with power trigger on click
const heroBox = document.getElementById('heroes');
(C.heroes || []).forEach((h, idx) => {
  const el = document.createElement('div');
  el.className = 'hero-chip';
  el.style.animationDelay = `-${idx * 0.45}s`;
  el.innerHTML =
    (h.uri ? `<img src="${h.uri}" alt="${h.name}">` : '') +
    `<div class="hn">${h.name}</div><div class="hl">LVL ${h.level}</div>`;
  el.onclick = () => {
    const rect = el.getBoundingClientRect();
    const kind = h.name.toLowerCase().includes('queen') ? 'freeze'
      : h.name.toLowerCase().includes('warden') ? 'heal'
      : h.name.toLowerCase().includes('champion') ? 'lightning'
      : 'rage';
    castEffect(rect.left + rect.width / 2, rect.top - 18, kind);
  };
  heroBox.appendChild(el);
});

// Typewriter advisor bubble
const bub = document.getElementById('bub');
let ti = 0;
(function type() {
  if (RM) { bub.textContent = C.advice; return; }
  bub.textContent = C.advice.slice(0, ti++);
  if (ti <= C.advice.length) setTimeout(type, 20);
})();

// Canvas particles + spell effects
let P = [];
let bolts = [];
function fit() { cv.width = W.clientWidth; cv.height = W.clientHeight; }
fit();
addEventListener('resize', fit);
const sx = () => cv.width / 1100;
const sy = () => cv.height / 590;
const sc = () => Math.max(sx(), sy());

function spawnAmbient() {
  fires.forEach(([x, y, s]) => {
    if (Math.random() < 0.78) {
      P.push({ t: 'f', x: x * sx() + (Math.random() - .5) * 24 * s * sc(), y: y * sy(),
        vx: (Math.random() - .5) * 0.9, vy: -1.3 - Math.random() * 1.7,
        l: 1, d: 0.02 + Math.random() * 0.02, r: (10 + Math.random() * 14) * s * sc() });
    }
    if (Math.random() < 0.34) {
      P.push({ t: 's', x: x * sx(), y: y * sy() - 10,
        vx: 0.35 + Math.random() * 0.65, vy: -0.9 - Math.random(),
        l: 1, d: 0.0065, r: 15 * s * sc() });
    }
    if (Math.random() < 0.25) {
      P.push({ t: 'e', x: x * sx(), y: y * sy(),
        vx: (Math.random() - .35) * 2.1, vy: -2.1 - Math.random() * 2.2,
        l: 1, d: 0.011, r: 2.5 });
    }
  });
}

function shake() {
  let n = 0;
  (function sh() {
    W.style.transform = `translate(${(Math.random() - .5) * 11}px, ${(Math.random() - .5) * 11}px)`;
    if (n++ < 7) setTimeout(sh, 28); else W.style.transform = '';
  })();
}

function castEffect(x, y, kind) {
  document.getElementById('hint').style.display = 'none';
  if (RM) return;
  if (kind.includes('lightning')) {
    bolts.push({ x, y, l: 1 });
    P.push({ t: 'ring', x, y, l: 1, d: 0.04, r: 12, col: '#69e2ff' });
    for (let i = 0; i < 34; i++) {
      const a = Math.random() * 6.28, v = 2 + Math.random() * 7;
      P.push({ t: 'spark', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, l: 1, d: 0.03, r: 4, col: '#7ef0ff' });
    }
    shake();
  } else if (kind.includes('rage')) {
    P.push({ t: 'ring', x, y, l: 1, d: 0.022, r: 22, col: '#c66bff' });
    P.push({ t: 'ring', x, y, l: 1, d: 0.03, r: 8, col: '#f2b8ff' });
    for (let i = 0; i < 38; i++) {
      const a = Math.random() * 6.28, v = 1.5 + Math.random() * 5;
      P.push({ t: 'spark', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 1, l: 1, d: 0.022, r: 5, col: '#c978ff' });
    }
  } else if (kind.includes('freeze')) {
    P.push({ t: 'ring', x, y, l: 1, d: 0.025, r: 16, col: '#9feaff' });
    for (let i = 0; i < 40; i++) {
      const a = Math.random() * 6.28, v = 1.2 + Math.random() * 4.5;
      P.push({ t: 'spark', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, l: 1, d: 0.018, r: 5.5, col: '#bdf2ff' });
    }
  } else if (kind.includes('heal')) {
    P.push({ t: 'ring', x, y, l: 1, d: 0.022, r: 18, col: '#ffe055' });
    for (let i = 0; i < 34; i++) {
      P.push({ t: 'spark', x: x + (Math.random() - .5) * 90, y: y + (Math.random() - .5) * 40,
        vx: (Math.random() - .5) * 1.2, vy: -1.6 - Math.random() * 2.2,
        l: 1, d: 0.02, r: 4.5, col: '#ffe96b' });
    }
  } else {
    P.push({ t: 'ring', x, y, l: 1, d: 0.036, r: 12, col: '#ffe28a' });
    P.push({ t: 'flash', x, y, l: 1, d: 0.14, r: 115 });
    for (let i = 0; i < 48; i++) {
      const a = Math.random() * 6.28, v = 2 + Math.random() * 7.5;
      P.push({ t: i % 3 ? 'f' : 'e', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 2,
        l: 1, d: 0.02 + Math.random() * 0.02, r: 7 + Math.random() * 11, g: 0.14 });
    }
    for (let i = 0; i < 10; i++) {
      P.push({ t: 's', x, y, vx: (Math.random() - .5) * 3.2, vy: -1 - Math.random() * 2, l: 1, d: 0.012, r: 22 });
    }
    shake();
  }
}

cv.addEventListener('click', e => {
  const r = cv.getBoundingClientRect();
  castEffect(e.clientX - r.left, e.clientY - r.top, activeSpell);
});

function frame() {
  g.clearRect(0, 0, cv.width, cv.height);
  if (!RM) spawnAmbient();

  bolts.forEach(b => {
    g.save();
    g.globalAlpha = Math.max(b.l, 0);
    g.strokeStyle = '#9ef3ff';
    g.shadowColor = '#38d2ff';
    g.shadowBlur = 18;
    g.lineWidth = 5;
    g.beginPath();
    let cx = b.x + (Math.random() - .5) * 50, cy = 0;
    g.moveTo(cx, cy);
    for (let s = 1; s <= 6; s++) {
      const ny = (b.y / 6) * s;
      const nx = s === 6 ? b.x : b.x + (Math.random() - .5) * 65;
      g.lineTo(nx, ny);
    }
    g.stroke();
    g.restore();
    b.l -= 0.08;
  });
  bolts = bolts.filter(b => b.l > 0);

  P.forEach(p => {
    p.x += p.vx || 0; p.y += p.vy || 0; p.vy += p.g || 0; p.l -= p.d;
    const a = Math.max(p.l, 0);
    g.globalAlpha = a;
    if (p.t === 'f' || p.t === 'e') {
      const gr = g.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r);
      gr.addColorStop(0, '#fff6a8'); gr.addColorStop(.42, '#ffaa2b'); gr.addColorStop(1, '#ff3b0000');
      g.fillStyle = p.t === 'e' ? '#ffd75e' : gr;
      g.beginPath(); g.arc(p.x, p.y, p.t === 'e' ? 2.5 : p.r * a + 2, 0, 6.28); g.fill();
    } else if (p.t === 's') {
      g.fillStyle = '#2d262b'; g.globalAlpha = a * 0.45;
      g.beginPath(); g.arc(p.x, p.y, p.r * (2 - a), 0, 6.28); g.fill();
    } else if (p.t === 'ring') {
      p.r += 13; g.strokeStyle = p.col || '#ffe28a'; g.lineWidth = 8 * a;
      g.beginPath(); g.arc(p.x, p.y, p.r, 0, 6.28); g.stroke();
    } else if (p.t === 'flash') {
      g.fillStyle = '#fff3b0'; g.beginPath(); g.arc(p.x, p.y, p.r, 0, 6.28); g.fill();
    } else if (p.t === 'spark') {
      g.fillStyle = p.col || '#fff'; g.shadowColor = p.col || '#fff'; g.shadowBlur = 10;
      g.beginPath(); g.arc(p.x, p.y, p.r * a + 1, 0, 6.28); g.fill(); g.shadowBlur = 0;
    }
  });
  g.globalAlpha = 1;
  P = P.filter(p => p.l > 0 && P.length < 950);
  requestAnimationFrame(frame);
}
if (RM) document.getElementById('hint').style.display = 'none';
frame();
</script>
"""
