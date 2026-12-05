import argparse
import hashlib
import json
import os
import urllib.error
import urllib.request

try:
    from PIL import Image, ImageStat
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WAR_ROOM_PATH = os.path.join(BASE_DIR, "integrated_war_room.json")
BRANCH_DIR = os.path.join(BASE_DIR, "branch_copies")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
LOCAL_MODEL = os.getenv("SCOUT_LOCAL_MODEL", "qwen2.5:1.5b")


def load_war_room_summary() -> str:
    if not os.path.isfile(WAR_ROOM_PATH):
        return "No integrated_war_room.json found."
    try:
        with open(WAR_ROOM_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            keys = ", ".join(list(data.keys())[:10])
            return f"War room keys: {keys}"
        return f"War room entries: {len(data) if isinstance(data, list) else 'loaded'}"
    except Exception as exc:
        return f"Could not parse integrated_war_room.json ({exc})"


def list_branches() -> list[str]:
    if not os.path.isdir(BRANCH_DIR):
        return []
    return sorted(
        name for name in os.listdir(BRANCH_DIR)
        if os.path.isdir(os.path.join(BRANCH_DIR, name))
    )


def ask_ollama(system_prompt: str, user_prompt: str, timeout: int = 20) -> str | None:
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
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
            content = ((raw.get("message") or {}).get("content") or "").strip()
            return content or None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def inspect_image(path: str) -> dict:
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()[:12]
    info = {
        "path": path,
        "name": os.path.basename(path),
        "size_kb": round(os.path.getsize(path) / 1024, 1),
        "hash": digest,
        "width": None,
        "height": None,
        "brightness": None,
    }
    if HAS_PIL:
        with Image.open(path) as img:
            rgb = img.convert("RGB")
            info["width"], info["height"] = img.size
            info["brightness"] = round(sum(ImageStat.Stat(rgb).mean) / 3, 1)
    return info


def run_scout(image_path: str, notes: str = "") -> str:
    if not os.path.isfile(image_path):
        return f"Image not found: {image_path}"
    info = inspect_image(image_path)
    branches = ", ".join(list_branches()) or "none"
    war_summary = load_war_room_summary()

    sys_p = (
        "You are S.C.O.U.T., a Clash of Clans tactical scout. Give concise sections:\n"
        "- Core & Key Defenses\n- Funneling & Entry\n- Spells & Heroes\n- Caveats\n"
        "Never state unseen traps as facts."
    )
    usr_p = (
        f"Image: {info['name']} ({info['width']}x{info['height']}, {info['size_kb']} KB, "
        f"brightness={info['brightness']}). Branches: {branches}. {war_summary}. Notes: {notes or 'None'}."
    )
    llm_out = ask_ollama(sys_p, usr_p)
    if llm_out:
        return f"[{info['name']} | {info['width']}x{info['height']} | {info['size_kb']} KB]\n{llm_out}"

    return (
        f"[{info['name']} | {info['width']}x{info['height']} | {info['size_kb']} KB | Local Fallback]\n"
        "- Core & Key Defenses: Check Town Hall, Clan Castle perimeter, Infernos/Eagle/X-Bows, and Sweepers.\n"
        "- Funneling & Entry: Clear outer side trash first so main troops push straight into the core.\n"
        "- Spells & Heroes: Save wardens/hero abilities and freeze/rage for heavy core damage or Town Hall.\n"
        f"- Caveats: {notes or 'Confirm uncropped frame edges before committing main army.'}"
    )


def run_gate(image_path: str, state_file: str = ".scout_gate_hash") -> str:
    if not os.path.isfile(image_path):
        return f"Image not found: {image_path}"
    info = inspect_image(image_path)
    prev = ""
    if os.path.isfile(state_file):
        with open(state_file, "r", encoding="utf-8") as f:
            prev = f.read().strip()
    with open(state_file, "w", encoding="utf-8") as f:
        f.write(info["hash"])

    if info["hash"] == prev:
        return "HOLD"

    llm_out = ask_ollama(
        "You are S.C.O.U.T. live Clash of Clans co-pilot. Output ONE short spoken callout "
        "(max 12 words, plain text, no bullets). If no urgent shift, reply HOLD.",
        f"New frame {info['name']} ({info['width']}x{info['height']}). Give immediate callout.",
        timeout=12,
    )
    return llm_out.splitlines()[0][:100] if llm_out else "New frame: verify funneling, spells, and hero timing."


def main():
    parser = argparse.ArgumentParser(description="S.C.O.U.T. local runner aligned with scout repo")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scout = sub.add_parser("scout", help="Analyze a screenshot")
    p_scout.add_argument("image", help="Path to screenshot image")
    p_scout.add_argument("--notes", default="", help="Optional tactical notes")

    p_gate = sub.add_parser("gate", help="Run frame gate on an image")
    p_gate.add_argument("image", help="Path to frame image")

    p_info = sub.add_parser("status", help="Show detected branches and war room config")

    args = parser.parse_args()
    if args.cmd == "scout":
        print(run_scout(args.image, args.notes))
    elif args.cmd == "gate":
        print(run_gate(args.image))
    elif args.cmd == "status":
        print("Branches:", ", ".join(list_branches()))
        print(load_war_room_summary())


if __name__ == "__main__":
    main()
