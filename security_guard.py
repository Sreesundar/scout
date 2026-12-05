from __future__ import annotations

import ipaddress
import os
from pathlib import Path
from urllib.parse import urlparse
from PIL import Image

# Guard against decompression bombs
Image.MAX_IMAGE_PIXELS = 25_000_000
MAX_UPLOAD_BYTES = int(os.getenv("SCOUT_MAX_IMAGE_BYTES", str(10 * 1024 * 1024)))
ALLOWED_FORMATS = {"PNG", "JPEG", "WEBP"}


def validate_safe_path(base_dir: Path, target_path: Path) -> Path:
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if not resolved_target.is_relative_to(resolved_base):
        raise ValueError(f"Unsafe path traversal blocked: {target_path}")
    return resolved_target


def validate_local_or_https_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Invalid endpoint URL scheme or host.")
    host = parsed.hostname.lower()
    if parsed.scheme == "http":
        if host != "localhost":
            try:
                ip = ipaddress.ip_address(host)
                if not ip.is_loopback:
                    raise ValueError("Plain HTTP is restricted to loopback addresses.")
            except ValueError as exc:
                raise ValueError("Plain HTTP is restricted to loopback addresses.") from exc
    return url


def validate_image_bytes(raw: bytes) -> None:
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise ValueError("Image payload empty or exceeds maximum allowed size.")
    import io
    with Image.open(io.BytesIO(raw)) as im:
        if (im.format or "").upper() not in ALLOWED_FORMATS:
            raise ValueError(f"Unsupported image format: {im.format}")
        im.verify()
