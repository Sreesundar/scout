
import logging
from typing import Any

from schemas.player_army import PlayerArmy
from schemas.scout_report import ScoutReport

logger = logging.getLogger("scout")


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
        logger.debug("Registered agent: %s", name)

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
            

        except Exception:
            logger.exception("Battle Tactician failed")
            attack_plan = None

            battle_result = {
                "status": "failed",
                "error": "Attack plan generation failed validation or the service was unavailable.",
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

