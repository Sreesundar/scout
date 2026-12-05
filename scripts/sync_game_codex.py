from __future__ import annotations

import concurrent.futures
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
ASSET_ROOT = ROOT / "assets"
GAME_ROOT = ASSET_ROOT / "game"
DATA_ROOT = GAME_ROOT / "data"
CATALOG_PATH = ASSET_ROOT / "game_codex.json"

ASSET_BASE = "https://assets.clashk.ing/"
RAW_BASE = "https://raw.githubusercontent.com/ClashKingInc/ClashKingAssets/main/"
USER_AGENT = "SCOUT-Student-Fan-Project/1.0"

DATASETS = (
    "troops",
    "spells",
    "heroes",
    "pets",
    "equipment",
    "traps",
    "buildings",
    "guardians",
    "helpers",
    "magic_items",
    "magic_snacks",
    "resources",
)

SUPER_TROOPS = {
    "Super Barbarian", "Super Archer", "Super Wall Breaker", "Super Giant",
    "Sneaky Goblin", "Rocket Balloon", "Inferno Dragon", "Super Minion",
    "Super Valkyrie", "Super Witch", "Ice Hound", "Super Bowler",
    "Super Dragon", "Super Miner", "Super Hog Rider", "Super Wizard",
    "Super Yeti",
}

# Supplied reference list: these are separated from the standard roster so
# seasonal/special entries do not get mistaken for normal Barracks units.
EVENT_OR_SPECIAL_TROOPS = {
    "Ice Wizard", "Battle Ram", "Pumpkin Barbarian", "Giant Skeleton",
    "El Primo", "Party Wizard", "Royal Ghost", "Ram Rider", "Barcher",
    "Hog Wizard", "Lavaloon", "Witch Golem", "C.O.O.K.I.E",
    "Firecracker", "Azure Dragon", "Broom Witch", "M.E.C.H.A",
    "Barbarian Kicker", "Giant Thrower", "Ice Minion",
}

# Clan Capital art is supplied as separately named PNGs by the community asset
# mirror. These remain reference-codex entries, not player-owned data.
CAPITAL_TROOPS = [
    ("Super Barbarian", "Icon_CC_Troop_Super_Barbarian.png"),
    ("Sneaky Archers", "Icon_CC_Troop_Sneaky_Archers.png"),
    ("Super Giant", "Icon_CC_Troop_Super_Giant.png"),
    ("Battle Ram", "Icon_CC_Troop_Battle_Ram.png"),
    ("Minion Horde", "Icon_CC_Troop_Minions.png"),
    ("Super Wizard", "Icon_CC_Troop_Super_Wizard.png"),
    ("Rocket Balloons", "Icon_CC_Troop_Rocket_Balloons.png"),
    ("Skeleton Barrels", "Icon_CC_Troop_Skeleton_Barrels.png"),
    ("Flying Fortress", "Icon_CC_Mega_Troop_Flying_Fortress.png"),
    ("Raid Cart", "Icon_CC_Troop_Raid_Cart.png"),
    ("Super P.E.K.K.A", "Icon_CC_Troop_Super_P.E.K.K.A.png"),
    ("Hog Raiders", "Icon_CC_Troop_Hog_Raiders.png"),
    ("Super Dragon", "Icon_CC_Troop_Super_Dragon.png"),
    ("Mountain Golem", "Icon_CC_Mega_Troop_Mountain_Golem.png"),
    ("Inferno Dragon", "Icon_CC_Troop_Inferno_Dragon.png"),
    ("Super Miner", "Icon_CC_Troop_Super_Miner.png"),
    ("Mega Sparky", "Icon_CC_Mega_Troop_Mega_Sparky.png"),
]

CAPITAL_SPELLS = [
    ("Endless Haste", "Icon_CC_Spell_Endless_Haste.png"),
    ("Frost", "Icon_CC_Spell_Frost.png"),
    ("Graveyard", "Icon_CC_Spell_Graveyard.png"),
    ("Heal", "Icon_CC_Spell_Heal.png"),
    ("Jump", "Icon_CC_Spell_Jump.png"),
    ("Lightning", "Icon_CC_Spell_Lightning.png"),
    ("Rage", "Icon_CC_Spell_Rage.png"),
]

CRAFTED_DEFENSES = [
    "Air Bombs", "Bomb Hive", "Cake-A-Pult", "Crusher Mortar",
    "Flame Spinner", "Hero Bell", "Hero Hunter", "Hook Tower",
    "Hot Candle", "Lava Launcher", "Light Beam", "Roaster",
]

