
from schemas.scout_report import ScoutReport
from schemas.attack_plan import AttackPlan
from agents.critic import Critic


report = ScoutReport.model_validate({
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
    "scout_summary": "Two major threats detected.",
})


plan = AttackPlan.model_validate({
    "army": ["Electro Dragon", "Balloon"],
    "entry_point": "North side",
    "spell_plan": ["Rage", "Freeze"],
    "target_threats": ["t1", "t2"],
    "reasoning": "The proposal considers both detected threats.",
    "assumptions": [],
})


critic = Critic()
result = critic.review_plan(report, plan)

print("=== CRITIC REVIEW TEST ===")
print(result)

