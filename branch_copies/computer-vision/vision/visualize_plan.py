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

ELEMENT_PALETTE = {
    "Town Hall": ("diamond", (0, 215, 255)),
    "Defense": ("circle", (60, 70, 255)),
    "Resource": ("square", (50, 220, 120)),
    "Army": ("triangle", (255, 160, 40)),
    "Trap": ("cross", (180, 90, 255)),
    "Hero": ("star", (90, 240, 255)),
    "Wall": ("square", (190, 195, 205)),
    "Obstacle": ("circle", (120, 190, 90)),
    "HUD/UI": ("circle", (220, 220, 220)),
    "Other": ("circle", (170, 170, 255)),
}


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
    filled_tint: bool = False,
) -> None:
    r = max(5, int(radius))
    if filled_tint:
        overlay = canvas.copy()
        if shape == "square":
            pts = np.array([[cx - r, cy - r], [cx + r, cy - r], [cx + r, cy + r], [cx - r, cy + r]], dtype=np.int32)
            cv2.fillPoly(overlay, [pts], color)
        elif shape == "diamond":
            pts = np.array([[cx, cy - r], [cx + r, cy], [cx, cy + r], [cx - r, cy]], dtype=np.int32)
            cv2.fillPoly(overlay, [pts], color)
        elif shape == "triangle":
            pts = np.array([[cx, cy - r], [cx + r, cy + r], [cx - r, cy + r]], dtype=np.int32)
            cv2.fillPoly(overlay, [pts], color)
        else:
            cv2.circle(overlay, (cx, cy), r, color, -1, cv2.LINE_AA)
        cv2.addWeighted(overlay, 0.25, canvas, 0.75, 0, canvas)

    if shape == "square":
        pts = np.array(
            [
                [cx - r, cy - r],
                [cx + r, cy - r],
                [cx + r, cy + r],
                [cx - r, cy + r],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "diamond":
        pts = np.array(
            [
                [cx, cy - r],
                [cx + r, cy],
                [cx, cy + r],
                [cx - r, cy],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "triangle":
        pts = np.array(
            [
                [cx, cy - r],
                [cx + r, cy + r],
                [cx - r, cy + r],
            ],
            dtype=np.int32,
        )
        cv2.polylines(canvas, [pts], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    elif shape == "cross":
        cv2.line(canvas, (cx - r, cy - r), (cx + r, cy + r), color, thickness + 1, cv2.LINE_AA)
        cv2.line(canvas, (cx - r, cy + r), (cx + r, cy - r), color, thickness + 1, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), max(4, r // 2), color, 1, cv2.LINE_AA)
    elif shape == "star":
        pts = []
        for i in range(10):
            angle = -np.pi / 2 + i * (np.pi / 5)
            rad = r if i % 2 == 0 else max(4, r // 2)
            pts.append([int(cx + rad * np.cos(angle)), int(cy + rad * np.sin(angle))])
        cv2.polylines(canvas, [np.array(pts, dtype=np.int32)], isClosed=True, color=color, thickness=thickness, lineType=cv2.LINE_AA)
    else:
        cv2.circle(canvas, (cx, cy), r, color, thickness, cv2.LINE_AA)

    cv2.circle(canvas, (cx, cy), 2, color, -1, cv2.LINE_AA)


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

    for idx, elem in enumerate(plan.get("village_elements", [])[:45]):
        cat = elem.get("category", "Other")
        shape, color = ELEMENT_PALETTE.get(cat, ("circle", (180, 180, 255)))
        cx = max(8, min(w - 8, int(elem["x"] * w)))
        cy = max(8, min(h - 8, int(elem["y"] * h)))
        # Keep marker sized tightly inside the element footprint instead of spilling outside
        r = max(6, min(int(elem["radius"] * base_dim * 0.55), int(0.045 * base_dim)))
        _draw_shape_marker(img, shape, cx, cy, r, color, thickness=2, filled_tint=True)
        tag = f"E{idx + 1}"
        cv2.putText(
            img,
            tag,
            (min(w - 36, cx + 4), max(12, cy - 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            color,
            1,
            cv2.LINE_AA,
        )
        cnt_txt = f" x{elem['count_estimate']}" if elem.get("count_estimate", 1) > 1 else ""
        legend_entries.append((tag, shape, color, f"{elem['name']}{cnt_txt}"))

    for idx, threat in enumerate(plan.get("scout", {}).get("threats", [])):
        cx = max(8, min(w - 8, int(threat["x"] * w)))
        cy = max(8, min(h - 8, int(threat["y"] * h)))
        r = max(7, min(int(threat["radius"] * base_dim * 0.55), int(0.05 * base_dim)))
        _draw_shape_marker(img, "circle", cx, cy, r, (40, 60, 255), thickness=2, filled_tint=False)
        mode_str = f" ({threat['mode']})" if threat.get("mode") and threat["mode"] != "Standard" else ""
        legend_entries.append((f"T{idx + 1}", "circle", (40, 60, 255), f"{threat['type']}{mode_str}"))

    scout = plan.get("scout", {})
    v_state = plan.get("village_state", {})
    view_mode = plan.get("view_mode", "village")
    th_lvl = scout.get("town_hall_level", "?")
    archetype = scout.get("base_archetype", "Unknown Base")
    total_el = plan.get("total_mapped_elements", len(plan.get("village_elements", [])))

    cols = 3
    rows = max(1, (len(legend_entries) + cols - 1) // cols)
    header_h = 74
    row_h = 28
    footer_h = 44
    panel_h = header_h + rows * row_h + footer_h

    panel = np.full((panel_h, w, 3), (16, 20, 28), dtype=np.uint8)
    cv2.line(panel, (0, 0), (w, 0), (65, 75, 95), 2)

    cv2.putText(
        panel,
        f"S.C.O.U.T. FULL VISION MAP [{view_mode}] | TH{th_lvl} - {archetype} | Elements: {total_el}",
        (20, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        (240, 244, 250),
        2,
        cv2.LINE_AA,
    )
    tier_note = v_state.get("wall_and_defense_tier_note", "")
    if tier_note:
        cv2.putText(
            panel,
            f"State: {tier_note[:125]}",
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
        cell_y = header_h + r_idx * row_h + 15

        _draw_shape_marker(panel, shape, cell_x + 11, cell_y, 7, color, thickness=2, filled_tint=False)
        cv2.putText(
            panel,
            f"[{tag}] {desc[:38]}",
            (cell_x + 30, cell_y + 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.47,
            (235, 240, 248),
            1,
            cv2.LINE_AA,
        )

    summary_line = f"Scout Summary: {scout.get('scout_summary', '')[:145]}"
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
