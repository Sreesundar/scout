"""Overlay screen logic on synthetic frames; no window or screen capture."""
import sys
import types

from PIL import Image

try:
    import tkinter  # noqa: F401
except ImportError:  # headless Python built without Tk
    stub = types.ModuleType("tkinter")
    stub.Canvas = stub.Toplevel = stub.Tk = object
    stub.filedialog = types.ModuleType("tkinter.filedialog")
    sys.modules.update({"tkinter": stub, "tkinter.filedialog": stub.filedialog})

from desktop import overlay  # noqa: E402

GRASS = (110, 150, 80)


def test_grass_inside_playfield_is_legal():
    frame = Image.new("RGB", (1000, 600), GRASS)
    rules = overlay.load_coc_rules()
    assert overlay._spot_rule_score(frame, 0.3, 0.4, rules) == 0
    assert overlay._spot_rule_score(frame, 0.95, 0.4, rules) >= 100


def test_red_zone_is_penalised():
    frame = Image.new("RGB", (1000, 600), (200, 60, 60))
    assert overlay._spot_rule_score(frame, 0.3, 0.4, overlay.load_coc_rules()) > 0


def test_greyed_out_cards_are_not_ready():
    assert overlay.detect_ready_cards(Image.new("RGB", (1000, 600), (110, 110, 110))) == []
    assert overlay.detect_ready_cards(Image.new("RGB", (1000, 600), (220, 60, 60)))


def test_frame_difference():
    assert overlay.frame_diff_score(None, [1]) == 999.0
    assert overlay.frame_diff_score([1, 1], [1, 1]) == 0
