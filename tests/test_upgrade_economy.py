from datetime import datetime

from agents.upgrade_economy import plan_upgrades, verify_schedule

NOW = datetime.fromisoformat("2026-12-05T08:00:00+05:30")


def upgrade(name, kind="building", cost=10, hours=24, priority="high"):
    return {"name": name, "kind": kind, "cost": cost, "resource": "gold",
            "duration_hours": hours, "priority": priority}


def state(*pending, builders=2, gold=100):
    return {
        "resources": {"gold": gold},
        "storage_capacity": {"gold": 100},
        "builders": {"available": builders, "active_upgrades": [
            {"name": "Cannon", "completion_at": "2026-12-05T09:00:00+05:30"}]},
        "laboratory": {"available": True},
        "wars": [{"name": "Clan War", "start_at": "2026-12-07T20:00:00+05:30",
                  "end_at": "2026-12-09T20:00:00+05:30"}],
        "pending_upgrades": list(pending),
    }


def names(schedule):
    return [u["name"] for u in schedule["start"]]


def test_hero_not_started_if_it_would_miss_war():
    data = state(upgrade("Queen", "hero", hours=168), upgrade("King", "hero", hours=12))
    plan = plan_upgrades(data, NOW)
    assert names(plan) == ["King"]
    assert "Clan War" in plan["deferred"][0]["reason"]
    assert verify_schedule(data, plan, NOW) == []


def test_respects_builders_funds_and_priority():
    data = state(upgrade("low", priority="low"), upgrade("pricey", cost=500),
                 upgrade("top"), builders=1)
    assert names(plan_upgrades(data, NOW)) == ["top"]


def test_one_lab_research_and_alerts():
    data = state(upgrade("a", "laboratory"), upgrade("b", "laboratory"))
    plan = plan_upgrades(data, NOW)
    assert names(plan) == ["a"]
    text = " ".join(plan["alerts"])
    assert "idle" in text and "within 3 hours" in text and "90%" in text


def test_reviewer_rejects_unsafe_schedule():
    unsafe = {"start": [upgrade("Queen", "hero", cost=500, hours=168),
                        upgrade("x", "laboratory"), upgrade("y", "laboratory")]}
    assert len(verify_schedule(state(builders=0), unsafe, NOW)) == 4
