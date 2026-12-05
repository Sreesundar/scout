from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from agents.battle_tactician import BattleTactician
from agents.chief_reviewer import ChiefReviewer
from agents.critic import Critic
from agents.upgrade_economy import plan_upgrades, verify_schedule
from app import annotate_scout_base, data_origin, remaining
from orchestration.engine import ScoutOrchestrator
from schemas.player_army import PlayerArmy
from scout_core.security import escape_markdown


def test_player_army_and_orchestrator_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    army = PlayerArmy.model_validate(
        {
            "town_hall_level": 12,
            "units": [{"name": "Electro Dragon", "level": 4, "quantity": 6, "source": "manual"}],
            "spells": [{"name": "Lightning Spell", "level": 8, "quantity": 5, "source": "manual"}],
            "total_capacity": None,
            "available_spell_capacity": None,
            "verified_by_player": True,
        }
    )
    assert army.town_hall_level == 12

    monkeypatch.setattr(
        BattleTactician,
        "run",
        lambda self, payload: {
            "status": "success",
            "attack_plan": {
                "entry_point": "North-East",
                "army": [{"name": "Electro Dragon", "quantity": 6}],
                "spell_plan": ["Zap air defenses"],
                "funneling": "Clear outer trash buildings",
                "live_callouts": ["Pop Warden ability over Town Hall"],
                "reasoning": "Chain lightning clears clustered defenses.",
                "target_threats": ["T1"],
                "assumptions": ["Confirm Clan Castle contents"],
            },
        },
    )

    orchestrator = ScoutOrchestrator()
    orchestrator.register_agent("battle_tactician", BattleTactician())
    orchestrator.register_agent("critic", Critic())
    orchestrator.register_agent("chief_reviewer", ChiefReviewer())

    scout_report = {
        "town_hall_level": 12,
        "base_archetype": "Anti-2-Star",
        "scout_summary": "Air defenses near core.",
        "threats": [{"id": "T1", "type": "Air Defense", "mode": "Air", "x": 0.5, "y": 0.5, "radius": 0.08}],
    }
    results = orchestrator.run_war_room(scout_report, army.model_dump())
    assert results["battle_tactician"]["status"] == "success"
    assert "chief_reviewer" in results


def test_upgrade_plan_and_chief_reviewer_verification() -> None:
    now = datetime(2026, 12, 5, 9, 0, tzinfo=timezone.utc)
    state = {
        "resources": {"gold": 5_000_000, "elixir": 4_000_000, "dark_elixir": 80_000},
        "builders": {"available": 1, "total": 5, "active_upgrades": []},
        "laboratory": {"available": True, "current_upgrade": None},
        "heroes": [],
        "wars": [
            {
                "name": "War 1",
                "start_at": (now + timedelta(hours=12)).isoformat(),
                "end_at": (now + timedelta(hours=36)).isoformat(),
            }
        ],
        "candidates": [
            {
                "name": "Archer Tower",
                "resource": "gold",
                "cost": 2_000_000,
                "duration_hours": 8,
                "category": "building",
            }
        ],
    }
    schedule = plan_upgrades(state, now)
    assert verify_schedule(state, schedule, now) == []


def test_annotate_scout_base_invalid_bytes_and_helpers() -> None:
    assert annotate_scout_base(b"not-an-image", {"threats": []}) is None
    assert escape_markdown("<script>alert(1)</script>") != "<script>alert(1)</script>"
    label, _ = data_origin({"source": "sample"})
    assert label == "DEMO DATA"
    assert "Timer unavailable" in remaining(None)