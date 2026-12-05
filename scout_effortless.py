import argparse
import io
import json
import os
import threading
import time
import tkinter as tk
from tkinter import filedialog
import urllib.error
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
MODEL_NAME = os.getenv("SCOUT_LOCAL_MODEL", "qwen2.5:1.5b")
REF_BANK_PATH = ROOT / "scout_reference_bank.json"
PLAYER_PROFILE_PATH = ROOT / "player_profile_local.json"
COC_RULES_PATH = ROOT / "coc_rules.json"
CARD_ROLES_PATH = ROOT / "card_roles.json"

HUD = {
    "canvas_bg": "#241208",
    "wood": "#4d2711",
    "wood_dark": "#2d1609",
    "edge": "#140803",
    "gold_hi": "#ffe475",
    "gold": "#e09e1d",
    "cream": "#fff6e1",
    "gold_bar": "#f6ba2d",
    "elixir_bar": "#ea48c8",
    "atk_top": "#ffa619",
    "atk_bot": "#d94f00",
    "hold": "#1f8f46",
    "alert": "#d62828",
}

DEFAULT_COC_RULES = {
    "game": "Clash of Clans",
    "deployment_rules": [
        "Troops and heroes can ONLY be deployed on open village grass within the playfield perimeter.",
        "Never deploy in the red exclusion zone, forest/trees, river, walls, buildings, or during 'Battle starts in' prep phase.",
        "Aim for open grass near outer perimeter defenses/structures to push cleanly toward 100%.",
    ],
    "safe_grass_rgb_bounds": {
        "min_g": 95,
        "min_g_over_r": 12,
        "min_g_over_b": 8,
        "max_brightness": 195,
    },
    "playfield_bounds_norm": {
        "x_min": 0.16,
        "x_max": 0.66,
        "y_min": 0.22,
        "y_max": 0.68,
    },
}

DEFAULT_CARD_ROLES = {
    "roles": {
        "funnel_troop": {
            "when_to_use": "Clear outer edge structures so main troops push inward.",
            "deploy_zone": "Open outer grass edge near outer buildings.",
        },
        "main_push_troop": {
            "when_to_use": "Push through lanes or clean up remaining structures for 100%.",
            "deploy_zone": "Open perimeter grass aligned with active push.",
        },
        "hero": {
            "when_to_use": "Tank heavy defenses or pop ability under pressure.",
            "deploy_zone": "Open ground outside active push/defenses.",
        },
        "spell": {
            "when_to_use": "Support troops/heroes or freeze/finish remaining defenses.",
            "deploy_zone": "Over active troops/defenses.",
        },
    },
    "slot_default_roles": {
        "1": "funnel_troop",
        "2": "funnel_troop",
        "3": "main_push_troop",
        "4": "main_push_troop",
        "5": "hero",
        "6": "spell",
        "7": "funnel_troop",
        "8": "main_push_troop",
        "9": "main_push_troop",
        "10": "hero",
        "11": "spell",
    },
}

CANDIDATE_DEPLOY_SPOTS = [
    ("OPEN-TOP-LEFT", 0.27, 0.28),
    ("OPEN-MID-LEFT", 0.21, 0.44),
    ("OPEN-LOWER-LEFT", 0.25, 0.60),
    ("OPEN-TOP-MID", 0.44, 0.25),
    ("OPEN-LOWER-MID", 0.43, 0.62),
]

ALL_CARD_ANCHORS = {
    1: ("TOP-1", 0.142, 0.735),
    2: ("TOP-2", 0.208, 0.735),
    3: ("TOP-3", 0.274, 0.735),
    4: ("TOP-4", 0.340, 0.735),
    5: ("HERO-TOP", 0.415, 0.735),
    6: ("SPELL-TOP", 0.545, 0.735),
    7: ("BOT-1", 0.142, 0.875),
    8: ("BOT-2", 0.208, 0.875),
    9: ("BOT-3", 0.274, 0.875),
    10: ("HERO-BOT", 0.415, 0.875),
    11: ("SPELL-BOT", 0.545, 0.875),
}


