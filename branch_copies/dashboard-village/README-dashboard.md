# S.C.O.U.T. Dashboard

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Download the full local game-reference codex, icons and page scenery
# (units, spells, heroes, pets, equipment, buildings, defenses and environments)
python scripts/sync_game_codex.py

# Launch the dashboard
python -m streamlit run app.py
```

Open http://localhost:8501.

## Dashboard rooms

- **Command Centre** — peaceful village scenery, resource HUD, hero artwork, AI Coach, builder queue, laboratory, war radar and recommendations.
- **Base Intelligence** — builder workshop, resource balances, construction queue, research status, hero roster and Clan War calendar.
- **Hero Hall** — character showcase with player levels, upgrade state and equipped items only when supplied by the player.
- **Strategy Lab** — upgrade affordability, builder allocation and research capacity, evaluated only from supplied values.
- **Battle Intelligence** — war-room schedule that compares recorded hero completion times with recorded war start times.
- **Game Codex** — searchable collection library for troops, Super Troops, siege machines, heroes, pets, spells, hero equipment, defences, crafted defences, traps, buildings, Builder Base, Clan Capital, magic items and helpers.
- **AI Dispatches** — agent recommendations, evidence, confidence and player-approval boundaries.
- **Attack** — immersive war-arena scene, local target screenshot preview, troop quantity planner, spell selection, hero deployment, attack-specific dispatch slot and after-action history when supplied. Army drafts are stored only in the Streamlit session and are not sent to the game.

## Typography

S.C.O.U.T. uses a game-inspired open-font stack:

- **Lilita One** for bold, characterful headings and item names.
- **Nunito Sans** for readable interface text, labels and controls.
- **Barlow Condensed** for resource totals, levels and countdowns.

The browser loads these fonts from Google Fonts. An internet connection is needed for the custom typefaces; sensible system-font fallbacks remain in place.

## Data integrity

The bundled `data/village_state.json` is explicitly sample data. The dashboard does not invent player trophies, league, attack rates, storage capacities, player-owned equipment or upgrade costs. The game codex is reference art/data, not player inventory.

The dashboard is read-only with respect to the game. It does not connect to or control the Clash of Clans client, and it never starts or changes an in-game upgrade.

See [ASSET_SOURCES.md](ASSET_SOURCES.md) for asset credits, font handling and Supercell fan-content attribution.
