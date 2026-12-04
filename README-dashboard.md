# S.C.O.U.T. Dashboard

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Download the full local game-reference codex (units, spells, heroes,
# pets, equipment, buildings, defenses, traps, magic items and icons)
python scripts/sync_game_codex.py

# Launch the dashboard
python -m streamlit run app.py
```

Open http://localhost:8501.

## Dashboard pages

- **Kingdom Overview** — player header, resource HUD, hero artwork, AI Coach, builder queue, laboratory, war radar and recommendations.
- **Village Intelligence** — resource balances, builder queue, laboratory, hero roster and Clan War schedule.
- **Hero Hall** — actual hero portraits, player levels, upgrade state and equipped items only when supplied by the player.
- **Upgrade Forge** — affordability preview from entered costs and resource balances; no invented game prices.
- **War Planner** — compares recorded hero completion times with recorded war start times.
- **Game Codex** — searchable image catalogue for troops, Super Troops, siege machines, heroes, pets, spells, hero equipment, defenses, crafted defenses, traps, buildings, Builder Base, Clan Capital, magic items and helpers.
- **AI Dispatches** — recommendation priorities, evidence and confidence when supplied by an agent.
- **Battle Map** — enemy-base image preview and integration slot for the Computer Vision team's interface.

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
