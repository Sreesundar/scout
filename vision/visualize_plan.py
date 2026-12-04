import contextlib
import io
import json
import os
import re
from pathlib import Path

import cv2
import numpy as np

from vision.war_room_agents import run_battle_war_room

TARGET_IMAGE = Path("vision/captures/test.jpg")

DEFENSE_PALETTE = [
    ("circle", (60, 70, 255)),
    ("square", (40, 140, 255)),
    ("diamond", (255, 70, 180)),
    ("triangle", (0, 200, 255)),
    ("cross", (255, 110, 90)),
    ("star", (90, 230, 255)),
]

SPELL_STYLES = {
    "Rage": ("circle", (255, 0, 220)),
    "Heal": ("square", (0, 230, 255)),
    "Freeze": ("diamond", (255, 210, 40)),
    "Jump": ("triangle", (60, 255, 120)),
    "Poison": ("cross", (190, 80, 255)),
    "Invisibility": ("star", (255, 255, 255)),
    "Overgrowth": ("circle", (100, 240, 100)),
}

ARROW_PALETTE = [
    (60, 255, 110),
    (255, 220, 50),
    (120, 255, 220),
]


def _check_keys_quietly() -> None:
    key_vars = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
    has_key = any(bool(os.environ.get(k, "").strip()) for k in key_vars)
    if not has_key:
        env_path = Path(".env")
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                if k.strip() in key_vars and v.strip().strip('"').strip("'"):
                    has_key = True
                    break
    if not has_key:
        raise SystemExit("Please configure your API key in .env and try again.")


