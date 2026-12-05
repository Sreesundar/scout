
from orchestration.llm_client import GeminiClient
from schemas.attack_plan import AttackPlan


gemini = GeminiClient()

prompt = """
You are S.C.O.U.T.'s attack planning agent.

Create a sample attack plan for testing the output format.

Available Army:
- Electro Dragon: quantity 7
- Balloon: quantity 10

Only use the troops listed above.
Do not recommend any additional troops.
Do not exceed the available quantity of any troop.

Entry point: North side
Spells: Rage, Freeze
Target threat IDs: t1, t2

Do not claim this is a tactically optimized attack.
State that the composition is only a test proposal.
Include any limitations in assumptions.
"""

plan = gemini.generate_structured(
    prompt,
    AttackPlan,
)

print("=== GEMINI STRUCTURED OUTPUT TEST ===")
print("Validation: SUCCESS")
print(plan.model_dump())
