# S.C.O.U.T. Dashboard

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Install the local Clash visual asset pack (heroes, spells, troops, equipment)
python scripts/download_assets.py

# Start the dashboard
python -m streamlit run app.py
```

Open http://localhost:8501.

## Dashboard pages

- **Kingdom Overview** — player header, resources, hero hall, AI coach, builder queue, laboratory, war radar and latest alerts.
- **Village Intelligence** — resource balances, builders, laboratory, hero roster and Clan War schedule.
- **Hero Hall** — character cards, current status, inspect view and equipment data when supplied by the player.
- **Upgrade Workshop** — affordability preview only when `upgrade_candidates` with verified costs and currency exists in local JSON.
- **War Planner** — compares recorded hero completion times with recorded war start times.
- **Spell & Equipment Codex** — actual game icon artwork as a visual reference library, not a claim about player ownership.
- **AI Dispatches** — displays local/agent recommendations and provenance.
- **Battle Map** — image upload preview/integration slot for the Computer Vision team's interface.

## Data integrity

The bundled `data/village_state.json` is explicitly sample data. The application shows unknown statistics as unavailable instead of inventing trophies, leagues, attack rates, storage capacities, hero equipment levels, clan information or upgrade prices.

The dashboard is read-only with respect to the game. It does not control the Clash of Clans client and does not start, cancel or alter game upgrades.

## Asset sources

See [ASSET_SOURCES.md](ASSET_SOURCES.md). This is an independent student fan project; it is not affiliated with Supercell.
