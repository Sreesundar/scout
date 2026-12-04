# S.C.O.U.T. Dashboard Starter

## Scope
This branch contains the initial Streamlit dashboard and a local JSON demo state for the Dashboard & Village Intelligence workstream.

## Run locally
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

## Files
- `app.py` — Streamlit command dashboard, village view, and report placeholder.
- `data/village_state.json` — demo state; edit values to represent player-entered village data.
- `requirements.txt` — lightweight dependencies.

## Data integrity
Values in the bundled JSON are explicitly demo values. Do not treat them as verified Clash of Clans facts. The dashboard does not connect to or control the game client.

## Next implementation steps
1. Agree shared Pydantic contracts with the AI Orchestration Lead.
2. Replace the demo JSON adapter with validated VillageState loading.
3. Implement deterministic economy and war-scheduling rules.
4. Add report provenance, confidence, warnings, and player approval.