BUILDING_ALIASES = {
    "B.O.B's Hut": "bob's_hut",
    "B.O.B’s Hut": "bob's_hut",
    "B.O.T.O’s Shack": "botos_shack",
    "B.O.T.O's Shack": "botos_shack",
    "O.T.T.O's Outpost": "otto's_outpost",
    "O.T.T.O’s Outpost": "otto's_outpost",
    "P.E.K.K.A": "pekka",
    "Super P.E.K.K.A": "super_pekka",
    "M.E.C.H.A": "mecha",
    "C.O.O.K.I.E": "cookie",
    "K.A.N.E": "kane",
    "L.A.S.S.I": "lassi",
}


def slugify(name: str) -> str:
    if name in BUILDING_ALIASES:
        return BUILDING_ALIASES[name]
    value = name.lower().replace("’", "'").replace(" ", "_")
    value = value.replace(".", "").replace("?", "")
    value = value.replace("&", "and")
    value = value.replace("/", "_")
    return re.sub(r"_+", "_", value).strip("_")


def slug_candidates(name: str) -> list[str]:
    first = slugify(name)
    candidates = [first]
    for alternative in (
        first.replace("'", ""),
        first.replace("'", "_"),
        re.sub(r"[^a-z0-9_-]", "", first),
    ):
        if alternative and alternative not in candidates:
            candidates.append(alternative)
    return candidates


def request_bytes(url: str, timeout: int = 25) -> bytes | None:
    req = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(req, timeout=timeout) as response:
            payload = response.read()
        return payload if payload else None
    except (HTTPError, URLError, TimeoutError, OSError):
        return None


def is_image(payload: bytes) -> bool:
    return (
        payload.startswith(b"\x89PNG\r\n\x1a\n")
        or payload.startswith(b"\xff\xd8\xff")
        or payload[:4] == b"RIFF"
        or payload[:4] == b"avif"
    )


def fetch_json(name: str, force: bool = False) -> list[dict]:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    destination = DATA_ROOT / f"{name}.json"
    if destination.exists() and not force:
        try:
            obj = json.loads(destination.read_text(encoding="utf-8"))
            if isinstance(obj.get("items"), list):
                return obj["items"]
        except (OSError, json.JSONDecodeError):
            pass

    url = f"{RAW_BASE}assets/static_data/{name}.json"
    payload = request_bytes(url)
    if not payload:
        if destination.exists():
            print(f"[cached data] {name}.json (source unavailable)")
            obj = json.loads(destination.read_text(encoding="utf-8"))
            return obj.get("items", [])
        print(f"[missing data] {name}.json")
        return []

    try:
        obj = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"[bad data] {name}.json: {exc}")
        return []
    destination.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    return obj.get("items", [])


def download_first(candidates: list[str], destination: Path, force: bool = False) -> bool:
    if destination.is_file() and destination.stat().st_size > 200 and not force:
        return True
    destination.parent.mkdir(parents=True, exist_ok=True)
    for url in candidates:
        payload = request_bytes(url)
        if payload and len(payload) > 200 and is_image(payload):
            destination.write_bytes(payload)
            return True
    return False


def common_asset_candidates(kind: str, name: str, village: str | None = None) -> list[str]:
    slugs = slug_candidates(name)
    urls: list[str] = []
    for slug in slugs:
        if kind == "troops":
            urls.extend([
                f"{ASSET_BASE}troops/{slug}/portrait.webp",
                f"{ASSET_BASE}troops/{slug}/icon.webp",
            ])
        elif kind == "heroes":
            urls.extend([
                f"{ASSET_BASE}heroes/{slug}/portrait.webp",
                f"{ASSET_BASE}heroes/{slug}/icon.webp",
            ])
        elif kind == "pets":
            urls.extend([
                f"{ASSET_BASE}pets/{slug}/portrait.webp",
                f"{ASSET_BASE}pets/{slug}/icon.webp",
            ])
        elif kind == "buildings":
            village_dir = "builder-base" if village == "builderBase" else "home-village"
            urls.append(f"{ASSET_BASE}buildings/{village_dir}/{slug}/level_1.webp")
        elif kind == "traps":
            village_dir = "builder-base" if village == "builderBase" else "home-village"
            urls.append(f"{ASSET_BASE}traps/{village_dir}/{slug}/level_1.webp")
        elif kind == "equipment":
            urls.append(f"{ASSET_BASE}equipment/{slug}.webp")
        elif kind == "spells":
            urls.append(f"{ASSET_BASE}spells/{slug}.webp")
        elif kind == "guardians":
            urls.append(f"{ASSET_BASE}guardians/{slug}/icon.webp")
        elif kind == "helpers":
            urls.extend([
                f"{ASSET_BASE}helpers/{slug}/portrait.webp",
                f"{ASSET_BASE}helpers/{slug}.webp",
                f"{ASSET_BASE}helpers/{slug}/icon.webp",
            ])
        elif kind == "magic_items":
            urls.append(f"{ASSET_BASE}magic_items/{slug}.webp")
        elif kind == "magic_snacks":
            urls.append(f"{ASSET_BASE}magic_snacks/{slug}.webp")
        elif kind == "resources":
            urls.append(f"{ASSET_BASE}resources/{slug}.webp")
    # Preserve order while removing duplicate candidate URLs.
    return list(dict.fromkeys(urls))


