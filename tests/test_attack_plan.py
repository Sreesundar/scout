
from schemas.attack_plan import AttackPlan


sample_plan = {
    "army": ["Electro Dragon", "Balloon"],
    "entry_point": "North side",
    "spell_plan": ["Rage", "Freeze"],
    "target_threats": ["t1", "t2"],
    "reasoning": "The proposal aims to address the detected major threats.",
    "assumptions": [
        "Army levels have not yet been verified."
    ],
}

plan = AttackPlan.model_validate(sample_plan)

print("=== ATTACK PLAN VALIDATION ===")
print("Validation: SUCCESS")
print("Army:", plan.army)
print("Entry point:", plan.entry_point)
print("Target threats:", plan.target_threats)
