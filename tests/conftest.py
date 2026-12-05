"""Shared fixtures. No test contacts a real model or the network."""
import pytest

from schemas.attack_plan import AttackPlan
from schemas.player_army import PlayerArmy
from schemas.scout_report import ScoutReport


class FakeLLM:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.last_model = result, error, None

    def generate_structured(self, **kwargs):
        self.kwargs = kwargs
        if self.error:
            raise self.error
        self.last_model = "fake-model"
        return self.result


@pytest.fixture
def report():
    return ScoutReport(
        town_hall_level=12, base_archetype="box", scout_summary="one threat",
        threats=[{"id": "t1", "type": "Inferno Tower", "x": 0.5, "y": 0.5, "radius": 0.1}],
    )


@pytest.fixture
def army():
    return PlayerArmy(town_hall_level=12, units=[
        {"name": "Dragon", "level": 5, "quantity": 8, "source": "manual"},
    ])


@pytest.fixture
def plan():
    return AttackPlan(
        army=[{"name": "Dragon", "quantity": 6}], entry_point="south",
        spell_plan=["Rage at core"], target_threats=["t1"], reasoning="Air attack",
    )
