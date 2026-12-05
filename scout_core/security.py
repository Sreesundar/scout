"""Input validation and safe error reporting for untrusted data."""
from __future__ import annotations

import logging
import re

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
_SIGNATURES = {
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
    "image/webp": b"RIFF",
}
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
_MARKDOWN = re.compile(r"([\\`*_{}\[\]<>()#+!|~$:])")

logger = logging.getLogger("scout")


def detect_image_type(data: bytes) -> str:
    """Return the MIME type from the file's content, not its name.

    Raises:
        ValueError: if the upload is empty, too large or not PNG/JPEG/WebP.
    """
    if not data:
        raise ValueError("The uploaded screenshot is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("The screenshot is larger than the 8 MB limit.")
    for mime, signature in _SIGNATURES.items():
        if data.startswith(signature) and (mime != "image/webp" or data[8:12] == b"WEBP"):
            return mime
    raise ValueError("Unsupported screenshot format. Use PNG, JPEG or WebP.")


def validate_model_name(name: str) -> str:
    """Reject model names that could alter the request URL."""
    if not _MODEL_NAME.fullmatch(name):
        raise ValueError("Invalid Gemini model name in configuration.")
    return name


def escape_markdown(value: object) -> str:
    """Neutralise Markdown and HTML control characters in model output."""
    return _MARKDOWN.sub(r"\\\1", str(value))


def public_error(error: Exception) -> str:
    """Log the details server-side and return a message safe to display."""
    logger.error("War Room request failed", exc_info=error)
    if isinstance(error, ValueError):
        return "The input could not be validated. Check the screenshot and army values."
    return "The analysis service is unavailable. Check the API configuration and try again."