def level_summary(item: dict) -> dict:
    levels = item.get("levels") or []
    if not levels:
        return {}
    last = levels[-1] if isinstance(levels[-1], dict) else {}
    summary = {"max_level_in_source": last.get("level", len(levels))}
    for key in ("dps", "hitpoints", "damage", "upgrade_cost", "upgrade_time", "required_townhall"):
        if key in last:
            summary[key] = last[key]
    return summary


def make_record(
    item: dict,
    *,
    dataset: str,
    section: str,
    group: str,
    image_kind: str | None,
    image_name: str | None = None,
    image_village: str | None = None,
    extra: dict | None = None,
) -> dict:
    name = str(item.get("name", "Unnamed item"))
    record_id = str(item.get("_id", f"{dataset}:{slugify(name)}"))
    image_rel = None
    candidates: list[str] = []
    if image_kind:
        image_name = image_name or name
        candidates = common_asset_candidates(image_kind, image_name, image_village or item.get("village"))
        image_rel = f"game/{image_kind}/{slugify(image_name)}.webp"
    record = {
        "id": record_id,
        "name": name,
        "section": section,
        "group": group,
        "dataset": dataset,
        "description": item.get("info", ""),
        "village": item.get("village", ""),
        "building": item.get("production_building", ""),
        "rarity": item.get("rarity", ""),
        "hero": item.get("hero", ""),
        "levels_count": len(item.get("levels") or []),
        "max_level": level_summary(item).get("max_level_in_source"),
        "latest_stats": level_summary(item),
        "image": image_rel,
        "_image_candidates": candidates,
    }
    if extra:
        record.update(extra)
    return record


