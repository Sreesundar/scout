
from typing import Any

from agents.battle_tactician import BattleTactician
from agents.critic import Critic
from agents.chief_reviewer import ChiefReviewer

from schemas.scout_report import ScoutReport
from schemas.player_army import PlayerArmy


class ScoutOrchestrator:
    """Central coordinator for S.C.O.U.T. AI agents."""

    def __init__(self):
        self.agents = {}
        self.system_status = "initialized"

    def register_agent(self, name: str, agent: Any) -> None:
        if name in self.agents:
            raise ValueError(
                f"Agent '{name}' is already registered."
            )

        self.agents[name] = agent
        print(f"[SCOUT] Registered agent: {name}")

    def get_agent(self, name: str) -> Any:
        if name not in self.agents:
            raise KeyError(
                f"Agent '{name}' is not registered."
            )

        return self.agents[name]

    def run_war_room(
        self,
        report_data: dict,
        player_army_data: dict,
    ) -> dict:

        # Step 1: Validate enemy intelligence.
        report = ScoutReport.model_validate(report_data)

        # Step 2: Validate the player's army.
        player_army = PlayerArmy.model_validate(
            player_army_data
        )

        tactician = self.get_agent("battle_tactician")

        # Step 3: Generate the attack proposal.
        try:
            attack_plan = tactician.generate_attack_plan(
                report,
                player_army,
            )


            battle_result = {
                "status": "success",
                "generation_source": tactician.last_generation_source,
                "generation_model": tactician.llm_client.last_model,
                "attack_plan": attack_plan.model_dump(),
            }        
            

        except Exception as error:
            attack_plan = None

            battle_result = {
                "status": "failed",
                "error": str(error),
                "attack_plan": {},
            }

        # Step 4: Run the independent Critic.
        if attack_plan is not None:

            critic = self.get_agent("critic")

            try:
                critic_result = critic.review_plan(
                    report,
                    attack_plan,
                    player_army,
                )

            except Exception as error:
                critic_result = {
                    "status": "needs_review",
                    "python_validation": "unavailable",
                    "ai_review_status": "unavailable",
                    "issue_count": 1,
                    "blocking_issue_count": 0,
                    "warning_count": 1,
                    "blocking_issues": [],
                    "warnings": [
                        "Critic execution failed: "
                        f"{type(error).__name__}"
                    ],
                    "issues": [
                        "Critic execution failed: "
                        f"{type(error).__name__}"
                    ],
                    "review": (
                        "Critic could not complete its review. "
                        "Human review is required."
                    ),
                }

        else:
            critic_result = {
                "status": "not_run",
                "python_validation": "not_run",
                "ai_review_status": "not_run",
                "issue_count": 1,
                "blocking_issue_count": 0,
                "warning_count": 1,
                "blocking_issues": [],
                "warnings": [
                    "Critic review skipped because no "
                    "validated attack plan was produced."
                ],
                "issues": [
                    "Critic review skipped because no "
                    "validated attack plan was produced."
                ],
                "review": (
                    "No attack plan was available to review."
                ),
            }

        # Step 5: Chief Reviewer makes the final decision.
        reviewer = self.get_agent("chief_reviewer")

        final_result = reviewer.generate_final_report(
            battle_result,
            critic_result,
        )

        self.system_status = final_result["decision"]

        return {
            "scout_report": report.model_dump(),
            "player_army": player_army.model_dump(),
            "battle_tactician": battle_result,
            "critic": critic_result,
            "chief_reviewer": final_result,
        }

    def get_system_status(self) -> dict:
        return {
            "status": self.system_status,
            "registered_agents": list(self.agents.keys()),
            "agent_count": len(self.agents),
        }


if __name__ == "__main__":

    scout = ScoutOrchestrator()

    # Register agents.
    scout.register_agent(
        "battle_tactician",
        BattleTactician(),
    )

    scout.register_agent(
        "critic",
        Critic(),
    )

    scout.register_agent(
        "chief_reviewer",
        ChiefReviewer(),
    )

    # Sample enemy base intelligence.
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
        "scout_summary": "Two major threats detected.",
    }

    # Sample player army.
    sample_player_army = {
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
    }

    print("\n=== SYSTEM STATUS ===")
    print(scout.get_system_status())

    # Run the complete War Room.
    results = scout.run_war_room(
        sample_report,
        sample_player_army,
    )

    print("\n=== AUTOMATED WAR ROOM RESULTS ===")

    for agent_name, result in results.items():
        print(f"\n{agent_name.upper()}:")
        print(result)

    print("\n=== UPDATED SYSTEM STATUS ===")
    print(scout.get_system_status())