def _draw_shape_marker(
    canvas: np.ndarray,
    shape: str,
    cx: int,
    cy: int,
    radius: int,
    color: tuple[int, int, int],
    thickness: int = 2,
) -> None:
    if shape == "square":
        pts = np.array(
            [
                [cx - radius, cy - radius],
                [cx + radius, cy - radius],
                [cx + radius, cy + radius],
                [cx - radius, cy + radius],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "diamond":
        pts = np.array(
            [
                [cx, cy - radius],
                [cx + radius, cy],
                [cx, cy + radius],
                [cx - radius, cy],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "triangle":
        pts = np.array(
            [
                [cx, cy - radius],
                [cx + radius, cy + radius],
                [cx - radius, cy + radius],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "cross":
        cv2.line(canvas, (cx - radius, cy - radius), (cx + radius, cy + radius), color, thickness + 1, cv2.LINE_AA)
        cv2.line(canvas, (cx - radius, cy + radius), (cx + radius, cy - radius), color, thickness + 1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), max(6, radius // 2), color, 1, cv2.LINE_AA)
    elif shape == "star":
        pts = []
        for i in range(10):
            angle = -np.pi / 2 + i * (np.pi / 5)
            r = radius if i % 2 == 0 else max(5, radius // 2)
            pts.append([int(cx + r * np.cos(angle)), int(cy + r * np.sin(angle))])
        cv2.polylines(canvas, [np.array(pts, dtype=np.int32)], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    else:
        cv2.circle(canvas, (cx, cy), radius, color, thickness, cv2.LINE_AA)

    cv2.circle(canvas, (cx, cy), 3, color, -1, cv2.LINE_AA)


def _validate_base_or_village_image(image_path: Path, scout_data: dict) -> tuple[bool, str]:
    img = cv2.imread(str(image_path))
    if img is None:
        return False, "Please put an image of a base or village at vision/captures/test.jpg."

    h, w = img.shape[:2]
    if w < 200 or h < 150:
        return False, "Please put an image of a base or village at vision/captures/test.jpg."

    th_lvl = scout_data.get("town_hall_level")
    archetype = str(scout_data.get("base_archetype") or "").strip().lower()
    threats = scout_data.get("threats") or []
    summary = str(scout_data.get("scout_summary") or "").lower()

    non_base_patterns = [
        r"\bvs code\b",
        r"\bvisual studio code\b",
        r"\bcode editor\b",
        r"\bterminal\b",
        r"\bide\b",
        r"\bnot a base\b",
        r"\bno base\b",
    ]
    combined = f"{archetype} {summary}"
    if any(re.search(pat, combined) for pat in non_base_patterns) and not threats:
        return False, "Please put an image of a base or village at vision/captures/test.jpg."

    if th_lvl in (None, 0, "?", "N/A") and len(threats) == 0:
        return False, "Please put an image of a base or village at vision/captures/test.jpg."

    return True, "Valid base/village image."


def render_war_room_overlay(image_path: str, plan: dict, output_path: str | None = None) -> str:
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Could not load image: {image_path}")

    h, w = img.shape[:2]
    if w < 1280:
        scale = 1280.0 / float(w)
        img = cv2.resize(img, (1280, int(h * scale)), interpolation=cv2.INTER_CUBIC)
        h, w = img.shape[:2]

    base_dim = min(w, h)
    legend_entries: list[tuple[str, str, tuple[int, int, int], str]] = []

    for idx, threat in enumerate(plan.get("scout", {}).get("threats", [])):
        shape, color = DEFENSE_PALETTE[idx % len(DEFENSE_PALETTE)]
        cx = int(threat["x"] * w)
        cy = int(threat["y"] * h)
        r = max(14, min(int(threat["radius"] * base_dim), int(0.35 * base_dim)))
        _draw_shape_marker(img, shape, cx, cy, r, color, thickness=2)

        mode_str = f" ({threat['mode']})" if threat.get("mode") and threat["mode"] != "Standard" else ""
        legend_entries.append((f"D{idx + 1}", shape, color, f"{threat['type']}{mode_str}"))

    for idx, spell in enumerate(plan.get("tactician", {}).get("spell_zones", [])):
        spell_name = spell["spell"]
        shape, color = SPELL_STYLES.get(spell_name, ("circle", (255, 255, 0)))
        sx = int(spell["x"] * w)
        sy = int(spell["y"] * h)
        sr = max(12, min(int(spell["radius"] * base_dim), int(0.35 * base_dim)))
        _draw_shape_marker(img, shape, sx, sy, sr, color, thickness=2)
        legend_entries.append((f"S{idx + 1}", shape, color, f"{spell_name} Spell"))

    for idx, arrow in enumerate(plan.get("tactician", {}).get("entry_arrows", [])):
        color = ARROW_PALETTE[idx % len(ARROW_PALETTE)]
        x1 = int(arrow["start_x"] * w)
        y1 = int(arrow["start_y"] * h)
        x2 = int(arrow["end_x"] * w)
        y2 = int(arrow["end_y"] * h)
        cv2.arrowedLine(img, (x1, y1), (x2, y2), color, 3, cv2.LINE_AA, tipLength=0.22)
        cv2.circle(img, (x1, y1), 6, color, -1, cv2.LINE_AA)
        legend_entries.append((f"A{idx + 1}", "arrow", color, arrow["label"]))

    scout = plan.get("scout", {})
    tactician = plan.get("tactician", {})
    critic = plan.get("critic", {})

    th_lvl = scout.get("town_hall_level", "?")
    archetype = scout.get("base_archetype", "Unknown Base")
    army = tactician.get("army_composition", "")
    verdict = "APPROVED" if critic.get("approved") else "NEEDS ADJUSTMENT"

    cols = 3
    rows = max(1, (len(legend_entries) + cols - 1) // cols)
    header_h = 76
    row_h = 34
    footer_h = 44
    panel_h = header_h + rows * row_h + footer_h

    panel = np.full((panel_h, w, 3), (16, 20, 28), dtype=np.uint8)
    cv2.line(panel, (0, 0), (w, 0), (65, 75, 95), 2)

    cv2.putText(
        panel,
        f"S.C.O.U.T. LEGEND  |  TH{th_lvl} - {archetype}  |  Critic: {verdict}",
        (20, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (240, 244, 250),
        2,
        cv2.LINE_AA,
    )
    if army:
        cv2.putText(
            panel,
            f"Army: {army[:135]}",
            (20, 58),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            (175, 190, 210),
            1,
            cv2.LINE_AA,
        )

    col_w = w // cols
    for idx, (tag, shape, color, desc) in enumerate(legend_entries):
        r_idx = idx // cols
        c_idx = idx % cols
        cell_x = 20 + c_idx * col_w
        cell_y = header_h + r_idx * row_h + 16

        if shape == "arrow":
            cv2.arrowedLine(panel, (cell_x, cell_y), (cell_x + 22, cell_y), color, 2, cv2.LINE_AA, tipLength=0.35)
        else:
            _draw_shape_marker(panel, shape, cell_x + 11, cell_y, 8, color, thickness=2)

        cv2.putText(
            panel,
            f"[{tag}] {desc}",
            (cell_x + 30, cell_y + 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.50,
            (235, 240, 248),
            1,
            cv2.LINE_AA,
        )

    summary_line = f"Summary: {scout.get('scout_summary', '')[:145]}"
    cv2.putText(
        panel,
        summary_line,
        (20, panel_h - 14),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.46,
        (145, 165, 190),
        1,
        cv2.LINE_AA,
    )

    final_img = np.vstack([img, panel])
    out_file = (
        Path(output_path)
        if output_path
        else Path(image_path).with_name(f"{Path(image_path).stem}_overlay.png")
    )
    cv2.imwrite(str(out_file), final_img)
    return str(out_file)


if __name__ == "__main__":
    _check_keys_quietly()
    print("Analyzing...", flush=True)

    if not TARGET_IMAGE.exists():
        raise SystemExit(
            "Please put an image of a base or village at vision/captures/test.jpg."
        )

    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            data = run_battle_war_room(str(TARGET_IMAGE))
    except Exception as exc:
        raise SystemExit(str(exc))

    is_valid, reason = _validate_base_or_village_image(TARGET_IMAGE, data.get("scout", {}))
    if not is_valid:
        raise SystemExit(reason)

    saved_overlay = render_war_room_overlay(str(TARGET_IMAGE), data)
    print(f"Overlay saved to: {saved_overlay}")
    print(json.dumps(data, indent=2))
