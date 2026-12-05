import io
import json
from pathlib import Path
import pytest
from PIL import Image

from security_guard import (
    validate_image_bytes,
    validate_local_or_https_url,
    validate_safe_path,
)
import scout_effortless as scout


def _make_png_bytes(color=(110, 175, 75), size=(320, 180)) -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_security_rejects_path_traversal(tmp_path: Path):
    with pytest.raises(ValueError):
        validate_safe_path(tmp_path, tmp_path / ".." / "outside.txt")


def test_security_blocks_remote_plain_http():
    assert validate_local_or_https_url("http://127.0.0.1:11434/api/chat")
    assert validate_local_or_https_url("https://api.example.com/v1")
    with pytest.raises(ValueError):
        validate_local_or_https_url("http://192.168.1.50:8080/api")


def test_security_validates_png_and_rejects_corrupt():
    validate_image_bytes(_make_png_bytes())
    with pytest.raises(Exception):
        validate_image_bytes(b"not-an-image")


def test_coc_rules_penalize_red_and_forest_zones():
    rules = scout.load_coc_rules()
    red_img = Image.new("RGB", (400, 240), color=(210, 35, 35))
    grass_img = Image.new("RGB", (400, 240), color=(105, 175, 70))

    red_pen = scout._spot_rule_score(red_img, 0.27, 0.28, rules)
    grass_pen = scout._spot_rule_score(grass_img, 0.27, 0.28, rules)
    assert red_pen > grass_pen + 40.0


def test_skips_greyed_out_cards_and_detects_ready_slots():
    img = Image.new("RGB", (1000, 600), color=(60, 60, 60))
    # Paint slot 6 (SPELL-TOP at x=0.545, y=0.735) vibrant blue so only it is ready
    for x in range(525, 565):
        for y in range(445, 485):
            img.putpixel((x, y), (40, 150, 245))
    ready = scout.detect_ready_cards(img)
    assert 6 in ready
    assert 1 not in ready


def test_high_contrast_hud_palette():
    # Ensure cream text (#fff6e1) on dark wood (#2d1609) maintains >= 12:1 luminance contrast
    def rel_lum(hex_c: str) -> float:
        rgb = [int(hex_c[i:i+2], 16) / 255.0 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    l_fg = rel_lum(scout.HUD["cream"])
    l_bg = rel_lum(scout.HUD["wood_dark"])
    contrast = (max(l_fg, l_bg) + 0.05) / (min(l_fg, l_bg) + 0.05)
    assert contrast >= 12.0
