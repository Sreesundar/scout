"""Cached, read-only access to the local village state and game catalogue.

Files are parsed once and re-read only when their modification time changes.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ATTACK_GROUPS = {
    "troops": frozenset({
        "Elixir Troops", "Dark Elixir Troops", "Super Troops",
        "Siege Machines", "Event & Special Troops",
    }),
    "spells": frozenset({"Elixir Spells", "Dark Spells"}),
}


@lru_cache(maxsize=8)
def _parse_json(path: str, modified_ns: int) -> Any:
    """Parse a JSON file; ``modified_ns`` is part of the cache key."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def read_json(path: Path) -> Any:
    """Return parsed JSON. Callers must treat the shared result as read-only."""
    return _parse_json(str(path), path.stat().st_mtime_ns)


def load_codex(path: Path) -> dict[str, Any] | None:
    """Return the game catalogue, or ``None`` if it is missing or malformed."""
    try:
        value = read_json(path)
    except (OSError, ValueError):
        return None
    if isinstance(value, dict) and isinstance(value.get("items"), list):
        return value
    return None


def attack_catalog(codex: dict[str, Any] | None, dataset: str) -> list[dict[str, Any]]:
    """Return Home Village troops or spells, sorted by group and name."""
    if not codex:
        return []
    villages = {"home"} if dataset == "troops" else {"home", "", None}
    entries = [
        item for item in codex["items"]
        if item.get("dataset") == dataset
        and item.get("village") in villages
        and item.get("group") in ATTACK_GROUPS.get(dataset, ())
        and item.get("name")
    ]
    return sorted(entries, key=lambda i: (i["group"], i["name"].casefold()))
