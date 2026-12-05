
from schemas.scout_report import ScoutReport
from schemas.player_army import PlayerArmy
from agents.battle_tactician import BattleTactician


def main():
    print("=== SCOUT BATTLE TACTICIAN TEST ===")

    # Sample enemy base intelligence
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

    # Sample player army
    player_army = PlayerArmy.model_validate({
        "town_hall_level": 15,
        "units": [
            {
                "name": "Electro Dragon",
                "level": 5,
                "quantity": 7,
                "source": "manual",
            },
            {
                "name": "Balloon",
                "level": 10,
                "quantity": 10,
                "source": "manual",
            },
        ],
        "total_capacity": None,
        "available_spell_capacity": None,
        "verified_by_player": True,
    })

    # Generate attack proposal
    tactician = BattleTactician()

    try:
        plan = tactician.generate_attack_plan(
            report,
            player_army,
        )

        print("\nBATTLE TACTICIAN: SUCCESS")
        print("Generation source:", tactician.last_generation_source)
        print("\nATTACK PLAN:")
        print(plan.model_dump_json(indent=2))

        print("\nINVENTORY VALIDATION: PASSED")

    except Exception as error:
        print("\nBATTLE TACTICIAN: FAILED")
        print(type(error).__name__, error)

        if error.__cause__:
            print("Underlying error:", error.__cause__)


if __name__ == "__main__":
    main()
