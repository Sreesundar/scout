"""Image-to-ScoutReport adapter for the S.C.O.U.T. dashboard.

The uploaded base image is sent to the configured Gemini model only when the
user explicitly runs the War Room. No attack plan is generated in this module.
"""
from __future__ import annotations

import base64

from orchestration.llm_client import GeminiClient
from schemas.scout_report import ScoutReport
from scout_core.security import detect_image_type

SCOUT_PROMPT = """
You are the Scout image-analysis agent for S.C.O.U.T., a Clash of Clans
strategy assistant. Analyze the supplied enemy-base screenshot.

Return ONLY data supported by visible pixels:
- town_hall_level: use 0 if the Town Hall level cannot be confidently read.
- base_archetype: concise visual description; use "uncertain" if unclear.
- threats: visible defensive buildings that materially affect an attack.
  Assign stable IDs t1, t2, ...; x and y are normalized image coordinates
  from 0.0 to 1.0, with (0,0) at the top-left. radius is a rough normalized
  visual estimate between 0.05 and 0.18, not a verified in-game range.
  Use mode "Single", "Multi", "Ground", "Air", or "Standard" only when
  visually supported; otherwise use "Standard".
- Look for Scattershots, Inferno Towers, Air Defenses and the Clan
  Castle. Report a Clan Castle only if visible; its range is estimated.
- scout_summary: explain what is clearly visible and what is uncertain.

Important:
- Do not claim to detect hidden traps, hidden Tesla, exact defense levels,
  exact attack ranges, or buildings obscured by UI/decoration.
- Do not infer hidden information from base archetype.
- If a building identity is ambiguous, omit it rather than guessing.
- Coordinates and radius are approximate visual annotations, not game data.
- If Town Hall level is not clearly verifiable, set it to 0 and say so.
"""


def analyze_base_screenshot(
    image_bytes: bytes,
    mime_type: str,
    client: GeminiClient | None = None,
) -> ScoutReport:
    """Send a validated image to Gemini and return a schema-checked report."""
    detected = detect_image_type(image_bytes)
    if mime_type != detected:
        raise ValueError("Screenshot content does not match its declared format.")

    image_part = {
        "inline_data": {
            "mime_type": detected,
            "data": base64.b64encode(image_bytes).decode("ascii"),
        }
    }
    return (client or GeminiClient()).generate_structured(
        prompt=SCOUT_PROMPT,
        response_schema=ScoutReport,
        extra_parts=[image_part],
    )
