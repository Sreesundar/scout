import json
from pathlib import Path

import pytest
from conftest import FakeLLM

from scout_core.data import attack_catalog, load_codex
from scout_core.security import (
    MAX_UPLOAD_BYTES,
    detect_image_type,
    escape_markdown,
    public_error,
    validate_model_name,
)
from vision.scout_analyzer import analyze_base_screenshot

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("data,mime", [
    (PNG, "image/png"),
    (b"\xff\xd8\xff0", "image/jpeg"),
    (b"RIFF0000WEBP", "image/webp"),
])
def test_image_types_detected(data, mime):
    assert detect_image_type(data) == mime


@pytest.mark.parametrize("data", [b"", b"<svg/>", b"RIFF0000WAVE", PNG + b"0" * MAX_UPLOAD_BYTES])
def test_bad_uploads_rejected(data):
    with pytest.raises(ValueError):
        detect_image_type(data)


def test_model_name_cannot_change_url():
    assert validate_model_name("gemini-3.5-flash-lite")
    with pytest.raises(ValueError):
        validate_model_name("../x?key=1")


def test_markdown_and_errors_are_safe():
    assert "[x](" not in escape_markdown("[x](javascript:1)")
    assert "secret" not in public_error(RuntimeError("secret"))


def test_scout_sends_image_to_model(report):
    llm = FakeLLM(report)
    assert analyze_base_screenshot(PNG, "image/png", llm) == report
    assert llm.kwargs["extra_parts"][0]["inline_data"]["mime_type"] == "image/png"
    with pytest.raises(ValueError):
        analyze_base_screenshot(PNG, "image/jpeg", llm)


def test_catalogue_images_exist():
    codex = load_codex(ROOT / "assets" / "game_codex.json")
    missing = [i["image"] for i in codex["items"]
               if i.get("image") and not (ROOT / "assets" / i["image"]).is_file()]
    assert not missing
    assert attack_catalog(codex, "troops") and attack_catalog(codex, "spells")


def test_missing_or_malformed_catalogue(tmp_path):
    assert load_codex(tmp_path / "none.json") is None
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([1]))
    assert load_codex(bad) is None
    assert attack_catalog(None, "troops") == []