def load_coc_rules() -> dict:
    if COC_RULES_PATH.exists():
        try:
            data = json.loads(COC_RULES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                merged = dict(DEFAULT_COC_RULES)
                merged.update(data)
                return merged
        except Exception:
            pass
    return dict(DEFAULT_COC_RULES)


def load_card_roles() -> dict:
    if CARD_ROLES_PATH.exists():
        try:
            data = json.loads(CARD_ROLES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                merged = dict(DEFAULT_CARD_ROLES)
                merged.update(data)
                return merged
        except Exception:
            pass
    return dict(DEFAULT_CARD_ROLES)


def describe_slot_role(slot_id: int) -> tuple[str, str]:
    roles_cfg = load_card_roles()
    slot_map = roles_cfg.get("slot_default_roles") or {}
    role_defs = roles_cfg.get("roles") or {}
    role_key = str(slot_map.get(str(slot_id), "main_push_troop"))
    info = role_defs.get(role_key) or {}
    use_text = str(info.get("when_to_use") or "Deploy for push/cleanup toward 100%.")
    return role_key, use_text


def _rules_text(rules: dict) -> str:
    items = rules.get("deployment_rules") or DEFAULT_COC_RULES["deployment_rules"]
    return " | ".join(str(x) for x in items)


def _load_pil_font(size: int, bold: bool = False):
    paths = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for p in paths:
        if os.path.isfile(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def load_local_player_profile() -> dict:
    if PLAYER_PROFILE_PATH.exists():
        try:
            return json.loads(PLAYER_PROFILE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def ollama_chat(system_prompt: str, user_prompt: str, timeout: int = 8) -> str | None:
    payload = {
        "model": MODEL_NAME,
        "stream": False,
        "keep_alive": "30m",
        "options": {"num_ctx": 1024, "temperature": 0.2, "num_predict": 110},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = ((data.get("message") or {}).get("content") or "").strip()
            return text or None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def _patch_features(patch_rgb: Image.Image) -> dict:
    small = patch_rgb.resize((24, 24))
    gray = ImageOps.grayscale(small)
    st_c = ImageStat.Stat(small)
    st_g = ImageStat.Stat(gray)
    rm, gm, bm = st_c.mean
    rs, gs, bs = st_c.stddev
    return {
        "r": round(rm, 1),
        "g": round(gm, 1),
        "b": round(bm, 1),
        "color_std": round((rs + gs + bs) / 3.0, 1),
        "edge": round(st_g.stddev[0], 1),
    }


def _feature_similarity(a: dict, b: dict) -> float:
    dr = abs(a.get("r", 128) - b.get("r", 128)) / 255.0
    dg = abs(a.get("g", 128) - b.get("g", 128)) / 255.0
    db = abs(a.get("b", 128) - b.get("b", 128)) / 255.0
    de = abs(a.get("edge", 30) - b.get("edge", 30)) / 128.0
    return max(0.0, min(1.0, 1.0 - ((dr + dg + db + de) / 4.0)))


def detect_ready_cards(rgb: Image.Image) -> list[int]:
    w, h = rgb.size
    hsv = rgb.convert("HSV")
    ready: list[int] = []

    priority_order = [6, 11, 5, 10, 1, 2, 3, 4, 7, 8, 9]
    for slot_id in priority_order:
        _, cx_f, cy_f = ALL_CARD_ANCHORS[slot_id]
        x0 = max(0, int(w * (cx_f - 0.020)))
        y0 = max(0, int(h * (cy_f + 0.010)))
        x1 = min(w, int(w * (cx_f + 0.020)))
        y1 = min(h, int(h * (cy_f + 0.075)))
        if x1 <= x0 or y1 <= y0:
            continue

        st_hsv = ImageStat.Stat(hsv.crop((x0, y0, x1, y1)))
        sat_mean = st_hsv.mean[1]
        val_mean = st_hsv.mean[2]
        if sat_mean >= 55.0 and val_mean >= 82.0:
            ready.append(slot_id)

    return ready


def build_reference_bank_from_dir(search_root: Path, out_json: Path = REF_BANK_PATH) -> dict:
    skip_names = {"scout_overlay_local.png", "scout_overlay_local.jpg", "_scout_live_grab.png"}
    img_files = []
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
        for f in search_root.rglob(ext):
            if f.name.lower() in skip_names or ".venv" in f.parts or "__pycache__" in f.parts:
                continue
            img_files.append(f)

    samples = []
    for f in sorted(img_files)[:25]:
        try:
            with Image.open(f) as im:
                rgb = im.convert("RGB")
                w, h = rgb.size
                regions = [
                    ("Core Structure", 0.42, 0.42, 0.58, 0.58),
                    ("Left Defense Wing", 0.24, 0.35, 0.40, 0.55),
                    ("Right Defense Wing", 0.58, 0.35, 0.74, 0.55),
                    ("Upper Perimeter", 0.36, 0.20, 0.56, 0.36),
                ]
                for r_name, x0f, y0f, x1f, y1f in regions:
                    crop = rgb.crop((int(w * x0f), int(h * y0f), int(w * x1f), int(h * y1f)))
                    samples.append({
                        "source_image": f.name,
                        "region_label": r_name,
                        "nx": round((x0f + x1f) * 0.5, 3),
                        "ny": round((y0f + y1f) * 0.5, 3),
                        "features": _patch_features(crop),
                    })
        except Exception:
            continue

    bank = {
        "source_dir": str(search_root),
        "images_indexed": len({s["source_image"] for s in samples}),
        "region_samples": samples,
    }
    out_json.write_text(json.dumps(bank, indent=2), encoding="utf-8")
    return bank


def _load_reference_bank() -> dict:
    if REF_BANK_PATH.exists():
        try:
            return json.loads(REF_BANK_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return build_reference_bank_from_dir(ROOT)


def playfield_signature(image_bytes: bytes) -> list[int]:
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        crop = rgb.crop((int(w * 0.16), int(h * 0.22), int(w * 0.66), int(h * 0.68)))
        return list(ImageOps.grayscale(crop.resize((16, 12))).getdata())


def frame_diff_score(sig_a: list[int] | None, sig_b: list[int]) -> float:
    if not sig_a or len(sig_a) != len(sig_b):
        return 999.0
    return sum(abs(x - y) for x, y in zip(sig_a, sig_b)) / float(len(sig_b))


def classify_match_phase(rgb: Image.Image) -> str:
    w, h = rgb.size
    bottom_dock = rgb.crop((int(w * 0.08), int(h * 0.74), int(w * 0.78), int(h * 0.96)))
    center_banner = rgb.crop((int(w * 0.25), int(h * 0.18), int(w * 0.75), int(h * 0.65)))

    dock_hsv = bottom_dock.convert("HSV")
    dock_sat = ImageStat.Stat(dock_hsv).mean[1]
    dock_std = sum(ImageStat.Stat(bottom_dock).stddev) / 3.0
    banner_mean = sum(ImageStat.Stat(center_banner).mean) / 3.0
    banner_std = sum(ImageStat.Stat(center_banner).stddev) / 3.0

    if banner_mean > 140.0 and banner_std > 58.0 and dock_std < 38.0:
        return "result"
    if dock_std >= 40.0 and dock_sat >= 28.0:
        return "attack"
    return "non_game"


def _spot_rule_score(rgb: Image.Image, nx: float, ny: float, rules: dict) -> float:
    bounds = rules.get("playfield_bounds_norm") or DEFAULT_COC_RULES["playfield_bounds_norm"]
    grass = rules.get("safe_grass_rgb_bounds") or DEFAULT_COC_RULES["safe_grass_rgb_bounds"]

    x_min = float(bounds.get("x_min", 0.16))
    x_max = float(bounds.get("x_max", 0.66))
    y_min = float(bounds.get("y_min", 0.22))
    y_max = float(bounds.get("y_max", 0.68))

    penalty = 0.0
    if not (x_min <= nx <= x_max and y_min <= ny <= y_max):
        penalty += 100.0

    w, h = rgb.size
    px = min(w - 1, max(0, int(nx * w)))
    py = min(h - 1, max(0, int(ny * h)))

    rad = max(4, int(min(w, h) * 0.015))
    patch = rgb.crop((max(0, px - rad), max(0, py - rad), min(w, px + rad), min(h, py + rad)))
    st = ImageStat.Stat(patch)
    r, g, b = st.mean
    std_v = sum(st.stddev) / 3.0
    brightness = (r + g + b) / 3.0

    min_g = float(grass.get("min_g", 95))
    min_g_over_r = float(grass.get("min_g_over_r", 12))
    min_g_over_b = float(grass.get("min_g_over_b", 8))
    max_bright = float(grass.get("max_brightness", 195))

    if r > g + 8:
        penalty += 60.0
    if g < min_g or brightness < 75.0 or brightness > max_bright:
        penalty += 35.0
    if (g - r) < min_g_over_r or (g - b) < min_g_over_b:
        penalty += 25.0
    if std_v > 36.0:
        penalty += 20.0

    return penalty


def pick_rule_compliant_deploy_spot(rgb: Image.Image, detection: dict, step_idx: int) -> tuple[str, float, float]:
    rules = load_coc_rules()
    elems = detection.get("elements") or []
    if elems:
        el = elems[step_idx % len(elems)]
        ref_x = float(el.get("x", 0.35))
        ref_y = float(el.get("y", 0.42))
    else:
        _, ref_x, ref_y = CANDIDATE_DEPLOY_SPOTS[step_idx % len(CANDIDATE_DEPLOY_SPOTS)]

    ranked = []
    for name, sx, sy in CANDIDATE_DEPLOY_SPOTS:
        dist = ((sx - ref_x) ** 2 + (sy - ref_y) ** 2) ** 0.5
        pen = _spot_rule_score(rgb, sx, sy, rules)
        ranked.append((pen + dist * 15.0, name, sx, sy))

    ranked.sort(key=lambda item: item[0])
    _, best_name, best_x, best_y = ranked[0]
    return best_name, best_x, best_y


def detect_elements_from_image(image_bytes: bytes, label: str = "frame.png") -> dict:
    bank = _load_reference_bank()
    ref_samples = bank.get("region_samples") or []

    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        overall_bright = round(sum(ImageStat.Stat(rgb).mean) / 3, 1)
        phase = classify_match_phase(rgb)
        ready_cards = detect_ready_cards(rgb)

        x0, y0 = int(w * 0.16), int(h * 0.22)
        x1, y1 = int(w * 0.66), int(h * 0.68)
        cols, rows = 4, 3
        cw = max(8, (x1 - x0) // cols)
        ch = max(8, (y1 - y0) // rows)

        candidates = []
        for r in range(rows):
            for c in range(cols):
                px0 = x0 + c * cw
                py0 = y0 + r * ch
                px1 = min(x1, px0 + cw)
                py1 = min(y1, py0 + ch)
                patch = rgb.crop((px0, py0, px1, py1))
                feat = _patch_features(patch)

                best_ref_label = None
                best_sim = 0.0
                for smp in ref_samples:
                    sim = _feature_similarity(feat, smp.get("features") or {})
                    if sim > best_sim:
                        best_sim = sim
                        best_ref_label = smp.get("region_label")

                non_grass = max(0.0, ((feat["r"] + feat["b"]) * 0.5) - feat["g"])
                score = round(feat["edge"] * 0.7 + feat["color_std"] * 0.4 + non_grass * 0.5 + best_sim * 25.0, 2)

                nx = round(((px0 + px1) * 0.5) / max(1, w), 3)
                ny = round(((py0 + py1) * 0.5) / max(1, h), 3)
                element_name = (
                    f"{best_ref_label} ({round(best_sim * 100)}%)"
                    if best_ref_label and best_sim >= 0.72
                    else f"Sector R{r + 1}C{c + 1}"
                )
                candidates.append({
                    "id": f"el_{len(candidates) + 1}",
                    "name": element_name,
                    "cell": f"R{r + 1}C{c + 1}",
                    "x": nx,
                    "y": ny,
                    "radius": round(max(0.045, min(0.08, (min(cw, ch) * 0.42) / max(1, min(w, h)))), 3),
                    "edge": feat["edge"],
                    "ref_match": round(best_sim, 2),
                    "score": score,
                })

        candidates.sort(key=lambda item: item["score"], reverse=True)
        top_elements = []
        for idx, item in enumerate(candidates[:4], start=1):
            item["id"] = f"el_{idx}"
            top_elements.append(item)

    return {
        "image_name": label,
        "phase": phase,
        "ready_cards": ready_cards,
        "width": w,
        "height": h,
        "size_kb": round(len(image_bytes) / 1024, 1),
        "brightness": overall_bright,
        "reference_images_used": bank.get("images_indexed", 0),
        "element_count": len(top_elements),
        "elements": top_elements,
    }


def render_detected_overlay(image_path: Path, elements: list[dict], out_path: Path, mode_label: str = "SCOUT") -> str:
    with Image.open(image_path) as img:
        canvas = img.convert("RGBA")
    w, h = canvas.size
    hud = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(hud)

    s = max(0.7, min(1.3, min(w, h) / 420.0))
    font_s = _load_pil_font(max(9, int(round(10 * s))), bold=True)

    pill_w = min(w - 20, max(145, int(round(175 * s))))
    pill_h = max(18, int(round(20 * s)))
    px0 = (w - pill_w) // 2
    py0 = 6
    draw.rounded_rectangle((px0, py0, px0 + pill_w, py0 + pill_h), radius=6, fill=(52, 26, 10, 230), outline=(224, 158, 29, 255), width=1)
    draw.text((px0 + 8, py0 + 3), f"S.C.O.U.T. · {mode_label} · {len(elements)} EL", fill=(255, 228, 117, 255), font=font_s)

    placed: list[tuple[int, int, int, int]] = [(px0 - 4, py0 - 2, px0 + pill_w + 4, py0 + pill_h + 4)]
    max_y_allowed = int(h * 0.70)

    for el in elements:
        cx = int(float(el.get("x", 0.5)) * w)
        cy = min(max_y_allowed - 14, max(py0 + pill_h + 14, int(float(el.get("y", 0.45)) * h)))
        r = max(12, int(float(el.get("radius", 0.06)) * min(w, h)))
        rw = max(2, int(round(2.5 * s)))

        draw.ellipse((cx - r - 1, cy - r - 1, cx + r + 1, cy + r + 1), outline=(20, 9, 3, 220), width=rw + 1)
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(230, 57, 70, 245), width=rw)

        short_name = str(el.get("name", "Target")).split("(")[0].strip()
        tag_text = f"{el.get('id', 'el')}: {short_name}"
        bb = draw.textbbox((0, 0), tag_text, font=font_s)
        tw, th_px = bb[2] - bb[0], bb[3] - bb[1]
        pw, ph = tw + 10, th_px + 4

        candidates = [
            (cx + r + 4, cy - ph // 2),
            (cx - r - pw - 4, cy - ph // 2),
            (cx - pw // 2, cy - r - ph - 4),
            (cx - pw // 2, cy + r + 4),
        ]
        chosen = None
        for cand_x, cand_y in candidates:
            lx = min(w - pw - 6, max(6, cand_x))
            ly = min(max_y_allowed - ph, max(py0 + pill_h + 6, cand_y))
            box = (lx, ly, lx + pw, ly + ph)
            if not any(not (box[2] + 4 < prev[0] or prev[2] + 4 < box[0] or box[3] + 4 < prev[1] or prev[3] + 4 < box[1]) for prev in placed):
                chosen = box
                break
        if chosen is None:
            lx = min(w - pw - 6, max(6, cx + r + 4))
            ly = min(max_y_allowed - ph, max(py0 + pill_h + 6, cy - ph // 2))
            chosen = (lx, ly, lx + pw, ly + ph)

        placed.append(chosen)
        lx, ly, rx, by = chosen
        draw.line((cx, cy, (lx + rx) // 2, (ly + by) // 2), fill=(255, 228, 117, 190), width=1)
        draw.rounded_rectangle((lx, ly, rx, by), radius=4, fill=(52, 26, 10, 235), outline=(224, 158, 29, 255), width=1)
        draw.text((lx + 5, ly + 2), tag_text, fill=(255, 246, 225, 255), font=font_s)

    Image.alpha_composite(canvas, hud).convert("RGB").save(out_path)
    return str(out_path)


def decide_from_elements_json(detection_json: dict, goal: str = "attack", notes: str = "") -> dict:
    rules = load_coc_rules()
    card_roles = load_card_roles()
    elems = detection_json.get("elements") or []
    profile = load_local_player_profile()
    summary_items = ", ".join(f"{e['id']}={e['name']}@{e['cell']}" for e in elems)
    profile_str = json.dumps(profile) if profile else "None"

    prompt_body = (
        f"CoC Rules: {_rules_text(rules)}. "
        f"Card Roles: {json.dumps(card_roles.get('roles') or {})}. "
        f"Image={detection_json.get('image_name')} ({detection_json.get('width')}x{detection_json.get('height')}). "
        f"Detected elements: {summary_items}. Local player profile: {profile_str}. Notes: {notes or 'None'}."
    )

    if goal == "upgrade":
        sys_p = (
            "You are S.C.O.U.T. Home Village upgrade advisor for Clash of Clans. Follow the CoC rules provided "
            "and use ONLY the detected elements, local player profile, and notes. Give 3 concise upgrade steps."
        )
        idle_b = (profile.get("builders") or {}).get("idle", "available")
        th_lvl = profile.get("townHallLevel", "current")
        fallback = (
            f"Upgrade plan (TH{th_lvl}, {idle_b} idle builders): "
            "1) Assign idle builders to core offense/army & high-value structures first; "
            "2) Balance Gold and Elixir upgrades using your local resource pool; "
            "3) Stagger build timers so builders don't finish simultaneously."
        )
    else:
        sys_p = (
            "You are S.C.O.U.T. Clash of Clans battle tactician. Strictly obey the CoC deployment rules and card roles "
            "(deploy on open grass edges inside playfield bounds, never in red zones, forest, or prep phase). "
            "Give concise steps toward a 100% clear."
        )
        e1 = elems[0] if elems else {"cell": "outer-left", "name": "Outer Edge"}
        fallback = (
            f"100% clear plan ({detection_json.get('image_name')}): "
            f"Use funnel/push cards on open grass along the outer edge near {e1['name']}, then use heroes/spells "
            "on remaining defenses without placing troops in red/blocked zones."
        )

    llm_out = ollama_chat(sys_p, prompt_body, timeout=10)
    return {
        "goal": goal,
        "rules_loaded": True,
        "card_roles_loaded": True,
        "llm_used": bool(llm_out),
        "player_profile_loaded": bool(profile),
        "plan": llm_out or fallback,
        "input_elements_count": len(elems),
    }


def instant_live_move(
    image_bytes: bytes,
    label: str = "live_frame.png",
    prev_sig: list[int] | None = None,
    goal: str = "attack",
    diff_threshold: float = 5.5,
    step_idx: int = 0,
) -> dict:
    t0 = time.perf_counter()
    rules = load_coc_rules()
    with Image.open(io.BytesIO(image_bytes)) as img:
        rgb = img.convert("RGB")
        phase = classify_match_phase(rgb)
        ready_cards = detect_ready_cards(rgb)
        detection = detect_elements_from_image(image_bytes, label)
        slot_id = ready_cards[step_idx % len(ready_cards)] if ready_cards else None
        spot, tx, ty = pick_rule_compliant_deploy_spot(rgb, detection, step_idx)

    curr_sig = playfield_signature(image_bytes)
    diff = frame_diff_score(prev_sig, curr_sig)

    if phase == "result":
        return {
            "sig": curr_sig,
            "diff": round(diff, 2),
            "phase": "result",
            "action": "MATCH RESULT",
            "card_slot": None,
            "spot": None,
            "target_xy": None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    if phase != "attack":
        return {
            "sig": curr_sig,
            "diff": round(diff, 2),
            "phase": phase,
            "action": "NOT IN BATTLE",
            "card_slot": None,
            "spot": None,
            "target_xy": None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    if prev_sig is not None and diff < diff_threshold:
        return {
            "sig": curr_sig,
            "diff": round(diff, 2),
            "phase": phase,
            "action": "HOLD",
            "card_slot": None,
            "spot": None,
            "target_xy": None,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    if slot_id is None:
        return {
            "sig": curr_sig,
            "diff": round(diff, 2),
            "phase": phase,
            "action": "HOLD",
            "card_slot": None,
            "spot": spot,
            "target_xy": (tx, ty),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
            "detection": detection,
        }

    slot_tag, _, _ = ALL_CARD_ANCHORS.get(slot_id, (f"SLOT-{slot_id}", 0.142, 0.735))
    role_key, role_use = describe_slot_role(slot_id)
    llm_call = ollama_chat(
        f"You are a CoC attack co-pilot. Rules: {_rules_text(rules)} Role use: {role_use} "
        "Reply in ONE short phrase (max 6 words) naming the slot/role and valid open grass edge.",
        f"Ready {slot_tag} ({role_key}), valid open grass spot {spot} for 100% clear.",
        timeout=4,
    )
    short_callout = (llm_call.splitlines()[0].strip()[:48] if llm_call else f"{slot_tag} ({role_key}) -> {spot}")

    return {
        "sig": curr_sig,
        "diff": round(diff, 2),
        "phase": phase,
        "action": short_callout,
        "card_slot": slot_id,
        "slot_label": slot_tag,
        "role_key": role_key,
        "role_use": role_use,
        "spot": spot,
        "target_xy": (tx, ty),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "detection": detection,
    }


def run_full_pipeline(image_path: str, goal: str = "attack", notes: str = "") -> dict:
    src = Path(image_path)
    if not src.exists():
        raise FileNotFoundError(f"Image not found: {src}")

    raw_bytes = src.read_bytes()
    detection = detect_elements_from_image(raw_bytes, src.name)
    decision = decide_from_elements_json(detection, goal=goal, notes=notes)

    overlay_path = render_detected_overlay(
        src,
        detection["elements"],
        ROOT / "scout_overlay_local.png",
        mode_label="UPGRADE" if goal == "upgrade" else "ATTACK",
    )

    war_room = {
        "mode": "offline-local",
        "goal": goal,
        "model": MODEL_NAME,
        "source_image": str(src),
        "overlay_path": overlay_path,
        "detected_elements_json": detection,
        "strategy_and_recommendations": decision,
    }
    (ROOT / "integrated_war_room.json").write_text(json.dumps(war_room, indent=2), encoding="utf-8")
    return war_room


def _rr(x0: int, y0: int, x1: int, y1: int, r: int) -> list[float]:
    r = min(r, max(2, (x1 - x0) // 2), max(2, (y1 - y0) // 2))
    return [
        x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
        x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
        x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
    ]


class EdgeHudButton(tk.Canvas):
    def __init__(self, parent, text: str, command, style: str = "wood", w: int = 120, h: int = 40):
        super().__init__(parent, width=w, height=h, bg=parent.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.text = text
        self.command = command
        self.style = style
        self.w = w
        self.h = h
        self._draw(False)
        self.bind("<ButtonPress-1>", lambda _e: self._draw(True))
        self.bind("<ButtonRelease-1>", self._release)

    def set_text(self, val: str):
        self.text = val
        self._draw(False)

    def _release(self, _e):
        self._draw(False)
        if callable(self.command):
            self.command()

    def _draw(self, pressed: bool):
        self.delete("all")
        dy = 2 if pressed else 0
        if self.style == "battle":
            fill = HUD["atk_bot"] if pressed else HUD["atk_top"]
            hi = HUD["gold_hi"]
            fg = HUD["cream"]
        else:
            fill = HUD["wood_dark"] if pressed else HUD["wood"]
            hi = HUD["gold"]
            fg = HUD["gold_hi"]

        if not pressed:
            self.create_polygon(_rr(3, 5, self.w - 1, self.h, 9), smooth=True, fill=HUD["edge"], outline="")
        self.create_polygon(_rr(1, 1 + dy, self.w - 3, self.h - 2 + dy, 9), smooth=True, fill=fill, outline=HUD["edge"], width=2)
        self.create_line(9, 4 + dy, self.w - 11, 4 + dy, fill=hi, width=2)
        self.create_text((self.w - 2) // 2 + 1, (self.h - 1) // 2 + dy + 1, text=self.text, fill=HUD["edge"], font=("Segoe UI", 9, "bold"))
        self.create_text((self.w - 2) // 2, (self.h - 1) // 2 + dy, text=self.text, fill=fg, font=("Segoe UI", 9, "bold"))


class SmoothCardToSpotOverlay(tk.Toplevel):
    CHROMA = "#ff00ff"

    def __init__(self, parent, on_return_dialog):
        super().__init__(parent)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=self.CHROMA)
        self.on_return_dialog = on_return_dialog

        try:
            self.wm_attributes("-transparentcolor", self.CHROMA)
        except tk.TclError:
            pass

        sw = max(800, self.winfo_screenwidth())
        sh = max(600, self.winfo_screenheight())
        self.sw = sw
        self.sh = sh
        self.geometry(f"{sw}x{sh}+0+0")

        self.cv = tk.Canvas(self, width=sw, height=sh, bg=self.CHROMA, highlightthickness=0, bd=0)
        self.cv.pack(fill=tk.BOTH, expand=True)

        self._anim_job = None
        self._start_xy = (int(sw * 0.545), int(sh * 0.735))
        self._end_xy = (int(sw * 0.27), int(sh * 0.28))
        self._slot_label = "SPELL-TOP"
        self._role_key = "spell"
        self._spot = "OPEN-TOP-LEFT"
        self._progress = 0.0

    def _slot_top_edge_xy(self, slot_id: int) -> tuple[str, int, int]:
        label, fx, fy = ALL_CARD_ANCHORS.get(slot_id, ("SLOT-1", 0.142, 0.735))
        return label, int(self.sw * fx), int(self.sh * fy)

    def _spot_target_xy(self, spot: str, target_xy: tuple[float, float] | None = None) -> tuple[int, int]:
        if target_xy and len(target_xy) == 2:
            return int(self.sw * target_xy[0]), int(self.sh * target_xy[1])
        mapping = {name: (fx, fy) for name, fx, fy in CANDIDATE_DEPLOY_SPOTS}
        fx, fy = mapping.get(spot.upper(), (0.27, 0.28))
        return int(self.sw * fx), int(self.sh * fy)

    def start_flow(self, slot_id: int, spot: str, target_xy: tuple[float, float] | None = None, role_key: str = "main_push_troop"):
        if self._anim_job:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        label, sx, sy = self._slot_top_edge_xy(slot_id)
        self._slot_label = label
        self._role_key = role_key
        self._spot = spot
        self._start_xy = (sx, sy)
        self._end_xy = self._spot_target_xy(spot, target_xy)
        self._progress = 0.0
        self.deiconify()
        self.attributes("-topmost", True)
        self._draw_frame(0.0)
        self._anim_job = self.after(300, self._step_anim)

    def _step_anim(self):
        if not self.winfo_exists() or self.state() != "normal":
            return
        self._progress = min(1.0, self._progress + 0.055)
        t = self._progress
        ease = t * t * (3.0 - 2.0 * t)
        self._draw_frame(ease)
        if self._progress < 1.0:
            self._anim_job = self.after(18, self._step_anim)

    def _path_point(self, t: float) -> tuple[float, float]:
        x0, y0 = self._start_xy
        x2, y2 = self._end_xy
        cx = (x0 + x2) * 0.5
        cy = min(y0, y2) - 55
        u = 1.0 - t
        px = u * u * x0 + 2 * u * t * cx + t * t * x2
        py = u * u * y0 + 2 * u * t * cy + t * t * y2
        return px, py

    def _draw_frame(self, t: float = 0.0):
        self.cv.delete("all")
        x0, y0 = self._start_xy
        x2, y2 = self._end_xy
        px, py = self._path_point(t)

        pts = []
        steps = 24
        for i in range(steps + 1):
            st = i / float(steps)
            qx, qy = self._path_point(st)
            pts.extend([qx, qy])
        if len(pts) >= 4:
            self.cv.create_line(pts, smooth=True, fill=HUD["edge"], width=7)
            self.cv.create_line(pts, smooth=True, fill=HUD["gold_hi"], width=3, dash=(10, 6))

        self.cv.create_oval(x0 - 9, y0 - 9, x0 + 9, y0 + 9, fill=HUD["atk_top"], outline=HUD["edge"], width=2)
        self.cv.create_text(x0, y0 - 22, text=f"{self._slot_label} ({self._role_key})", fill=HUD["gold_hi"], font=("Segoe UI", 9, "bold"))

        self.cv.create_oval(x2 - 22, y2 - 22, x2 + 22, y2 + 22, outline=HUD["edge"], width=5)
        self.cv.create_oval(x2 - 22, y2 - 22, x2 + 22, y2 + 22, outline=HUD["gold_hi"], width=2)
        self.cv.create_text(x2, y2 - 34, text=self._spot, fill=HUD["cream"], font=("Segoe UI", 9, "bold"))

        t_next = min(1.0, t + 0.06)
        nx, ny = self._path_point(t_next)
        dx, dy = nx - px, ny - py
        if abs(dx) < 0.5 and abs(dy) < 0.5:
            dx, dy = x2 - x0, y2 - y0
        length = max(1.0, (dx * dx + dy * dy) ** 0.5)
        ux, uy = dx / length, dy / length
        perp_x, perp_y = -uy, ux

        tip_x, tip_y = px + ux * 20, py + uy * 20
        base_x, base_y = px - ux * 16, py - uy * 16
        wing_l = (px + ux * 4 + perp_x * 16, py + uy * 4 + perp_y * 16)
        wing_r = (px + ux * 4 - perp_x * 16, py + uy * 4 - perp_y * 16)
        shaft_l = (base_x + perp_x * 7, base_y + perp_y * 7)
        shaft_r = (base_x - perp_x * 7, base_y - perp_y * 7)
        neck_l = (px + ux * 4 + perp_x * 7, py + uy * 4 + perp_y * 7)
        neck_r = (px + ux * 4 - perp_x * 7, py + uy * 4 - perp_y * 7)

        arrow_poly = [
            tip_x, tip_y,
            wing_l[0], wing_l[1],
            neck_l[0], neck_l[1],
            shaft_l[0], shaft_l[1],
            shaft_r[0], shaft_r[1],
            neck_r[0], neck_r[1],
            wing_r[0], wing_r[1],
        ]
        self.cv.create_polygon(arrow_poly, fill=HUD["atk_top"], outline=HUD["edge"], width=3)


class ScoutEffortlessGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"S.C.O.U.T. · Offline Clash HUD ({MODEL_NAME})")
        self.root.geometry("780x440")
        self.root.configure(bg=HUD["canvas_bg"])

        self.current_image: Path | None = None
        self.prev_sig: list[int] | None = None
        self.goal: str = "attack"
        self.step_idx: int = 0
        self.arrow_overlay: SmoothCardToSpotOverlay | None = None
        self.auto_grab = False
        self.busy = False
        self.status_lines: list[str] = [
            f"S.C.O.U.T. offline ready ({MODEL_NAME}) with coc_rules.json + card_roles.json.",
            "Uses ready slot's role dynamically -> valid grass edge; returns on match result.",
        ]

        self.canvas = tk.Canvas(root, bg=HUD["canvas_bg"], highlightthickness=0, bd=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._layout())

        self.btn_scout = EdgeHudButton(self.canvas, "⚔ Scout & Plan", self.on_upload_scout, style="battle", w=136, h=42)
        self.btn_mode = EdgeHudButton(self.canvas, "Mode: ATTACK", self.toggle_goal_mode, style="wood", w=122, h=40)
        self.btn_arrow = EdgeHudButton(self.canvas, "Arrow Path", self.toggle_arrow_overlay, style="wood", w=104, h=40)
        self.btn_move = EdgeHudButton(self.canvas, "Next Move", self.on_instant_move, style="wood", w=104, h=40)
        self.btn_grab = EdgeHudButton(self.canvas, "Live Stream (2s)", self.toggle_live_grab, style="wood", w=134, h=40)

        self.notes_var = tk.StringVar()
        self.notes_entry = tk.Entry(
            self.canvas,
            textvariable=self.notes_var,
            bg=HUD["cream"],
            fg=HUD["edge"],
            insertbackground=HUD["edge"],
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI", 9, "bold"),
        )
        self._layout()

    def bring_back_dialog(self):
        if self.arrow_overlay and self.arrow_overlay.winfo_exists():
            self.arrow_overlay.withdraw()
        self.root.deiconify()
        self.root.lift()
        self._layout()

    def show_attack_arrow(self, slot_id: int, spot: str, target_xy: tuple[float, float] | None = None, role_key: str = "main_push_troop"):
        self.root.withdraw()
        if not self.arrow_overlay or not self.arrow_overlay.winfo_exists():
            self.arrow_overlay = SmoothCardToSpotOverlay(self.root, on_return_dialog=self.bring_back_dialog)
        self.arrow_overlay.start_flow(slot_id, spot, target_xy, role_key=role_key)

    def toggle_arrow_overlay(self):
        if self.arrow_overlay and self.arrow_overlay.winfo_exists() and self.arrow_overlay.state() == "normal":
            self.bring_back_dialog()
        else:
            ready = [6, 11, 3, 1]
            spot, sx, sy = CANDIDATE_DEPLOY_SPOTS[self.step_idx % len(CANDIDATE_DEPLOY_SPOTS)]
            if self.current_image and self.current_image.exists():
                with Image.open(self.current_image) as im:
                    rgb = im.convert("RGB")
                    detected = detect_ready_cards(rgb)
                    if detected:
                        ready = detected
                    spot, sx, sy = pick_rule_compliant_deploy_spot(rgb, {}, self.step_idx)
            slot_id = ready[self.step_idx % len(ready)]
            role_key, _ = describe_slot_role(slot_id)
            self.step_idx += 1
            self.show_attack_arrow(slot_id, spot, (sx, sy), role_key=role_key)

    def toggle_goal_mode(self):
        self.goal = "upgrade" if self.goal == "attack" else "attack"
        self.btn_mode.set_text("Mode: UPGRADE" if self.goal == "upgrade" else "Mode: ATTACK")
        self.log(f"Switched mode -> {self.goal.upper()}")

    def _layout(self):
        self.canvas.delete("hud")
        w = max(620, self.canvas.winfo_width())
        h = max(340, self.canvas.winfo_height())

        self.canvas.create_polygon(_rr(12, 10, 225, 46, 9), smooth=True, fill=HUD["wood"], outline=HUD["edge"], width=2, tags="hud")
        self.canvas.create_line(20, 13, 217, 13, fill=HUD["gold"], width=2, tags="hud")
        self.canvas.create_text(24, 28, anchor="w", text=f"★ S.C.O.U.T. · {self.goal.upper()}", fill=HUD["gold_hi"], font=("Segoe UI", 9, "bold"), tags="hud")

        rx0, ry0, rx1, ry1 = w - 196, 10, w - 12, 46
        self.canvas.create_polygon(_rr(rx0, ry0, rx1, ry1, 9), smooth=True, fill=HUD["wood"], outline=HUD["edge"], width=2, tags="hud")
        self.canvas.create_line(rx0 + 8, ry0 + 3, rx1 - 8, ry0 + 3, fill=HUD["gold"], width=2, tags="hud")
        self.canvas.create_rectangle(rx0 + 10, ry0 + 9, rx0 + 132, ry0 + 17, fill=HUD["edge"], outline="", tags="hud")
        self.canvas.create_rectangle(rx0 + 11, ry0 + 10, rx0 + 105, ry0 + 16, fill=HUD["gold_bar"], outline="", tags="hud")
        self.canvas.create_rectangle(rx0 + 10, ry0 + 20, rx0 + 132, ry0 + 28, fill=HUD["edge"], outline="", tags="hud")
        self.canvas.create_rectangle(rx0 + 11, ry0 + 21, rx0 + 88, ry0 + 27, fill=HUD["elixir_bar"], outline="", tags="hud")
        self.canvas.create_text(rx1 - 32, ry0 + 18, text="1.5 GB", fill=HUD["gold_hi"], font=("Segoe UI", 8, "bold"), tags="hud")

        bottom_y = h - 56
        card_x0, card_y0, card_x1, card_y1 = 18, 56, w - 18, bottom_y - 10
        self.canvas.create_polygon(_rr(card_x0, card_y0, card_x1, card_y1, 12), smooth=True, fill=HUD["wood"], outline=HUD["edge"], width=3, tags="hud")
        self.canvas.create_polygon(_rr(card_x0 + 5, card_y0 + 5, card_x1 - 5, card_y1 - 5, 9), smooth=True, fill=HUD["wood_dark"], outline=HUD["gold"], width=2, tags="hud")

        notes_w = max(260, (card_x1 - card_x0) - 36)
        self.canvas.create_rectangle(card_x0 + 16, card_y0 + 12, card_x0 + 20 + notes_w, card_y0 + 36, fill=HUD["cream"], outline=HUD["gold"], width=2, tags="hud")
        self.canvas.create_window(card_x0 + 18, card_y0 + 14, anchor="nw", width=notes_w, height=20, window=self.notes_entry)

        ty = card_y0 + 44
        for line in self.status_lines[-7:]:
            if ty > card_y1 - 18:
                break
            self.canvas.create_text(card_x0 + 20, ty, anchor="nw", text=line[:118], fill=HUD["cream"], font=("Segoe UI", 9, "bold"), tags="hud")
            ty += 21

        self.canvas.create_window(14, h - 52, anchor="nw", window=self.btn_scout)
        right_w = 122 + 8 + 104 + 8 + 104 + 8 + 134
        rg_x = max(164, w - 14 - right_w)
        self.canvas.create_window(rg_x, h - 51, anchor="nw", window=self.btn_mode)
        self.canvas.create_window(rg_x + 130, h - 51, anchor="nw", window=self.btn_arrow)
        self.canvas.create_window(rg_x + 242, h - 51, anchor="nw", window=self.btn_move)
        self.canvas.create_window(rg_x + 354, h - 51, anchor="nw", window=self.btn_grab)

    def log(self, msg: str):
        for chunk in str(msg).splitlines():
            clean = chunk.strip()
            if clean:
                self.status_lines.append(clean)
        self._layout()

    def on_upload_scout(self):
        chosen = filedialog.askopenfilename(
            title="Choose Clash of Clans Screenshot",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp"), ("All files", "*.*")],
        )
        if not chosen:
            return
        self.current_image = Path(chosen)
        self.prev_sig = None
        self.step_idx = 0
        notes = self.notes_var.get().strip()
        goal = self.goal
        self.log(f"Scanning {self.current_image.name} ({goal}) with CoC rules & card roles...")

        def worker():
            try:
                res = run_full_pipeline(str(self.current_image), goal=goal, notes=notes)
                self.root.after(0, lambda: self._after_scout(res))
            except Exception as exc:
                self.root.after(0, lambda: self.log(f"ERR: {exc}"))

        threading.Thread(target=worker, daemon=True).start()

    def _after_scout(self, res: dict):
        det = res["detected_elements_json"]
        st = res["strategy_and_recommendations"]
        plan = st["plan"]
        llm_tag = "LLM" if st.get("llm_used") else "RULE"
        self.log(f"[{llm_tag}] Ready slots: {det.get('ready_cards')} -> integrated_war_room.json")
        self.log(plan[:135])

    def _apply_live_result(self, out: dict):
        phase = out.get("phase", "non_game")
        action = out.get("action", "HOLD")
        ms = out.get("elapsed_ms", 0)
        diff = out.get("diff", 0)

        if phase == "result" or action.strip().upper() == "MATCH RESULT":
            self.bring_back_dialog()
            self.log(f"[{ms}ms] Match result detected -> returned to S.C.O.U.T. dialog box.")
            return

        if phase != "attack":
            self.bring_back_dialog()
            self.log(f"[{ms}ms] Outside active battle ({phase}) -> dialog active.")
            return

        if action.strip().upper() == "HOLD":
            self.log(f"[{ms}ms | d={diff}] HOLD")
            return

        self.step_idx += 1
        slot_id = out.get("card_slot")
        slot_label = out.get("slot_label") or f"SLOT-{slot_id}"
        role_key = out.get("role_key") or "main_push_troop"
        spot = out.get("spot") or "OPEN-TOP-LEFT"
        target_xy = out.get("target_xy")
        if not slot_id:
            self.log(f"[{ms}ms | d={diff}] HOLD (no ready slot)")
            return
        self.log(f"[{ms}ms | d={diff}] {slot_label} [{role_key}] -> {spot}")
        if self.goal == "attack":
            self.show_attack_arrow(slot_id, spot, target_xy, role_key=role_key)

    def on_instant_move(self, raw_bytes: bytes | None = None, label: str | None = None):
        if self.busy:
            return
        if raw_bytes is None:
            if not self.current_image or not self.current_image.exists():
                self.log("Pick an image or start Live Stream (2s) first.")
                return
            raw_bytes = self.current_image.read_bytes()
            label = self.current_image.name
        goal = self.goal
        step = self.step_idx
        self.busy = True

        def worker():
            try:
                out = instant_live_move(
                    raw_bytes,
                    label=label or "frame.png",
                    prev_sig=self.prev_sig,
                    goal=goal,
                    step_idx=step,
                )
                self.prev_sig = out["sig"]
                self.root.after(0, lambda: self._apply_live_result(out))
            finally:
                self.root.after(0, lambda: setattr(self, "busy", False))

        threading.Thread(target=worker, daemon=True).start()

    def toggle_live_grab(self):
        self.auto_grab = not self.auto_grab
        self.btn_grab.set_text("Stop Stream" if self.auto_grab else "Live Stream (2s)")
        self.log(f"Live Stream {'ON' if self.auto_grab else 'OFF'}")
        if self.auto_grab:
            self._grab_loop()

    def _grab_loop(self):
        if not self.auto_grab:
            return
        try:
            was_dialog_visible = bool(self.root.state() == "normal")
            was_arrow_visible = bool(self.arrow_overlay and self.arrow_overlay.winfo_exists() and self.arrow_overlay.state() == "normal")
            if was_dialog_visible:
                self.root.withdraw()
            if was_arrow_visible:
                self.arrow_overlay.withdraw()
            self.root.update_idletasks()
            snap_img = ImageGrab.grab()
            if was_arrow_visible:
                self.arrow_overlay.deiconify()
                self.arrow_overlay.attributes("-topmost", True)
            elif was_dialog_visible:
                self.root.deiconify()

            buf = io.BytesIO()
            snap_img.save(buf, format="PNG")
            self.on_instant_move(raw_bytes=buf.getvalue(), label="live_screen.png")
        except Exception as exc:
            self.bring_back_dialog()
            self.log(f"Stream err: {exc}")
        self.root.after(2000, self._grab_loop)


def main():
    parser = argparse.ArgumentParser(description="S.C.O.U.T. CoC-rule & card-role grounded element scanner & arrow HUD")
    parser.add_argument("--build-refs", metavar="DIR", help="Index local reference images from directory into scout_reference_bank.json")
    parser.add_argument("--cli-scout", metavar="IMAGE", help="Scan image -> JSON -> strategy/upgrade plan")
    parser.add_argument("--goal", choices=["attack", "upgrade"], default="attack", help="attack tactics or home upgrade advice")
    parser.add_argument("--notes", default="", help="Optional notes for the planner")
    parser.add_argument("--instant-move", metavar="IMAGE", help="Run instant next-move callout on an image")
    args = parser.parse_args()

    if args.build_refs:
        bank = build_reference_bank_from_dir(Path(args.build_refs))
        print(f"Indexed {bank['images_indexed']} images ({len(bank['region_samples'])} region samples) -> {REF_BANK_PATH}")
        return

    if args.instant_move:
        p = Path(args.instant_move)
        res = instant_live_move(p.read_bytes(), label=p.name, prev_sig=None, goal=args.goal)
        print(f"[{res['elapsed_ms']}ms] {res['action']}")
        return

    if args.cli_scout:
        res = run_full_pipeline(args.cli_scout, goal=args.goal, notes=args.notes)
        print("Elements JSON:", json.dumps(res["detected_elements_json"], indent=2))
        print("\nPlan:\n", res["strategy_and_recommendations"]["plan"])
        print("Overlay:", res["overlay_path"])
        return

    root = tk.Tk()
    ScoutEffortlessGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
