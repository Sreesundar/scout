"""S.C.O.U.T. Streamlit dashboard starter.

All displayed village values are demo/player-entered state. The dashboard does
not connect to or control the Clash of Clans client.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).parent
STATE_PATH = ROOT / "data" / "village_state.json"

st.set_page_config(
    page_title="S.C.O.U.T. | War Room",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def load_state() -> dict[str, Any]:
    """Load the local JSON state, with a clear error if it is missing/invalid."""
    if not STATE_PATH.exists():
        st.error(f"Village state file not found: {STATE_PATH}")
        st.stop()
    try:
        with STATE_PATH.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        st.error(f"Could not read village state: {exc}")
        st.stop()
    return data


def format_number(value: int | float | None) -> str:
    return f"{value:,.0f}" if value is not None else "—"


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


state = load_state()
player = state.get("player", {})
resources = state.get("resources", {})
builders = state.get("builders", {})
laboratory = state.get("laboratory", {})
heroes = state.get("heroes", [])
wars = state.get("wars", [])
meta = state.get("meta", {})

# Sidebar navigation
with st.sidebar:
    st.markdown("# 🛡️ S.C.O.U.T.")
    st.caption("Strategic Clash Operations & Upgrade Tactician")
    page = st.radio(
        "WAR ROOM",
        ["Command Dashboard", "Village Intelligence", "Agent Reports"],
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("**System status**")
    st.success("Dashboard online")
    st.info("Local JSON mode · Demo/player-entered data")
    st.caption("Recommendations only. No game-client automation.")

# Header
st.markdown(
    """
    <div style="padding: 0.25rem 0 1rem 0;">
      <div style="font-size:0.78rem;letter-spacing:0.18em;color:#8da4c2;">
        MULTI-AGENT HYBRID AI WAR ROOM
      </div>
      <h1 style="margin:0;color:#f4f7fb;">S.C.O.U.T. <span style="color:#59d6b0;">//</span> COMMAND</h1>
      <div style="color:#95a3b8;">Strategic visibility. Evidence-backed recommendations. Chief stays in control.</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if page == "Command Dashboard":
    st.subheader("Operational overview")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Town Hall", f"TH {player.get('town_hall_level', '—')}")
    with c2:
        st.metric("Builders available", f"{builders.get('available', 0)} / {builders.get('total', 0)}")
    with c3:
        st.metric("Laboratory", "Available" if laboratory.get("available") else "Busy")
    with c4:
        st.metric("Upcoming wars", len(wars))

    left, right = st.columns([1.15, 0.85], gap="large")
    with left:
        st.markdown("### Operating modes")
        st.markdown(
            """
            <div style="background:#172334;border:1px solid #2a3b52;border-radius:12px;padding:1rem;margin-bottom:.7rem;">
              <div style="color:#61d9b4;font-weight:700;letter-spacing:.08em;">01 / BATTLE INTELLIGENCE</div>
              <div style="font-size:1.15rem;font-weight:650;margin:.35rem 0;">Enemy analysis & tactical planning</div>
              <div style="color:#aebdd0;">Base analysis · Threat identification · Attack strategy · Tactical verification</div>
            </div>
            <div style="background:#172334;border:1px solid #2a3b52;border-radius:12px;padding:1rem;">
              <div style="color:#78a9ff;font-weight:700;letter-spacing:.08em;">02 / VILLAGE INTELLIGENCE</div>
              <div style="font-size:1.15rem;font-weight:650;margin:.35rem 0;">Economy & upgrade scheduling</div>
              <div style="color:#aebdd0;">Resource planning · Builders · Laboratory · Heroes · War conflicts</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown("### Agent activity")
        st.markdown("- 🟢 **Dashboard:** Online")
        st.markdown("- 🟡 **Upgrade & Economy:** Rule engine scaffold pending")
        st.markdown("- 🟡 **War Scheduler:** Rule engine scaffold pending")
        st.markdown("- ⚪ **Battle Intelligence:** Owned by CV/orchestration integration")
        st.caption("Agent states are implementation status, not live game telemetry.")

    st.markdown("### Latest recommendations")
    recs = state.get("recommendations", [])
    if recs:
        for item in recs[:5]:
            st.markdown(f"**{item.get('priority', '—')} · {item.get('title', 'Recommendation')}**")
            st.caption(item.get("reason", "No explanation supplied."))
    else:
        st.info("No recommendations available yet.")

elif page == "Village Intelligence":
    st.subheader("Village Intelligence Room")
    st.caption(f"Chief: {player.get('name', 'Unknown')} · Town Hall {player.get('town_hall_level', '—')}")
    st.warning("Demo state: figures below are sample/player-entered values, not verified game data.")

    st.markdown("#### Resource bank")
    r1, r2, r3 = st.columns(3)
    r1.metric("🪙 Gold", format_number(resources.get("gold")))
    r2.metric("💧 Elixir", format_number(resources.get("elixir")))
    r3.metric("🖤 Dark Elixir", format_number(resources.get("dark_elixir")))

    st.markdown("#### Builder status")
    b1, b2 = st.columns(2)
    b1.metric("Available", builders.get("available", 0))
    b2.metric("Total builders", builders.get("total", 0))
    active = builders.get("active_upgrades", [])
    if active:
        st.dataframe(
            [{"Upgrade": x.get("name"), "Expected completion": x.get("completion_at", "Not set")} for x in active],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No active builder upgrades in state.")

    st.markdown("#### Laboratory")
    if laboratory.get("available"):
        st.success("Laboratory available")
    else:
        st.info(f"Busy · {laboratory.get('current_upgrade', 'Upgrade not specified')}")
    st.caption(f"Expected completion: {laboratory.get('completion_at') or 'Not set'}")

    st.markdown("#### Heroes")
    if heroes:
        st.dataframe(
            [{"Hero": h.get("name"), "Level": h.get("level"), "Status": "Upgrading" if h.get("upgrading") else "Available", "Completion": h.get("completion_at") or "—"} for h in heroes],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No hero records added.")

    st.markdown("#### Clan war schedule")
    if wars:
        st.dataframe(
            [{"War": w.get("name"), "Starts": w.get("start_at"), "Ends": w.get("end_at")} for w in wars],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No upcoming wars entered.")

elif page == "Agent Reports":
    st.subheader("Recommendation report")
    st.caption("Read-only starter view. Approval/action workflow will be added after the rule agents are implemented.")
    recs = state.get("recommendations", [])
    if not recs:
        st.info("No recommendations to report.")
    for index, item in enumerate(recs, start=1):
        st.markdown(f"**#{index} · {item.get('title', 'Recommendation')}**")
        st.write(f"Priority: {item.get('priority', 'Unranked')}")
        st.write(item.get("reason", "No evidence/reason supplied."))
        st.caption("Confidence: not assessed · Evidence: demo JSON state")
        st.divider()

st.divider()
st.caption(
    f"State source: {meta.get('source', 'unspecified')} · "
    f"Last updated: {meta.get('updated_at') or 'not recorded'} · "
    "S.C.O.U.T. provides recommendations only; the player makes all in-game decisions."
)
