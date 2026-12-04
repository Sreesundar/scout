
from schemas.player_army import PlayerArmy


sample_army = {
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
            "source": "corrected",
        },
    ],
    "total_capacity": None,
    "available_spell_capacity": None,
    "verified_by_player": True,
}


army = PlayerArmy.model_validate(sample_army)

print("=== PLAYER ARMY VALIDATION ===")
print("Validation: SUCCESS")
print("Town Hall:", army.town_hall_level)
print("Units:", len(army.units))

for unit in army.units:
    print(
        unit.name,
        "| Level:", unit.level,
        "| Quantity:", unit.quantity,
        "| Source:", unit.source,
    )

print("Player verified:", army.verified_by_player)
