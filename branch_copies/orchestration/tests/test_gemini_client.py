
from orchestration.llm_client import GeminiClient
from schemas.attack_plan import AttackPlan


def main():
    print("=== SCOUT STRUCTURED OUTPUT TEST ===")

    client = GeminiClient()

    prompt = """
You are the Battle Tactician for S.C.O.U.T.

Create a sample attack plan using ONLY the following player army:

Available troops:
- Electro Dragon: quantity 7
- Balloon: quantity 10

Detected enemy threats:
- t1: Scattershot
- t2: Inferno Tower

Rules:
1. Only use Electro Dragon and Balloon.
2. Never exceed the available quantity.
3. Give each selected troop a quantity.
4. Include an entry point.
5. Include a spell plan.
6. Target only the detected threat IDs.
7. Do not invent troop levels or game statistics.
8. This is a schema test, not a guaranteed winning strategy.

Return a valid AttackPlan JSON object.
"""

    try:
        plan = client.generate_structured(
            prompt=prompt,
            response_schema=AttackPlan,
        )

        print("\nSTRUCTURED GENERATION: SUCCESS")
        print("Model:", client.last_model)

        print("\nValidated Attack Plan:")
        print(plan.model_dump_json(indent=2))

        allowed_troops = {
            "Electro Dragon": 7,
            "Balloon": 10,
        }

        for unit in plan.army:
            if unit.name not in allowed_troops:
                raise ValueError(
                    f"Unowned troop recommended: {unit.name}"
                )

            if unit.quantity > allowed_troops[unit.name]:
                raise ValueError(
                    f"Quantity exceeds inventory: {unit.name}"
                )

        print("\nINVENTORY CHECK: PASSED")

    except Exception as error:
        print("\nSTRUCTURED GENERATION: FAILED")
        print(type(error).__name__, error)


if __name__ == "__main__":
    main()