def build_catalog(data: dict[str, list[dict]], force: bool = False) -> dict:
    records: list[dict] = []

    # Attack roster: preserve special/event entries as a separate gallery group.
    for item in data.get("troops", []):
        name = str(item.get("name", "Unnamed troop"))
        village = item.get("village")
        building = item.get("production_building")
        if village == "builderBase":
            group, section = "Builder Base Troops", "OTHER BASES"
        elif building == "Workshop":
            group, section = "Siege Machines", "ATTACK"
        elif building == "Squad Barracks":
            group, section = "Army Squads", "ATTACK"
        elif name in SUPER_TROOPS or name.startswith("Super ") or name in {"Sneaky Goblin", "Inferno Dragon", "Rocket Balloon", "Ice Hound"}:
            group, section = "Super Troops", "ATTACK"
        elif name in EVENT_OR_SPECIAL_TROOPS:
            group, section = "Event & Special Troops", "ATTACK"
        elif building == "Dark Barracks":
            group, section = "Dark Elixir Troops", "ATTACK"
        else:
            group, section = "Elixir Troops", "ATTACK"
        records.append(make_record(
            item, dataset="troops", section=section, group=group,
            image_kind="troops", image_village=village,
            extra={"unit_building": building or ""},
        ))

    for item in data.get("heroes", []):
        group = "Builder Base Heroes" if item.get("village") == "builderBase" else "Home Village Heroes"
        section = "OTHER BASES" if item.get("village") == "builderBase" else "ATTACK"
        records.append(make_record(item, dataset="heroes", section=section, group=group, image_kind="heroes"))

    for item in data.get("pets", []):
        records.append(make_record(item, dataset="pets", section="ATTACK", group="Hero Pets", image_kind="pets"))

    for item in data.get("spells", []):
        is_dark = item.get("production_building") == "Dark Spell Factory"
        records.append(make_record(
            item, dataset="spells", section="ATTACK",
            group="Dark Spells" if is_dark else "Elixir Spells",
            image_kind="spells",
        ))

    for item in data.get("equipment", []):
        records.append(make_record(
            item, dataset="equipment", section="ATTACK", group="Hero Equipment",
            image_kind="equipment",
            extra={"rarity": item.get("rarity", "Unknown"), "hero": item.get("hero", "")},
        ))

    for item in data.get("buildings", []):
        name = str(item.get("name", "Building"))
        village = item.get("village")
        building_type = item.get("type", "")
        if building_type == "Defense":
            section = "DEFENSE"
            group = "Builder Base Defenses" if village == "builderBase" else "Home Village Defenses"
        elif building_type == "Wall":
            section = "DEFENSE"
            group = "Builder Base Walls" if village == "builderBase" else "Home Village Walls"
        elif building_type == "Town Hall" or building_type == "BB Builder Hall":
            section = "VILLAGE & ITEMS"
            group = "Town Halls & Builder Halls"
        elif building_type == "Resource":
            section = "VILLAGE & ITEMS"
            group = "Resource Buildings"
        elif building_type == "Army":
            section = "VILLAGE & ITEMS"
            group = "Army & Research Buildings"
        elif building_type in {"Worker", "Worker2", "Helper"}:
            section = "VILLAGE & ITEMS"
            group = "Builders & Support Buildings"
        else:
            section = "VILLAGE & ITEMS"
            group = "Other Buildings"
        records.append(make_record(
            item, dataset="buildings", section=section, group=group,
            image_kind="buildings", image_village=village,
            extra={"building_type": building_type},
        ))

    for item in data.get("traps", []):
        group = "Builder Base Traps" if item.get("village") == "builderBase" else "Home Village Traps"
        section = "OTHER BASES" if item.get("village") == "builderBase" else "DEFENSE"
        records.append(make_record(item, dataset="traps", section=section, group=group, image_kind="traps"))

    for item in data.get("guardians", []):
        records.append(make_record(item, dataset="guardians", section="DEFENSE", group="Defensive Guardians", image_kind="guardians"))

    for item in data.get("helpers", []):
        records.append(make_record(item, dataset="helpers", section="VILLAGE & ITEMS", group="Helpers & Assistants", image_kind="helpers"))

    for item in data.get("magic_items", []):
        records.append(make_record(item, dataset="magic_items", section="VILLAGE & ITEMS", group="Magic Items", image_kind="magic_items"))

    for item in data.get("magic_snacks", []):
        records.append(make_record(item, dataset="magic_snacks", section="VILLAGE & ITEMS", group="Magic Snacks", image_kind="magic_snacks"))

    for item in data.get("resources", []):
        name = str(item.get("name", "Resource"))
        if name.casefold() in {"gold", "elixir", "dark elixir"}:
            image_name = name
        else:
            image_name = name
        records.append(make_record(item, dataset="resources", section="VILLAGE & ITEMS", group="Resource & Ore Icons", image_kind="resources", image_name=image_name))

    # Crafted/seasonal defense designs are kept separate from the standard
    # building list because they have their own source art family.
    for name in CRAFTED_DEFENSES:
        slug = slugify(name)
        records.append({
            "id": f"crafted:{slug}", "name": name, "section": "DEFENSE",
            "group": "Crafted & Seasonal Defenses", "dataset": "crafted_defenses",
            "description": "Crafted/seasonal defense reference image. Verify current availability in-game.",
            "village": "home", "building": "Crafting Station", "rarity": "",
            "hero": "", "levels_count": 0, "max_level": None, "latest_stats": {},
            "image": f"game/crafted_defenses/{slug}.webp",
            "_image_candidates": [f"{ASSET_BASE}buildings/seasonal-defense/{slug}/level_1.webp"],
        })

    # Clan Capital units and spells: icons are PNGs in the source repository's
    # dedicated capital-base image collection.
    for name, filename in CAPITAL_TROOPS:
        rel = f"game/clan_capital/troops/{slugify(name)}.png"
        records.append({
            "id": f"capital-troop:{slugify(name)}", "name": name, "section": "OTHER BASES",
            "group": "Clan Capital Troops", "dataset": "capital_troops",
            "description": "Clan Capital troop reference artwork.", "village": "clanCapital",
            "building": "", "rarity": "", "hero": "", "levels_count": 0,
            "max_level": None, "latest_stats": {}, "image": rel,
            "_image_candidates": [f"{RAW_BASE}assets/capital-base/troop-pics/{filename}"],
        })
    for name, filename in CAPITAL_SPELLS:
        rel = f"game/clan_capital/spells/{slugify(name)}.png"
        records.append({
            "id": f"capital-spell:{slugify(name)}", "name": name, "section": "OTHER BASES",
            "group": "Clan Capital Spells", "dataset": "capital_spells",
            "description": "Clan Capital spell reference artwork.", "village": "clanCapital",
            "building": "", "rarity": "", "hero": "", "levels_count": 0,
            "max_level": None, "latest_stats": {}, "image": rel,
            "_image_candidates": [f"{RAW_BASE}assets/capital-base/spell-pics/{filename}"],
        })

    # Fetch images concurrently; each item records an image only when the
    # expected path really exists. No wrong-icon substitution.
    jobs: dict[str, tuple[Path, list[str]]] = {}
    for item in records:
        rel = item.get("image")
        candidates = item.pop("_image_candidates", [])
        if rel and candidates:
            destination = ASSET_ROOT / rel
            jobs[rel] = (destination, candidates)

    total = len(jobs)
    completed = 0
    successful = 0
    print(f"Preparing {len(records)} codex entries and checking {total} image files...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        futures = {
            pool.submit(download_first, candidates, destination, force): rel
            for rel, (destination, candidates) in jobs.items()
        }
        for future in concurrent.futures.as_completed(futures):
            rel = futures[future]
            completed += 1
            try:
                ok = future.result()
            except Exception as exc:
                print(f"[image error] {rel}: {exc}")
                ok = False
            if ok:
                successful += 1
            else:
                # Null image forces an honest placeholder rather than a broken link.
                for item in records:
                    if item.get("image") == rel:
                        item["image"] = None
            if completed % 25 == 0 or completed == total:
                print(f"Images checked: {completed}/{total}")

    for item in records:
        item["image_available"] = bool(item.get("image") and (ASSET_ROOT / item["image"]).is_file())

    category_counts: dict[str, int] = {}
    group_counts: dict[str, int] = {}
    for item in records:
        category_counts[item["section"]] = category_counts.get(item["section"], 0) + 1
        group_counts[item["group"]] = group_counts.get(item["group"], 0) + 1

    catalog = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_source": "ClashKingAssets static game-data snapshot",
        "asset_source": "ClashKingAssets hosted image library",
        "asset_source_url": "https://github.com/ClashKingInc/ClashKingAssets",
        "fan_policy_url": "https://supercell.com/en/fan-content-policy/",
        "total_items": len(records),
        "images_installed": successful,
        "category_counts": category_counts,
        "group_counts": group_counts,
        "items": records,
    }
    CATALOG_PATH.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print(f"Codex ready: {len(records)} entries")
    print(f"Images installed/cached: {successful}/{total}")
    print(f"Catalog: {CATALOG_PATH}")
    print("Items without a confirmed image are kept with text fallbacks; no substitute art is used.")
    return catalog




