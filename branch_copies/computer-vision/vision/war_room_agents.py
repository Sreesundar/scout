import json
import os
import time
import urllib.request
from pathlib import Path
from typing import Literal, Type, TypeVar

import cv2
import numpy as np
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODELS = [
    "gemini-3.5-flash-lite",
]

GITHUB_REPO_API = "https://api.github.com/repos/Sreesundar/clash-of-clans-data/git/trees/HEAD?recursive=1"
GITHUB_RAW_BASE = "https://raw.githubusercontent.com/Sreesundar/clash-of-clans-data/HEAD/"

FALLBACK_CATALOG = {
    "town_halls": ["Town Hall"],
    "defenses": [
        "Cannon", "Archer Tower", "Mortar", "Air Defense", "Wizard Tower",
        "Air Sweeper", "Hidden Tesla", "Bomb Tower", "X-Bow", "Inferno Tower",
        "Eagle Artillery", "Scattershot", "Spell Tower", "Monolith",
        "Ricochet Cannon", "Multi-Archer Tower", "Firespitter", "Builder Hut"
    ],
    "resources": [
        "Gold Mine", "Elixir Collector", "Dark Elixir Drill",
        "Gold Storage", "Elixir Storage", "Dark Elixir Storage"
    ],
    "army": [
        "Army Camp", "Barracks", "Dark Barracks", "Spell Factory",
        "Dark Spell Factory", "Laboratory", "Clan Castle", "Siege Workshop",
        "Pet House", "Hero Hall", "Blacksmith"
    ],
    "heroes": [
        "Barbarian King", "Archer Queen", "Grand Warden", "Royal Champion", "Minion Prince"
    ],
    "traps": [
        "Bomb", "Spring Trap", "Giant Bomb", "Air Bomb", "Seeking Air Mine", "Skeleton Trap", "Giga Bomb"
    ],
    "walls_and_obstacles": [
        "Wall", "Seasonal Tree / Christmas Tree", "Gem Box / Trunk / Bush / Rock"
    ],
}

_CACHED_REMOTE_CATALOG: dict | None = None


def _http_get_json(url: str, timeout: float = 4.0) -> dict | list | None:
    headers = {"User-Agent": "SCOUT-VisionMapper/1.0"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _collect_strings(obj, out: list[str], depth: int = 0) -> None:
    if depth > 5 or len(out) > 400:
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str) and len(k) < 60 and not k.startswith("_"):
                out.append(k)
            _collect_strings(v, out, depth + 1)
    elif isinstance(obj, list):
        for item in obj[:120]:
            _collect_strings(item, out, depth + 1)
    elif isinstance(obj, str) and 2 <= len(obj) <= 50:
        out.append(obj)


def load_coc_repo_catalog() -> dict:
    global _CACHED_REMOTE_CATALOG
    if _CACHED_REMOTE_CATALOG is not None:
        return _CACHED_REMOTE_CATALOG

    catalog = {k: list(v) for k, v in FALLBACK_CATALOG.items()}
    loaded_names: list[str] = []
    source_used = "built-in-reference"

    try:
        tree_payload = _http_get_json(GITHUB_REPO_API, timeout=4.0)
        if isinstance(tree_payload, dict) and isinstance(tree_payload.get("tree"), list):
            json_paths = [
                item["path"]
                for item in tree_payload["tree"]
                if isinstance(item, dict)
                and item.get("type") == "blob"
                and str(item.get("path", "")).endswith(".json")
            ][:15]
            for rel_path in json_paths:
                try:
                    raw_data = _http_get_json(GITHUB_RAW_BASE + rel_path, timeout=4.0)
                    _collect_strings(raw_data, loaded_names)
                except Exception:
                    continue
            if loaded_names:
                source_used = "github:Sreesundar/clash-of-clans-data"
    except Exception:
        pass

    known_all = set(
        catalog["town_halls"] + catalog["defenses"] + catalog["resources"] + catalog["army"] + catalog["heroes"]
    )
    matched_extra: list[str] = []
    for raw in loaded_names:
        clean = raw.replace("_", " ").strip()
        if any(k.lower() in clean.lower() or clean.lower() in k.lower() for k in known_all):
            if clean not in matched_extra and len(matched_extra) < 60:
                matched_extra.append(clean)

    catalog["repo_matched_entities"] = matched_extra
    catalog["catalog_source"] = source_used
    _CACHED_REMOTE_CATALOG = catalog
    return catalog


