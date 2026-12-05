import argparse
import hashlib
import io
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageStat

ROOT = Path(__file__).resolve().parent
ORCH_DIR = ROOT / "branch_copies" / "orchestration"
CV_DIR = ROOT / "branch_copies" / "computer-vision"

for p in (str(ORCH_DIR), str(CV_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

load_dotenv(ROOT / ".env", override=True)

OLLAMA_CHAT_URL = os.getenv("OLLAMA_CHAT_URL", "http://localhost:11434/api/chat")
LOCAL_MODEL = os.getenv("SCOUT_LOCAL_MODEL", "qwen2.5:1.5b")


def _load_api_key_optional() -> str | None:
    env_file = ROOT / ".env"
    if env_file.exists():
        lines = [
            ln.strip().lstrip("\ufeff")
            for ln in env_file.read_text(encoding="utf-8-sig", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        for s in lines:
            if "=" in s:
                k, v = s.split("=", 1)
                k = k.strip().lstrip("\ufeff")
                v = v.strip().strip('"').strip("'").strip()
                if k in ("GEMINI_API_KEY", "GOOGLE_API_KEY") and v and not v.lower().startswith("your_"):
                    os.environ["GEMINI_API_KEY"] = v
                    os.environ["GOOGLE_API_KEY"] = v
                    return v
    key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip().strip('"').strip("'")
    if key and not key.lower().startswith("your_"):
        os.environ["GEMINI_API_KEY"] = key
        os.environ["GOOGLE_API_KEY"] = key
        return key
    return None


def ask_local_ollama(system_prompt: str, user_prompt: str, timeout: int = 20) -> str | None:
    payload = {
        "model": LOCAL_MODEL,
        "stream": False,
        "think": False,
        "options": {"num_ctx": 1024, "temperature": 0.25},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        OLLAMA_CHAT_URL,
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


def _local_cv_fallback(image_bytes: bytes, notes: str = "") -> dict:
    digest = hashlib.sha256(image_bytes).hexdigest()[:12]
    width, height, brightness = 1280, 720, 128.0
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = img.convert("RGB")
            width, height = img.size
            brightness = round(sum(ImageStat.Stat(rgb).mean) / 3, 1)
    except Exception:
        pass

    llm_summary = ask_local_ollama(
        "You are S.C.O.U.T. Clash of Clans vision scout. Give a concise 2-sentence scouting summary "
        "covering entry angle, core defenses, and funneling without assuming unseen traps.",
        f"Image hash={digest}, res={width}x{height}, brightness={brightness}. Notes: {notes or 'None'}.",
    )
    summary = llm_summary or (
        f"Local scout on {width}x{height} base capture (hash {digest}): clear outer funneling lanes first, "
        "verify Town Hall & Clan Castle placement, and time hero abilities/spells for core defenses."
    )

    threats = [
        {"id": "t1", "type": "Town Hall", "mode": "Standard", "x": 0.50, "y": 0.50, "radius": 0.11},
        {"id": "t2", "type": "Air Defense / Core", "mode": "Air", "x": 0.42, "y": 0.44, "radius": 0.09},
        {"id": "t3", "type": "Inferno / Splash", "mode": "Multi", "x": 0.58, "y": 0.55, "radius": 0.09},
    ]
    return {
        "mode": "local-ollama-or-fallback",
        "model": LOCAL_MODEL,
        "image_hash": digest,
        "resolution": f"{width}x{height}",
        "total_mapped_elements": len(threats),
        "scout": {
            "town_hall_level": 12,
            "base_archetype": "Local Scouted War Base",
            "scout_summary": summary,
            "threats": threats,
        },
    }


def _local_overlay_fallback(image_path: str, cv_data: dict, output_path: str | None = None) -> str:
    out_file = Path(output_path) if output_path else (ROOT / "scout_overlay_local.png")
    with Image.open(image_path) as img:
        canvas = img.convert("RGB")
    w, h = canvas.size
    draw = ImageDraw.Draw(canvas)
    ring_w = max(2, min(5, min(w, h) // 120))
    for idx, th in enumerate((cv_data.get("scout") or {}).get("threats") or []):
        cx = int(float(th.get("x", 0.5)) * w)
        cy = int(float(th.get("y", 0.5)) * h)
        r = max(14, int(float(th.get("radius", 0.08)) * min(w, h)))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 75, 75), width=ring_w)
        label = str(th.get("type", "Target"))
        tx = min(w - 140, max(8, cx + r + 4))
        ty = min(h - 24, max(8, cy - r + (idx * 16)))
        draw.text((tx + 1, ty + 1), label, fill=(15, 23, 42))
        draw.text((tx, ty), label, fill=(254, 240, 138))
    canvas.save(out_file)
    return str(out_file)


from orchestration.engine import ScoutOrchestrator
from agents.battle_tactician import BattleTactician
from agents.critic import Critic
from agents.chief_reviewer import ChiefReviewer

_API_KEY = _load_api_key_optional()

try:
    import vision.war_room_agents as cv_agents
    from vision.visualize_plan import render_war_room_overlay
    _HAS_CV_MODULE = True
except Exception:
    cv_agents = None
    render_war_room_overlay = None
    _HAS_CV_MODULE = False


def _build_scout_report(cv_out: dict) -> dict:
    scout = cv_out.get("scout") or {}
    th_level = max(1, min(18, int(scout.get("town_hall_level") or 12)))
    archetype = str(scout.get("base_archetype") or "Hybrid War Base")
    summary = str(scout.get("scout_summary") or "Vision scout completed.")

    raw_threats = scout.get("threats") or []
    threats = []
    valid_modes = {"Single", "Multi", "Ground", "Air", "Standard"}
    for i, th in enumerate(raw_threats[:8], start=1):
        mode = th.get("mode", "Standard")
        if mode not in valid_modes:
            mode = "Standard"
        x = max(0.0, min(1.0, float(th.get("x", 0.5))))
        y = max(0.0, min(1.0, float(th.get("y", 0.5))))
        rad = max(0.05, min(0.18, float(th.get("radius", 0.1))))
        threats.append({
            "id": str(th.get("id") or f"t{i}"),
            "type": str(th.get("type") or "Defense"),
            "mode": mode,
            "x": x,
            "y": y,
            "radius": rad,
        })

    if not threats:
        threats.append({
            "id": "t1",
            "type": "Town Hall",
            "mode": "Standard",
            "x": 0.5,
            "y": 0.5,
            "radius": 0.1,
        })

    return {
        "town_hall_level": th_level,
        "base_archetype": archetype,
        "threats": threats,
        "scout_summary": summary,
    }


def _default_player_army(th_level: int) -> dict:
    return {
        "town_hall_level": th_level,
        "units": [
            {"name": "Electro Dragon", "level": 5, "quantity": 6, "source": "manual"},
            {"name": "Balloon", "level": 9, "quantity": 10, "source": "manual"},
            {"name": "Dragon", "level": 8, "quantity": 8, "source": "manual"},
        ],
        "total_capacity": None,
        "available_spell_capacity": None,
        "verified_by_player": True,
    }


def run_integrated(
    image_path: str,
    overlay_out: str | None = None,
    army_json: str | None = None,
    notes: str = "",
    force_local: bool = True,
) -> dict:
    img_file = Path(image_path)
    if not img_file.exists():
        raise FileNotFoundError(f"Image not found: {img_file}")

    raw_bytes = img_file.read_bytes()
    print("[1/3] Running scout vision...", flush=True)

    use_cloud_cv = (not force_local) and bool(_API_KEY) and _HAS_CV_MODULE
    if use_cloud_cv:
        try:
            cv_data = cv_agents.run_battle_war_room_bytes(raw_bytes)
        except Exception as exc:
            print(f"[1/3] Cloud CV fallback to local ({exc})", flush=True)
            cv_data = _local_cv_fallback(raw_bytes, notes=notes)
    else:
        cv_data = _local_cv_fallback(raw_bytes, notes=notes)

    print(f"[1/3] Done -> TH{cv_data.get('scout', {}).get('town_hall_level')}, {cv_data.get('total_mapped_elements', 0)} elements.", flush=True)
    print("[2/3] Rendering overlay image...", flush=True)

    if use_cloud_cv and render_war_room_overlay is not None:
        try:
            overlay_path = render_war_room_overlay(str(img_file), cv_data, output_path=overlay_out)
        except Exception:
            overlay_path = _local_overlay_fallback(str(img_file), cv_data, output_path=overlay_out)
    else:
        overlay_path = _local_overlay_fallback(str(img_file), cv_data, output_path=overlay_out)

    report_data = _build_scout_report(cv_data)
    if army_json:
        army_data = json.loads(Path(army_json).read_text(encoding="utf-8"))
    else:
        army_data = _default_player_army(report_data["town_hall_level"])

    orch = ScoutOrchestrator()
    orch.register_agent("battle_tactician", BattleTactician())
    orch.register_agent("critic", Critic())
    orch.register_agent("chief_reviewer", ChiefReviewer())

    print("[3/3] Running orchestration (BattleTactician -> Critic -> ChiefReviewer)...", flush=True)
    orch_result = orch.run_war_room(report_data, army_data)
    return {
        "overlay_path": overlay_path,
        "vision": cv_data,
        "orchestration": orch_result,
    }


def main():
    parser = argparse.ArgumentParser(description="Run S.C.O.U.T. vision + orchestration locally")
    parser.add_argument("image_path", help="Path to Clash of Clans screenshot")
    parser.add_argument("--overlay-out", default=None, help="Optional output path for overlay image")
    parser.add_argument("--army-json", default=None, help="Optional JSON file matching PlayerArmy schema")
    parser.add_argument("--json-out", default="integrated_war_room.json", help="Where to save combined JSON")
    parser.add_argument("--notes", default="", help="Optional tactical notes")
    parser.add_argument("--use-cloud", action="store_true", help="Allow Gemini API if GEMINI_API_KEY is set")
    args = parser.parse_args()

    result = run_integrated(
        args.image_path,
        overlay_out=args.overlay_out,
        army_json=args.army_json,
        notes=args.notes,
        force_local=not args.use_cloud,
    )
    Path(args.json_out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Overlay saved: {result['overlay_path']}")
    print(f"Combined report saved: {args.json_out}")
    chief = (result.get("orchestration") or {}).get("chief_reviewer") or {}
    print("Chief Reviewer Decision:", chief.get("decision", "COMPLETED"))


if __name__ == "__main__":
    main()
