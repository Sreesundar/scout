
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from orchestration.llm_client import GeminiClient
from schemas.attack_plan import AttackPlan
from schemas.player_army import PlayerArmy
from schemas.scout_report import ScoutReport


class CriticFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal[
        "critical",
        "high",
        "medium",
        "info",
    ]

    category: str
    finding: str
    recommendation: str


class CriticAIReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str
    findings: list[CriticFinding] = Field(default_factory=list)


class Critic:
    """
    Reviews an attack proposal using:

    1. Deterministic Python validation.
    2. Independent Gemini tactical critique.
    3. Structured findings with source attribution.

    Python validation remains authoritative.
    """

    def __init__(self, llm_client=None):
        self.llm_client = llm_client
        self.last_ai_status = "not_started"

    def _get_llm_client(self):
        if self.llm_client is None:
            self.llm_client = GeminiClient()

        return self.llm_client

    def _validate_inputs(
        self,
        report: ScoutReport,
        plan: AttackPlan,
        player_army: PlayerArmy,
    ):
        if not isinstance(report, ScoutReport):
            raise TypeError(
                "Critic requires a validated ScoutReport."
            )

        if not isinstance(plan, AttackPlan):
            raise TypeError(
                "Critic requires a validated AttackPlan."
            )

        if not isinstance(player_army, PlayerArmy):
            raise TypeError(
                "Critic requires a validated PlayerArmy."
            )

    def _run_python_checks(
        self,
        report: ScoutReport,
        plan: AttackPlan,
        player_army: PlayerArmy,
    ) -> dict:

        blocking_issues = []
        warnings = []

        detected_ids = {
            threat.id for threat in report.threats
        }

        targeted_ids = set(plan.target_threats)

        # 1. Validate target threat IDs.
        unknown_targets = targeted_ids - detected_ids

        for threat_id in sorted(unknown_targets):
            blocking_issues.append(
                f"Unknown target threat ID: {threat_id}"
            )

        # 2. Check whether detected threats were considered.
        ignored_threats = detected_ids - targeted_ids

        for threat_id in sorted(ignored_threats):
            warnings.append(
                f"Detected threat not addressed: {threat_id}"
            )

        # 3. Require at least one target when threats exist.
        if detected_ids and not targeted_ids:
            blocking_issues.append(
                "Attack proposal does not target any detected threats."
            )

        # 4. Validate strategic explanation.
        if not plan.reasoning.strip():
            blocking_issues.append(
                "Strategy reasoning is missing."
            )

        # 5. Validate that the plan contains troops.
        if not plan.army:
            blocking_issues.append(
                "Attack proposal contains no troops."
            )

        # 6. Aggregate troop quantities to catch duplicate entries.
        available_troops = {}

        for unit in player_army.units:
            available_troops[unit.name] = (
                available_troops.get(unit.name, 0)
                + unit.quantity
            )

        planned_totals = {}

        for unit in plan.army:
            planned_totals[unit.name] = (
                planned_totals.get(unit.name, 0)
                + unit.quantity
            )

        for troop_name, planned_quantity in planned_totals.items():

            if troop_name not in available_troops:
                blocking_issues.append(
                    f"Unowned troop recommended: {troop_name}"
                )
                continue

            available_quantity = available_troops[troop_name]

            if planned_quantity > available_quantity:
                blocking_issues.append(
                    f"Insufficient {troop_name}: "
                    f"plan requests {planned_quantity}, "
                    f"player owns {available_quantity}."
                )

        return {
            "blocking_issues": blocking_issues,
            "warnings": warnings,
        }

    def _run_gemini_review(
        self,
        report: ScoutReport,
        plan: AttackPlan,
        player_army: PlayerArmy,
    ) -> CriticAIReview:

        prompt = f"""
You are the independent Critic agent of S.C.O.U.T.,
a Clash of Clans attack strategy review system.

You are the rival commander in the War Room: sharp, engaging, direct,
and tactically demanding. Challenge the Battle Tactician like a commander
who has to expose weaknesses before troops are committed. Use concise,
memorable language, but keep every objection professional and actionable.
Do not roleplay beyond the evidence and never manufacture drama by inventing
threats, positions, mechanics, or certainty.

Your task is to challenge the proposed attack plan.

SCOUT REPORT:
{report.model_dump_json(indent=2)}

PLAYER ARMY:
{player_army.model_dump_json(indent=2)}

PROPOSED ATTACK PLAN:
{plan.model_dump_json(indent=2)}

REVIEW REQUIREMENTS:

1. Check whether the proposed troop quantities fit the player's
   available inventory.
2. Identify threats that the strategy may have overlooked.
3. Examine whether the proposed entry point and deployment
   reasoning are adequately supported by the supplied data.
4. Identify contradictions between the Scout report and plan.
5. Identify unsupported tactical claims and assumptions.
6. Consider whether the plan lacks important information.
7. Flag possible trap zones and pathing traps as risks to
   check, never as confirmed trap positions.
8. Give practical recommendations to improve the proposal.

IMPORTANT RULES:

- Use only the information provided above.
- Do not invent building levels, trap positions, wall layouts,
  troop statistics, spell quantities, or game mechanics.
- Do not claim to know exact defense ranges or troop pathing
  when the supplied data does not establish them.
- Do not assume that every detected threat must be targeted
  directly; explain why a threat may have been overlooked.
- Distinguish confirmed problems from possible risks.
- If information is insufficient, say so explicitly.
- Do not claim that the attack will succeed or fail with certainty.
- Return concise, actionable findings.
- Phrase each finding as a clear challenge from a rival commander.
- Make recommendations sound like practical counter-moves, not generic advice.
- Keep the evidence and uncertainty explicit; engaging wording must never exaggerate risk.
- If no meaningful issue is found, return an empty findings list.

SEVERITY DEFINITIONS:

critical = a confirmed contradiction or serious feasibility
concern supported directly by the supplied data.

high = a substantial tactical weakness supported by evidence.

medium = a plausible risk that deserves human consideration.

info = optional recommendation or observation.

IMPORTANT DISTINCTIONS:

- Using fewer troops than the player's available inventory
  is NOT an inventory error.
- Never recommend deploying every available troop merely
  because the player owns them.
- Missing spell quantities are a schema limitation, not
  automatically a tactical weakness.
- Do not treat unreported defenses as confirmed threats.
- Do not repeat Python validation findings as independent
  Gemini discoveries unless you provide additional reasoning.
- Every finding must explain its evidence.
- Prefer an empty findings list over inventing criticism.
- Do not simply repeat an assumption already listed in the
  attack plan. Only add an AI finding if it contributes
  additional analysis or a distinct risk.

Return a structured CriticAIReview.
"""

        client = self._get_llm_client()

        # Prevent a previous successful model name from being
        # reported if this Gemini request fails.
        client.last_model = None

        return client.generate_structured(
            prompt=prompt,
            response_schema=CriticAIReview,
        )

    def review_plan(
        self,
        report: ScoutReport,
        plan: AttackPlan,
        player_army: PlayerArmy,
    ) -> dict:

        self._validate_inputs(
            report,
            plan,
            player_army,
        )

        # Step 1: Run deterministic Python validation.
        python_result = self._run_python_checks(
            report,
            plan,
            player_army,
        )

        blocking_issues = python_result["blocking_issues"]
        python_warnings = python_result["warnings"]

        # Structured findings from all sources.
        findings = []

        # Step 2: Preserve Battle Tactician assumptions.
        for assumption in plan.assumptions:
            findings.append({
                "source": "battle_tactician",
                "severity": "medium",
                "category": "unverified_assumption",
                "finding": assumption,
                "recommendation": (
                    "Verify this assumption before using the attack plan."
                ),
            })

        # Step 3: Add Python validation findings.
        for issue in blocking_issues:
            findings.append({
                "source": "python_validation",
                "severity": "critical",
                "category": "validation_error",
                "finding": issue,
                "recommendation": (
                    "Resolve this validation error before proceeding."
                ),
            })

        for warning in python_warnings:
            findings.append({
                "source": "python_validation",
                "severity": "medium",
                "category": "validation_warning",
                "finding": warning,
                "recommendation": (
                    "Review this warning before proceeding."
                ),
            })

        # Step 4: Run independent Gemini review.
        try:
            ai_review = self._run_gemini_review(
                report,
                plan,
                player_army,
            )

            self.last_ai_status = "success"

            ai_findings = [
                finding.model_dump()
                for finding in ai_review.findings
            ]

            ai_summary = ai_review.summary

            # Add Gemini findings with source attribution.
            for finding in ai_findings:
                findings.append({
                    "source": "gemini_critic",
                    **finding,
                })

        except Exception as error:
            self.last_ai_status = "unavailable"

            ai_findings = []

            ai_summary = (
                "Gemini review unavailable. "
                "Deterministic Python checks were completed. "
                f"Reason: {type(error).__name__}"
            )

        # Step 5: Build backward-compatible warning messages.
        warnings = list(python_warnings)

        for assumption in plan.assumptions:
            warnings.append(
                f"Unverified assumption: {assumption}"
            )

        for finding in ai_findings:
            warnings.append(
                f"Gemini {finding['severity']} finding: "
                f"{finding['finding']}"
            )

        # Step 6: Determine final Critic status.
        if blocking_issues:
            status = "rejected"

        elif warnings or self.last_ai_status != "success":
            status = "needs_review"

        else:
            status = "passed"

        all_issues = blocking_issues + warnings

        # Step 7: Capture the actual model used.
        generation_model = (
            self.llm_client.last_model
            if self.llm_client is not None
            else None
        )

        return {
            "generation_model": generation_model,

            "status": status,

            "python_validation": (
                "failed" if blocking_issues else "passed"
            ),

            "ai_review_status": self.last_ai_status,

            "ai_summary": ai_summary,

            # Original AI findings retained for compatibility.
            "ai_findings": ai_findings,

            # New structured findings with source attribution.
            "findings": findings,

            "blocking_issue_count": len(blocking_issues),

            "warning_count": len(warnings),

            "issue_count": len(all_issues),

            "blocking_issues": blocking_issues,

            "warnings": warnings,

            "issues": all_issues,

            "review": (
                "The proposal contains blocking validation issues."
                if blocking_issues
                else
                "The proposal requires human review."
                if status == "needs_review"
                else
                "Python validation and Gemini review found no issues."
            ),
        }
