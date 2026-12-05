"""Image-to-ScoutReport adapter for the S.C.O.U.T. dashboard.

The uploaded base image is sent to the configured Gemini model only when the
user explicitly runs the War Room. No attack plan is generated in this module.
"""
from __future__ import annotations

import base64
import json

from orchestration.llm_client import GeminiClient
from schemas.scout_report import ScoutReport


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
- scout_summary: explain what is clearly visible and what is uncertain.

Important:
- Do not claim to detect hidden traps, hidden Tesla, exact defense levels,
  exact attack ranges, or buildings obscured by UI/decoration.
- Do not infer hidden information from base archetype.
- If a building identity is ambiguous, omit it rather than guessing.
- Coordinates and radius are approximate visual annotations, not game data.
- If Town Hall level is not clearly verifiable, set it to 0 and say so.
"""


def analyze_base_screenshot(image_bytes: bytes, mime_type: str) -> ScoutReport:
    """Send an image to Gemini and validate the result with ScoutReport."""
    if not image_bytes:
        raise ValueError("The uploaded screenshot is empty.")
    if mime_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise ValueError("Unsupported screenshot format.")

    client = GeminiClient()
    schema = ScoutReport.model_json_schema()

    def clean_schema(value):
        if isinstance(value, dict):
            return {
                key: clean_schema(item)
                for key, item in value.items()
                if key not in {"title", "additionalProperties"}
            }
        if isinstance(value, list):
            return [clean_schema(item) for item in value]
        return value

    config = {
        "responseMimeType": "application/json",
        "responseJsonSchema": clean_schema(schema),
    }
    image_part = {
        "inline_data": {
            "mime_type": mime_type,
            "data": base64.b64encode(image_bytes).decode("ascii"),
        }
    }
    payload = {
        "contents": [{
            "parts": [
                {"text": SCOUT_PROMPT},
                image_part,
            ]
        }],
        "generationConfig": config,
    }

    last_error = None
    for model in client.models:
        url = client.API_URL.format(model=model)
        try:
            response = client.session.post(
                url,
                json=payload,
                timeout=client.timeout,
            )
            if response.status_code != 200:
                last_error = RuntimeError(
                    f"Gemini Scout request failed for {model}: "
                    f"HTTP {response.status_code} - {response.text[:800]}"
                )
                continue

            generated = client._extract_text(response.json())
            try:
                report = ScoutReport.model_validate_json(generated)
            except Exception as exc:
                raise RuntimeError(
                    f"Scout returned data that failed schema validation: {exc}"
                ) from exc

            client.last_model = model
            return report
        except Exception as exc:
            last_error = exc

    raise RuntimeError(
        "Scout image analysis failed for all configured Gemini models. "
        "No synthetic or sample ScoutReport was substituted."
    ) from last_error
