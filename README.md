# S.C.O.U.T.
**Strategic Clash Operations & Upgrade Tactician**: a multi-agent AI war room for Clash of Clans.

Live app: https://scout-war-room.streamlit.app

## Problem
Clash of Clans asks for fast battle tactics and long-term village management. A single
chatbot can invent pathing, forget your troop levels, or bench a hero before war.

## How the problem statement is covered
| Requirement | Where |
|---|---|
| Scout threats from a screenshot | `vision/scout_analyzer.py` |
| Army, entry, funneling, spell timing, callouts | `agents/battle_tactician.py` |
| Critic challenges the plan, flags trap and pathing risks | `agents/critic.py` |
| Annotated blueprint | threat markers in `app.py` |
| Upgrade & Economy Agent, war-aware | `agents/upgrade_economy.py` |
| Chief Reviewer verification | `agents/chief_reviewer.py`, `verify_schedule` |
| Guidance over the game screen | `desktop/overlay.py` |
| Legal perimeter & deployment zone rules | `coc_rules.json` |
| Dynamic card readiness & role mapping | `card_roles.json` |

**Current limits:** the Critic reviews once; there is no multi-round debate. The overlay
uses screen-position and colour heuristics with a local model, separately from the web
agents. Village data is a demo sample. Trap positions are never known, only flagged as risks.

## Desktop overlay (training use)
```bash
pip install -r requirements.txt
ollama pull qwen2.5:1.5b
python desktop/overlay.py
```
Use it on recorded replays or video. Supercell bans unapproved software that gives an
unfair advantage. It does not click or type for you.

## Run it
```bash
pip install -r requirements.txt
cp .env.example .env      # add your GEMINI_API_KEY
streamlit run app.py
```
On Streamlit Community Cloud, add `GEMINI_API_KEY` under the app's Secrets.

## Deploy to Cloud Run
```bash
gcloud run deploy scout --source . --region asia-south1 --allow-unauthenticated \
  --set-secrets GEMINI_API_KEY=GEMINI_API_KEY:latest
```
Create the `GEMINI_API_KEY` secret in Secret Manager first.

## Test
```bash
pip install -r requirements-dev.txt
ruff check . && pytest --cov
```

## Security
- API key read from the environment, never committed
- Uploads limited to 8 MB and verified by file content
- Model output validated with Pydantic and escaped before display
- Detailed errors logged server-side only
- Path traversal checks via `Path.resolve()` and `is_relative_to()` (`security_guard.py`)
- Loopback restriction on plain `http://` model endpoints (`validate_local_or_https_url`) and `Image.MAX_IMAGE_PIXELS` decompression guard
- Pinned versions in `requirements.txt` and config template in `.env.example`

## Accessibility
- Visible keyboard focus outlines and reduced-motion support
- Detected threats listed as text as well as drawn on the image
- Images carry alternative text
- High-contrast text/panel palette (`#fff6e1` on `#2d1609`, `>12:1` contrast) and automatic return to the dialog box on match result or non-battle screens

## Efficiency
- Catalogue and village JSON cached until the file changes
- Images resized to WebP
- One shared model client path with retries and fallback
- Frame-diff signature gating (`playfield_signature` / `frame_diff_score`) to hold on unchanged frames
- HSV card-readiness check to skip greyed-out or `x0` slots

## Layout
`app.py` UI · `desktop/` overlay · `agents/` · `orchestration/` · `schemas/` · `scout_core/` data and security ·
`scout_ui/` theme · `vision/` · `tests/` · `coc_rules.json` · `card_roles.json` · `security_guard.py` · `SECURITY.md` · `.env.example` · `pyproject.toml`

Fan-made project, not endorsed by Supercell. See `ASSET_SOURCES.md` and
[Supercell's Fan Content Policy](https://supercell.com/en/fan-content-policy/).
## End-to-end flow
1. **Village & Upgrade Loop:** `data/village_state.json` -> `agents/upgrade_economy.py` (`plan_upgrades`) -> `agents/chief_reviewer.py` (`verify_schedule`) -> `app.py` (Strategy Lab & War Planner).
2. **Battle War Room Loop:** Base screenshot + `PlayerArmy` -> `vision/scout_analyzer.py` -> `orchestration/engine.py` (`ScoutOrchestrator`) running `BattleTactician` -> `Critic` -> `ChiefReviewer` -> `app.py` (Attack tab with threat overlay, objections, and final verdict).
3. **Human-in-the-loop boundary:** All outputs are advisory-only; no game client input or automated actions are performed.
