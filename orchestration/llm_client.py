
import logging
import os
import time

import requests
from dotenv import load_dotenv

from scout_core.security import validate_model_name

logger = logging.getLogger("scout")


class GeminiClient:
    """REST-based Gemini client for S.C.O.U.T."""

    API_URL = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/{model}:generateContent"
    )

    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(self):
        load_dotenv()

        self.api_key = os.getenv("GEMINI_API_KEY")

        if not self.api_key:
            raise RuntimeError(
                "GEMINI_API_KEY not found. Check your .env file."
            )

        # Read configured fallback models.
        configured_models = os.getenv("GEMINI_MODELS", "")

        if configured_models.strip():
            self.models = [
                model.strip().removeprefix("models/")
                for model in configured_models.split(",")
                if model.strip()
            ]
        else:
            self.models = [
                os.getenv(
                    "GEMINI_MODEL",
                    "gemini-3.5-flash-lite",
                ).strip().removeprefix("models/")
            ]

        # Remove duplicates while preserving order.
        self.models = [validate_model_name(m) for m in dict.fromkeys(self.models)]

        if not self.models:
            raise RuntimeError("No Gemini models are configured.")

        self.timeout = int(os.getenv("GEMINI_TIMEOUT", "45"))
        self.last_model = None

        self.session = requests.Session()
        self.session.headers.update({
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        })

        logger.info(
            f"[SCOUT] Gemini REST client initialized. "
            f"{len(self.models)} model(s) configured."
        )

    def _extract_text(self, response_data: dict) -> str:
        """Extract generated text from a Gemini response."""

        candidates = response_data.get("candidates", [])

        if not candidates:
            raise RuntimeError(
                "Gemini returned no candidates. "
                "The response may have been blocked or incomplete."
            )

        parts = (
            candidates[0]
            .get("content", {})
            .get("parts", [])
        )

        text = "".join(
            part.get("text", "")
            for part in parts
            if isinstance(part, dict)
        ).strip()

        if not text:
            raise RuntimeError("Gemini returned an empty response.")

        return text

    def _request(
        self,
        prompt: str,
        generation_config: dict | None = None,
        max_retries: int = 3,
        extra_parts: list[dict] | None = None,
    ) -> str:
        """Request generation with retries and model fallback."""

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if max_retries < 1:
            raise ValueError("max_retries must be at least 1.")

        last_error = None

        for model in self.models:
            url = self.API_URL.format(model=model)

            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            *(extra_parts or []),
                        ]
                    }
                ]
            }

            if generation_config:
                payload["generationConfig"] = generation_config

            for attempt in range(max_retries):
                try:
                    response = self.session.post(
                        url,
                        json=payload,
                        timeout=self.timeout,
                    )

                    if response.status_code == 200:
                        generated_text = self._extract_text(
                            response.json()
                        )

                        self.last_model = model

                        logger.info(
                            f"[SCOUT] Response generated using "
                            f"{model}."
                        )

                        return generated_text

                    if response.status_code == 404:
                        last_error = RuntimeError(
                            f"{model}: HTTP 404"
                        )
                        logger.info(
                            f"[SCOUT] {model} unavailable. "
                            "Trying the next model."
                        )
                        break

                    if (
                        response.status_code
                        not in self.RETRYABLE_STATUS_CODES
                    ):
                        raise RuntimeError(
                            f"Gemini HTTP {response.status_code}"
                        )

                    last_error = RuntimeError(
                        f"{model}: HTTP {response.status_code}"
                    )

                    if attempt == max_retries - 1:
                        logger.info(
                            f"[SCOUT] {model} failed after "
                            f"{max_retries} attempts. "
                            "Trying the next model."
                        )
                        break

                    wait_seconds = 2 ** attempt

                    logger.info(
                        f"[SCOUT] {model} temporarily unavailable. "
                        f"Retrying in {wait_seconds}s..."
                    )

                    time.sleep(wait_seconds)

                except requests.exceptions.RequestException as error:
                    last_error = error

                    if attempt == max_retries - 1:
                        logger.info(
                            f"[SCOUT] Network error with {model}. "
                            "Trying the next model."
                        )
                        break

                    wait_seconds = 2 ** attempt

                    logger.info(
                        f"[SCOUT] Network error. "
                        f"Retrying in {wait_seconds}s..."
                    )

                    time.sleep(wait_seconds)

        raise RuntimeError(
            "All configured Gemini models failed. "
            f"Last error: {last_error}"
        ) from last_error

    def generate_text(
        self,
        prompt: str,
        max_retries: int = 3,
    ) -> str:
        """Generate ordinary text."""

        return self._request(
            prompt=prompt,
            max_retries=max_retries,
        )

    def generate_structured(
        self,
        prompt: str,
        response_schema,
        max_retries: int = 3,
        extra_parts: list[dict] | None = None,
    ):
        """Generate JSON and validate it using Pydantic."""

        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if not hasattr(response_schema, "model_json_schema"):
            raise TypeError(
                "response_schema must be a Pydantic model class."
            )

        schema = response_schema.model_json_schema()

        # Remove schema fields not needed by Gemini.
        def clean_schema(value):
            if isinstance(value, dict):
                return {
                    key: clean_schema(item)
                    for key, item in value.items()
                    if key not in (
                        "title",
                        "additionalProperties",
                    )
                }

            if isinstance(value, list):
                return [
                    clean_schema(item)
                    for item in value
                ]

            return value

        gemini_schema = clean_schema(schema)

        generation_config = {
            "responseMimeType": "application/json",
            "responseJsonSchema": gemini_schema,
        }

        generated_json = self._request(
            prompt=prompt,
            generation_config=generation_config,
            max_retries=max_retries,
            extra_parts=extra_parts,
        )

        # Validate the generated JSON locally.
        try:
            return response_schema.model_validate_json(
                generated_json
            )
        except Exception as error:
            raise RuntimeError(
                "Gemini returned JSON that failed Pydantic "
                f"validation: {error}"
            ) from error
