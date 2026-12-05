
from orchestration.llm_client import GeminiClient
from schemas.attack_plan import AttackPlan
from schemas.player_army import PlayerArmy
from schemas.scout_report import ScoutReport


class BattleTactician:
    """
    Uses Scout intelligence and the player's available army
    to generate a structured attack proposal.
    """

    def __init__(self, llm_client=None):
        self.llm_client = llm_client or GeminiClient()
        self.last_generation_source = None

    def _validate_inventory(
        self,
        plan: AttackPlan,
        player_army: PlayerArmy,
    ) -> None:
        """
        Reject troops that the player does not own
        or quantities exceeding the player's inventory.
        """

        available_troops = {
            unit.name: unit.quantity
            for unit in player_army.units
        }

        for planned_unit in plan.army:
            if planned_unit.name not in available_troops:
                raise ValueError(
                    f"Unowned troop recommended: {planned_unit.name}"
                )

            available_quantity = available_troops[
                planned_unit.name
            ]

            if planned_unit.quantity > available_quantity:
                raise ValueError(
                    f"Insufficient {planned_unit.name}: "
                    f"plan requests {planned_unit.quantity}, "
                    f"player owns {available_quantity}."
                )

        

    def generate_attack_plan(
        self,
        report: ScoutReport,
        player_army: PlayerArmy,
    ) -> AttackPlan:

        if not isinstance(report, ScoutReport):
            raise TypeError(
                "Battle Tactician requires a validated ScoutReport."
            )

        if not isinstance(player_army, PlayerArmy):
            raise TypeError(
                "Battle Tactician requires a validated PlayerArmy."
            )

        if not player_army.units:
            raise ValueError(
                "PlayerArmy contains no available troops."
            )

        # Include only troops the player actually has.
        available_units = [
            {
                "name": unit.name,
                "level": unit.level,
                "quantity": unit.quantity,
            }
            for unit in player_army.units
            if unit.quantity > 0
        ]

        if not available_units:
            raise ValueError(
                "Player has no troops with available quantities."
            )

        available_spells = [
            {
                "name": spell.name,
                "level": spell.level,
                "quantity": spell.quantity,
            }
            for spell in player_army.spells
            if spell.quantity > 0
        ]

        prompt = f"""
You are the Battle Tactician agent of S.C.O.U.T.,
a Clash of Clans strategic analysis system.

Your task is to generate a careful attack proposal.

ENEMY BASE INTELLIGENCE:
{report.model_dump_json(indent=2)}

PLAYER'S AVAILABLE ARMY:
{available_units}

PLAYER'S AVAILABLE SPELL INVENTORY:
{available_spells}

STRICT RULES:

1. Recommend ONLY troops listed in the player's available army.
2. Never exceed the available quantity of any troop.
3. Use the exact troop names provided.
4. Do not invent troop levels or game statistics.
5. Target only threat IDs present in the ScoutReport.
6. Explain the proposed entry point, funneling, and spell
   sequence with the timing of each spell. Give short ordered
   live_callouts, each starting with its trigger.
7. Do not invent trap positions, defense levels, or exact
   attack ranges.
8. Clearly state uncertainty in the assumptions field.
9. Do not claim the attack is guaranteed to succeed.
10. If the available information is insufficient for a
    reliable strategy, explain that limitation honestly.

Return a structured AttackPlan.
"""

        try:
            plan = self.llm_client.generate_structured(
                prompt=prompt,
                response_schema=AttackPlan,
            )

            # Independent local validation.
            self._validate_inventory(plan, player_army)

            detected_threat_ids = {
                threat.id for threat in report.threats
            }

            unknown_targets = (
                set(plan.target_threats) - detected_threat_ids
            )

            if unknown_targets:
                raise ValueError(
                    "Plan references unknown threat IDs: "
                    + ", ".join(sorted(unknown_targets))
                )

            self.last_generation_source = "gemini"

            return plan

        except Exception as error:
            self.last_generation_source = "failed"

            raise RuntimeError(
                "Battle Tactician could not generate a "
                "validated attack plan. No unvalidated plan "
                "will be returned."
            ) from error
