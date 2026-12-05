"""Upgrade & Economy Agent: a deterministic, war-aware upgrade scheduler.

``plan_upgrades`` proposes what to start now. ``verify_schedule`` re-checks the
proposal independently, as the Chief Reviewer's gate before the player sees it.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

PRIORITY = {"high": 0, "medium": 1, "low": 2}
SOON = timedelta(hours=3)


def _time(value: Any) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.astimezone()


def _blocks_war(start: datetime, hours: float, wars: list[dict[str, Any]]) -> str | None:
    """Return the name of a war that a hero upgrade started now would overlap."""
    done = start + timedelta(hours=hours)
    for war in wars:
        begins, ends = _time(war.get("start_at")), _time(war.get("end_at"))
        if begins and ends and start < ends and done > begins:
            return str(war.get("name", "war"))
    return None


def _alerts(state: dict[str, Any], now: datetime) -> list[str]:
    alerts = []
    builders = state.get("builders") or {}
    if builders.get("available", 0):
        alerts.append(f"{builders['available']} builder(s) are idle.")
    for job in builders.get("active_upgrades") or []:
        done = _time(job.get("completion_at"))
        if done and now < done <= now + SOON:
            alerts.append(f"{job.get('name', 'A builder')} finishes within 3 hours.")
    lab = state.get("laboratory") or {}
    lab_done = _time(lab.get("completion_at"))
    if lab.get("available") or (lab_done and lab_done <= now):
        alerts.append("The Laboratory is idle.")
    capacity = state.get("storage_capacity") or {}
    for name, amount in (state.get("resources") or {}).items():
        if capacity.get(name) and amount >= 0.9 * capacity[name]:
            alerts.append(f"{name.replace('_', ' ').title()} storage is at least 90% full.")
    return alerts


def plan_upgrades(state: dict[str, Any], now: datetime) -> dict[str, Any]:
    """Choose affordable upgrades for free slots, highest priority first."""
    builders = int((state.get("builders") or {}).get("available", 0))
    lab = state.get("laboratory") or {}
    lab_done = _time(lab.get("completion_at"))
    lab_free = bool(lab.get("available") or (lab_done and lab_done <= now))
    funds = dict(state.get("resources") or {})
    wars = state.get("wars") or []
    start, deferred = [], []

    candidates = sorted(
        state.get("pending_upgrades") or [],
        key=lambda u: PRIORITY.get(str(u.get("priority", "")).lower(), 3),
    )
    for item in candidates:
        kind, resource, cost = item.get("kind"), item.get("resource"), item.get("cost", 0)
        war = _blocks_war(now, item.get("duration_hours", 0), wars) if kind == "hero" else None
        if war:
            reason = f"would keep the hero unavailable during {war}"
        elif kind == "laboratory" and not lab_free:
            reason = "Laboratory is busy"
        elif kind != "laboratory" and builders < 1:
            reason = "no free builder"
        elif cost > funds.get(resource, 0):
            reason = f"not enough {str(resource).replace('_', ' ')}"
        else:
            funds[resource] -= cost
            if kind == "laboratory":
                lab_free = False
            else:
                builders -= 1
            start.append(item)
            continue
        deferred.append({"name": item.get("name", "Unnamed"), "reason": reason})

    return {"start": start, "deferred": deferred, "alerts": _alerts(state, now)}


def verify_schedule(
    state: dict[str, Any], schedule: dict[str, Any], now: datetime,
) -> list[str]:
    """Return every rule the proposed schedule breaks (empty means it passed)."""
    problems = []
    start = schedule.get("start", [])
    uses_builder = sum(u.get("kind") != "laboratory" for u in start)
    if uses_builder > (state.get("builders") or {}).get("available", 0):
        problems.append("More upgrades than free builders.")
    if sum(u.get("kind") == "laboratory" for u in start) > 1:
        problems.append("More than one Laboratory research.")
    spent: dict[str, float] = {}
    for item in start:
        resource = item.get("resource")
        spent[resource] = spent.get(resource, 0) + item.get("cost", 0)
        if item.get("kind") == "hero" and _blocks_war(
            now, item.get("duration_hours", 0), state.get("wars") or []
        ):
            problems.append(f"{item.get('name')} overlaps a war.")
    for resource, total in spent.items():
        if total > (state.get("resources") or {}).get(resource, 0):
            problems.append(f"Overspends {resource}.")
    return problems
