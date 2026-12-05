import pytest
from conftest import FakeLLM

from agents.battle_tactician import BattleTactician
from agents.chief_reviewer import ChiefReviewer
from agents.critic import Critic, CriticAIReview
from orchestration.engine import ScoutOrchestrator


def run(report, army, plan_llm, critic_llm):
    room = ScoutOrchestrator()
    room.register_agent("battle_tactician", BattleTactician(plan_llm))
    room.register_agent("critic", Critic(critic_llm))
    room.register_agent("chief_reviewer", ChiefReviewer())
    return room.run_war_room(report.model_dump(), army.model_dump())


def clean_review():
    return FakeLLM(CriticAIReview(summary="ok", findings=[]))


def test_valid_plan_still_requires_human(report, army, plan):
    result = run(report, army, FakeLLM(plan), clean_review())
    final = result["chief_reviewer"]
    assert final["decision"] == "ready_for_human_review"
    assert final["human_confirmation_required"] is True


@pytest.mark.parametrize("change", [
    {"army": [{"name": "Golem", "quantity": 1}]},
    {"army": [{"name": "Dragon", "quantity": 99}]},
    {"target_threats": ["t9"]},
])
def test_invented_data_is_rejected(report, army, plan, change):
    bad = type(plan)(**{**plan.model_dump(), **change})
    result = run(report, army, FakeLLM(bad), clean_review())
    assert result["chief_reviewer"]["decision"] == "rejected"
    assert result["critic"]["status"] == "not_run"


def test_service_errors_do_not_leak(report, army):
    result = run(report, army, FakeLLM(error=RuntimeError("secret-token")), clean_review())
    assert "secret-token" not in str(result)


def test_critic_outage_needs_review(report, army, plan):
    result = run(report, army, FakeLLM(plan), FakeLLM(error=RuntimeError("down")))
    assert result["chief_reviewer"]["decision"] == "needs_review"


def test_duplicate_entries_are_summed(report, army, plan):
    doubled = type(plan)(**{**plan.model_dump(), "army": [{"name": "Dragon", "quantity": 5}] * 2})
    result = Critic(clean_review()).review_plan(report, doubled, army)
    assert result["status"] == "rejected"


def test_duplicate_agent_registration_fails():
    room = ScoutOrchestrator()
    room.register_agent("a", object())
    with pytest.raises(ValueError):
        room.register_agent("a", object())
    with pytest.raises(KeyError):
        room.get_agent("missing")
