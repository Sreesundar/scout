
from schemas.scout_report import ScoutReport


sample_report = {
    "town_hall_level": 15,
    "base_archetype": "Anti-2 Star Box",
    "threats": [
        {
            "id": "t1",
            "type": "Scattershot",
            "mode": "Standard",
            "x": 0.45,
            "y": 0.30,
            "radius": 0.12,
        },
        {
            "id": "t2",
            "type": "Inferno Tower",
            "mode": "Multi",
            "x": 0.70,
            "y": 0.65,
            "radius": 0.10,
        },
    ],
    "scout_summary": (
        "The base has centralized high-threat defenses. "
        "Multiple defensive compartments protect the core."
    ),
}


report = ScoutReport.model_validate(sample_report)

print("=== SCOUT REPORT VALIDATION ===")
print("Validation: SUCCESS")
print("Town Hall:", report.town_hall_level)
print("Base archetype:", report.base_archetype)
print("Detected threats:", len(report.threats))
print("Scout summary:", report.scout_summary)
