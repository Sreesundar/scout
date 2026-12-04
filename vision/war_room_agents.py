import os
import time
from pathlib import Path
from typing import Type, TypeVar

import cv2
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.5-flash-lite",
]


class ThreatBuilding(BaseModel):
    id: str = Field(..., description="Short identifier like t1, t2")
    type: str = Field(..., description="Defense or key building name")
    mode: str = Field(default="Standard", description="Mode if applicable, else Standard")
    x: float = Field(..., ge=0.0, le=1.0, description="Normalized x coordinate (0.0 to 1.0)")
    y: float = Field(..., ge=0.0, le=1.0, description="Normalized y coordinate (0.0 to 1.0)")
    radius: float = Field(..., ge=0.01, le=2.0, description="Normalized radius")


class ScoutReport(BaseModel):
    town_hall_level: int = Field(..., description="Detected Town Hall level")
    base_archetype: str = Field(..., description="Base layout archetype")
    threats: list[ThreatBuilding] = Field(default_factory=list)
    scout_summary: str = Field(..., description="Concise base summary")


class EntryArrow(BaseModel):
    label: str = Field(..., description="Push or funnel label")
    start_x: float = Field(..., ge=0.0, le=1.0)
    start_y: float = Field(..., ge=0.0, le=1.0)
    end_x: float = Field(..., ge=0.0, le=1.0)
    end_y: float = Field(..., ge=0.0, le=1.0)


class SpellZone(BaseModel):
    spell: str = Field(..., description="Spell name such as Rage, Heal, Freeze, Jump, Poison, Invisibility, Overgrowth")
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    radius: float = Field(..., ge=0.01, le=2.0)


class TacticianPlan(BaseModel):
    army_composition: str = Field(..., description="Recommended army composition")
    entry_arrows: list[EntryArrow] = Field(default_factory=list)
    spell_zones: list[SpellZone] = Field(default_factory=list)
    step_by_step_callouts: list[str] = Field(default_factory=list)


class CriticReview(BaseModel):
    approved: bool = Field(...)
    trap_warnings: list[str] = Field(default_factory=list)
    pathing_fixes: list[str] = Field(default_factory=list)
    final_verdict: str = Field(...)


class WarRoomResult(BaseModel):
    scout: ScoutReport
    tactician: TacticianPlan
    critic: CriticReview


def _get_client() -> genai.Client:
    api_key = (
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )
    if api_key:
        return genai.Client(api_key=api_key)
    return genai.Client()


def _image_to_jpeg_part(image_path: str) -> types.Part:
    path = Path(image_path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    img = cv2.imread(str(path))
    if img is None:
        raw_bytes = path.read_bytes()
        return types.Part.from_bytes(data=raw_bytes, mime_type="image/jpeg")
    ok, encoded = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise RuntimeError(f"Failed to encode image: {image_path}")
    return types.Part.from_bytes(data=encoded.tobytes(), mime_type="image/jpeg")


def _is_overload_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    if code in (429, 500, 502, 503, 504):
        return True
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "503",
            "429",
            "unavailable",
            "high demand",
            "resource_exhausted",
            "overloaded",
            "temporarily",
        )
    )


def _generate_with_fallback(
    client: genai.Client,
    contents: list,
    system_instruction: str,
    response_schema: Type[T],
    agent_label: str,
    models: list[str] | None = None,
    rounds: int = 4,
) -> T:
    model_pool = [m.strip() for m in (models or DEFAULT_MODELS) if m and m.strip()]
    if not model_pool:
        model_pool = list(DEFAULT_MODELS)

    last_exc: Exception | None = None
    start_offset = abs(hash(agent_label)) % len(model_pool)
    backoffs = [1.5, 3.0, 5.0, 7.0]

    for round_idx in range(rounds):
        for step in range(len(model_pool)):
            model_name = model_pool[(start_offset + round_idx + step) % len(model_pool)]
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=0.0,
                        seed=42,
                    ),
                )
                if resp.text:
                    return response_schema.model_validate_json(resp.text)
                if getattr(resp, "parsed", None) is not None:
                    return response_schema.model_validate(resp.parsed)
                raise ValueError("Empty response from model")
            except Exception as exc:
                last_exc = exc
                time.sleep(0.6)
                continue

        if round_idx < len(backoffs):
            time.sleep(backoffs[round_idx])

    if last_exc is not None and _is_overload_error(last_exc):
        raise RuntimeError(f"{agent_label} is temporarily busy due to high demand. Please try again.")

    raise RuntimeError(f"{agent_label} could not complete the request. Please try again.")


def run_battle_war_room(image_path: str) -> dict:
    client = _get_client()
    image_part = _image_to_jpeg_part(image_path)

    scout_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            "Analyze this Clash of Clans village/base screenshot and return normalized coordinates (0.0 to 1.0) for key defenses/buildings.",
        ],
        system_instruction=(
            "You are Scout, a Clash of Clans base vision analyst. "
            "Be deterministic and consistent across runs. "
            "Identify Town Hall level, base archetype, and key defenses/buildings with normalized x, y, radius."
        ),
        response_schema=ScoutReport,
        agent_label="Scout Agent",
    )

    tactician_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            f"Scout report JSON:\n{scout_data.model_dump_json(indent=2)}\nCreate an attack plan with entry_arrows, spell_zones, and step_by_step_callouts.",
        ],
        system_instruction=(
            "You are Battle Tactician for Clash of Clans. "
            "Be deterministic and consistent across runs. "
            "Provide a practical army composition, normalized entry_arrows, spell_zones (radius <= 0.35), and clear step-by-step callouts."
        ),
        response_schema=TacticianPlan,
        agent_label="Battle Tactician Agent",
    )

    critic_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            (
                f"Scout report:\n{scout_data.model_dump_json(indent=2)}\n"
                f"Proposed plan:\n{tactician_data.model_dump_json(indent=2)}\n"
                "Critique trap risks, pathing issues, and give an approval verdict."
            ),
        ],
        system_instruction=(
            "You are Critic for Clash of Clans war planning. "
            "Be deterministic and consistent across runs. "
            "Evaluate trap risks, troop pathing/funneling flaws, and return approved, trap_warnings, pathing_fixes, and final_verdict."
        ),
        response_schema=CriticReview,
        agent_label="Critic Agent",
    )

    result = WarRoomResult(
        scout=scout_data,
        tactician=tactician_data,
        critic=critic_data,
    )
    return result.model_dump()