class ThreatBuilding(BaseModel):
    id: str = Field(...)
    type: str = Field(...)
    mode: str = Field(default="Standard")
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    radius: float = Field(..., ge=0.01, le=2.0)


class VillageElement(BaseModel):
    id: str = Field(...)
    category: Literal[
        "Town Hall", "Defense", "Resource", "Army", "Trap", "Hero", "Wall", "Obstacle", "HUD/UI", "Other"
    ]
    name: str = Field(...)
    level_or_detail: str = Field(default="Visible")
    count_estimate: int = Field(default=1, ge=1)
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    radius: float = Field(..., ge=0.01, le=2.0)


class ScoutReport(BaseModel):
    town_hall_level: int = Field(...)
    base_archetype: str = Field(...)
    threats: list[ThreatBuilding] = Field(default_factory=list)
    scout_summary: str = Field(...)


class VillageStateSummary(BaseModel):
    upgrade_readiness_notes: list[str] = Field(default_factory=list)
    wall_and_defense_tier_note: str = Field(...)
    visible_hud_or_timers: list[str] = Field(default_factory=list)


class _VisionAnalysisPayload(BaseModel):
    view_mode: Literal["own_village", "opponent_village"]
    scout: ScoutReport
    village_elements: list[VillageElement] = Field(default_factory=list)
    village_state: VillageStateSummary


class VillageVisionOutput(BaseModel):
    view_mode: Literal["own_village", "opponent_village"]
    catalog_source: str
    total_mapped_elements: int = Field(..., ge=0)
    village_elements: list[VillageElement] = Field(default_factory=list)
    scout: ScoutReport
    village_state: VillageStateSummary


def _get_client() -> genai.Client:
    api_key = (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )
    if api_key:
        return genai.Client(api_key=api_key)
    return genai.Client()


