import json
import time
from pathlib import Path
from typing import List, Literal
import cv2
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import ServerError

load_dotenv(Path(__file__).with_name(".env"))


class ThreatBuilding(BaseModel):
    id: str = Field(description="Short ID like t1, t2")
    type: str = Field(
        description="Defense name e.g. Scattershot, Inferno Tower, Air Defense, Eagle Artillery, Town Hall, Clan Castle"
    )
    mode: str = Field(default="Standard", description="Single, Multi, Ground, Air, or Standard")
    x: float = Field(description="Normalized horizontal coordinate between 0.0 and 1.0")
    y: float = Field(description="Normalized vertical coordinate between 0.0 and 1.0")
    radius: float = Field(description="Normalized danger radius between 0.05 and 0.18")


class ScoutReport(BaseModel):
    town_hall_level: int = Field(description="Estimated Town Hall level")
    base_archetype: str = Field(description="e.g. Anti-2 Star Box, Ring Base, Diamond Teaser")
    threats: List[ThreatBuilding]
    scout_summary: str = Field(description="Concise 2-sentence summary of major defensive compartments")


class EntryArrow(BaseModel):
    label: str = Field(description="e.g. Queen Charge Entry, Funnel Siege, Main Push")
    start_x: float
    start_y: float
    end_x: float
    end_y: float


class SpellZone(BaseModel):
    spell: Literal["Rage", "Freeze", "Heal", "Jump", "Poison", "Invisibility", "Overgrowth"]
    x: float
    y: float
    radius: float


class TacticalPlan(BaseModel):
    army_composition: str = Field(description="Recommended army tailored to base weaknesses")
    entry_arrows: List[EntryArrow]
    spell_zones: List[SpellZone]
    step_by_step_callouts: List[str] = Field(description="4-5 chronological live raid callouts")


class CriticReview(BaseModel):
    approved: bool
    trap_warnings: List[str] = Field(description="Likely Tornado Trap, Giant Bomb, or Seeking Air Mine spots")
    pathing_fixes: List[str] = Field(description="Adjustments to prevent troop splitting or time-fail")
    final_verdict: str = Field(description="Final sign-off summary from the Critic Agent")


def _image_to_jpeg_part(image_path: str, max_width: int = 1024, quality: int = 80) -> types.Part:
    img = cv2.imread(image_path)
    if img is None:
        raw_bytes = Path(image_path).read_bytes()
        return types.Part.from_bytes(data=raw_bytes, mime_type="image/png")

    h, w = img.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        img = cv2.resize(img, (max_width, int(h * scale)), interpolation=cv2.INTER_AREA)

    ok, encoded = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        return types.Part.from_bytes(data=Path(image_path).read_bytes(), mime_type="image/png")

    return types.Part.from_bytes(data=encoded.tobytes(), mime_type="image/jpeg")


def _generate_with_fallback(
    client: genai.Client,
    contents: list,
    schema: type[BaseModel],
    models: List[str],
    agent_label: str,
):
    last_err = None
    for model_name in models:
        for attempt in range(2):
            try:
                print(f"    -> Trying {model_name} (attempt {attempt + 1}/2) for {agent_label}...", flush=True)
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                    ),
                )
                return schema.model_validate_json(resp.text)
            except ServerError as e:
                last_err = e
                print(f"    -> {model_name} returned {e.code}, retrying/switching...", flush=True)
                if e.code == 503:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                break
            except Exception as e:
                last_err = e
                print(f"    -> {model_name} error: {e}", flush=True)
                break
    raise RuntimeError(f"{agent_label} failed across models {models}: {last_err}") from last_err


def run_battle_war_room(
    image_path: str,
    models: List[str] | None = None,
) -> dict:
    if models is None:
        models = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]

    client = genai.Client()
    image_part = _image_to_jpeg_part(image_path)

    print("[2/4] Running Scout Agent...", flush=True)
    scout_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            "You are the Scout Agent in a Clash of Clans AI War Room. Identify key high-value defenses "
            "(Town Hall, Eagle Artillery, Scattershots, Inferno Towers, Air Defenses, Clan Castle) "
            "and return normalized (0.0 to 1.0) coordinates.",
        ],
        schema=ScoutReport,
        models=models,
        agent_label="Scout Agent",
    )

    print("[3/4] Running Battle Tactician Agent...", flush=True)
    tactical_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            f"You are the Battle Tactician Agent. Using this Scout Report:\n{scout_data.model_dump_json()}\n"
            "Design an optimal 3-star attack plan with funneling arrows, entry coordinates, spell placements, "
            "and crisp live raid callouts.",
        ],
        schema=TacticalPlan,
        models=models,
        agent_label="Battle Tactician Agent",
    )

    print("[4/4] Running Critic Agent...", flush=True)
    critic_data = _generate_with_fallback(
        client=client,
        contents=[
            image_part,
            f"You are the Critic Agent. Audit this attack plan against the base image for hidden Tornado Traps, "
            f"Seeking Air Mines, Air Sweeper angles, and troop funneling splits.\n"
            f"Scout Report: {scout_data.model_dump_json()}\n"
            f"Proposed Plan: {tactical_data.model_dump_json()}",
        ],
        schema=CriticReview,
        models=models,
        agent_label="Critic Agent",
    )

    return {
        "scout": scout_data.model_dump(),
        "tactician": tactical_data.model_dump(),
        "critic": critic_data.model_dump(),
    }


if __name__ == "__main__":
    from vision.capture import capture_screen

    print("[1/4] Capturing screen...", flush=True)
    frame = capture_screen()
    print(f"      Saved frame: {frame}", flush=True)
    result = run_battle_war_room(frame)
    print(json.dumps(result, indent=2), flush=True)