# Small, real in-game scenery thumbnails used as local page environments.
# These remain separate from the item codex so the UI can reuse them as room art.
SCENERY_ASSETS = (
    "classic_scenery",
    "war_arena_scenery",
    "dark_ages_scenery",
    "toy_workshop_scenery",
    "crystal_caverns_scenery",
    "space_scenery",
    "champion_scenery",
)


def sync_scenery_assets(force: bool = False) -> tuple[int, int]:
    scenery_root = GAME_ROOT / "sceneries"
    scenery_root.mkdir(parents=True, exist_ok=True)
    installed = 0
    for scenery in SCENERY_ASSETS:
        destination = scenery_root / f"{scenery}.webp"
        url = f"{ASSET_BASE}sceneries/{scenery}/thumbnail.webp"
        if download_first([url], destination, force=force):
            installed += 1
            print(f"[scenery] {scenery}: ready")
        else:
            print(f"[scenery] {scenery}: unavailable (UI uses its fallback)")
    return installed, len(SCENERY_ASSETS)


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Install S.C.O.U.T.'s local Clash of Clans image codex.")
    parser.add_argument("--force", action="store_true", help="Redownload existing local images/data.")
    args = parser.parse_args()

    ASSET_ROOT.mkdir(parents=True, exist_ok=True)
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    data: dict[str, list[dict]] = {}
    for name in DATASETS:
        print(f"[data] {name}.json")
        data[name] = fetch_json(name, force=args.force)

    if not any(data.values()):
        print("No game data could be downloaded. Check your internet connection and rerun.")
        return 1

    build_catalog(data, force=args.force)
    scenery_installed, scenery_total = sync_scenery_assets(force=args.force)
    print(f"Scenery environments installed: {scenery_installed}/{scenery_total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