def _image_to_jpeg_part_from_bytes(raw_bytes: bytes) -> types.Part:
    arr = cv2.imdecode(np.frombuffer(raw_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if arr is None:
        return types.Part.from_bytes(data=raw_bytes, mime_type="image/jpeg")
    h, w = arr.shape[:2]
    if max(h, w) > 1280:
        scale = 1280.0 / float(max(h, w))
        arr = cv2.resize(arr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
    ok, encoded = cv2.imencode(".jpg", arr, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    if not ok:
        return types.Part.from_bytes(data=raw_bytes, mime_type="image/jpeg")
    return types.Part.from_bytes(data=encoded.tobytes(), mime_type="image/jpeg")


def _build_config(system_instruction: str, response_schema: Type[T], model_name: str) -> types.GenerateContentConfig:
    kwargs = {
        "system_instruction": system_instruction,
        "response_mime_type": "application/json",
        "response_schema": response_schema,
    }
    if model_name.startswith("gemini-3"):
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=types.ThinkingLevel.MEDIUM)
    return types.GenerateContentConfig(**kwargs)


def _discover_available_models(client: genai.Client) -> list[str]:
    preferred = ["gemini-3.5-flash-lite"]
    found: list[str] = []
    try:
        for m in client.models.list():
            name = (getattr(m, "name", "") or "").replace("models/", "").strip()
            if not name:
                continue
            actions = getattr(m, "supported_actions", None) or []
            if actions and "generateContent" not in actions:
                continue
            if "flash" in name or "gemini" in name:
                if name not in found:
                    found.append(name)
    except Exception:
        pass
    ordered = [x for x in found if "3.5-flash-lite" in x or "flash-lite" in x or "flash" in x]
    for item in ordered[:4]:
        if item not in preferred:
            preferred.append(item)
    return preferred


def _generate_thorough(
    client: genai.Client,
    contents: list,
    system_instruction: str,
    response_schema: Type[T],
    agent_label: str,
    models: list[str] | None = None,
    rounds: int = 4,
) -> T:
    base_pool = [m.strip() for m in (models or DEFAULT_MODELS) if m and m.strip()] or list(DEFAULT_MODELS)
    discovered = _discover_available_models(client)
    model_pool: list[str] = []
    for m in base_pool + discovered:
        if m not in model_pool:
            model_pool.append(m)

    errors: list[str] = []
    last_exc: Exception | None = None
    backoffs = [2.0, 4.0, 6.0, 8.0]

    for round_idx in range(rounds):
        for model_name in model_pool:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=_build_config(system_instruction, response_schema, model_name),
                )
                if resp.text:
                    return response_schema.model_validate_json(resp.text)
                if getattr(resp, "parsed", None) is not None:
                    return response_schema.model_validate(resp.parsed)
                raise ValueError("Empty response from model")
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                if "404" in msg and model_name in model_pool and len(model_pool) > 1:
                    model_pool.remove(model_name)
                errors.append(f"{model_name} (try {round_idx + 1}): {type(exc).__name__}: {exc}")
        if round_idx < len(backoffs):
            time.sleep(backoffs[round_idx])

    detail = " | ".join(errors[-3:]) if errors else "unknown error"
    raise RuntimeError(f"{agent_label} failed across models -> {detail}") from last_exc


def run_battle_war_room_bytes(image_bytes: bytes) -> dict:
    client = _get_client()
    image_part = _image_to_jpeg_part_from_bytes(image_bytes)
    catalog = load_coc_repo_catalog()

    catalog_summary = json.dumps(
        {
            "town_halls": catalog["town_halls"],
            "defenses": catalog["defenses"],
            "resources": catalog["resources"],
            "army": catalog["army"],
            "heroes": catalog["heroes"],
            "traps": catalog["traps"],
            "walls_and_obstacles": catalog["walls_and_obstacles"],
        }
    )

    core_payload = _generate_thorough(
        client=client,
        contents=[
            image_part,
            (
                f"Reference catalog: {catalog_summary}\n"
                "Pass 1 - Full core, defenses, and HUD inspection: "
                "Return view_mode ('own_village' or 'opponent_village'), scout report (town_hall_level, base_archetype, "
                "every visible defensive threat with exact catalog type, mode, x, y, radius, scout_summary), "
                "village_elements (Town Hall, every individual visible Defense, Clan Castle, and visible HUD/UI items), "
                "and village_state. Set (x, y) directly on the center of each visible item and keep radius tight (0.015..0.05) around the item itself."
            ),
        ],
        system_instruction="Locate every visible Town Hall, defense, Clan Castle, and HUD element accurately on its exact center (x, y) with tight radius.",
        response_schema=_VisionAnalysisPayload,
        agent_label="Scout Core & Defenses",
    )

    class _PerimeterPayload(BaseModel):
        extra_elements: list[VillageElement] = Field(default_factory=list)

    perim_payload = _generate_thorough(
        client=client,
        contents=[
            image_part,
            (
                f"Reference catalog: {catalog_summary}\n"
                f"Detected TH level: {core_payload.scout.town_hall_level}\n"
                "Pass 2 - Exhaustive sweep of EVERY remaining element across the entire screenshot (top, bottom, left, right, corners, outer grass): "
                "List EVERY visible Resource building (each Gold Mine, Elixir Collector, Gold Storage, Elixir Storage, Dark Elixir drill/storage), "
                "Army structure (Army Camps, Barracks, Dark Barracks, Spell Factory, Laboratory, Pet House, Hero Hall, Blacksmith), "
                "Heroes/Altars, Wall segments/clusters across different sides (realistic local count_estimate), Traps if visible, "
                "Obstacles (trees, trunks, bushes, stones, gems), and any remaining HUD/UI elements. "
                "Place (x, y) directly inside each element/cluster and keep radius tight (0.015..0.06)."
            ),
        ],
        system_instruction="Exhaustively map every remaining visible resource, army structure, hero, wall segment, trap, obstacle, and HUD element with center coordinates (x, y) inside each item.",
        response_schema=_PerimeterPayload,
        agent_label="Village Perimeter & Resources Mapper",
    )

    merged: list[VillageElement] = []
    seen_ids: set[str] = set()

    for idx_el, el in enumerate(list(core_payload.village_elements) + list(perim_payload.extra_elements), start=1):
        el.x = max(0.02, min(0.98, float(el.x)))
        el.y = max(0.02, min(0.98, float(el.y)))
        el.radius = max(0.012, min(0.08, float(el.radius)))
        clean_id = (el.id or f"el_{idx_el}").strip()
        if clean_id in seen_ids:
            clean_id = f"{clean_id}_{idx_el}"
        seen_ids.add(clean_id)
        el.id = clean_id
        merged.append(el)

    result = VillageVisionOutput(
        view_mode=core_payload.view_mode,
        catalog_source=catalog["catalog_source"],
        total_mapped_elements=len(merged),
        village_elements=merged,
        scout=core_payload.scout,
        village_state=core_payload.village_state,
    )
    return result.model_dump()


def run_battle_war_room(image_path: str) -> dict:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    return run_battle_war_room_bytes(path.read_bytes())
