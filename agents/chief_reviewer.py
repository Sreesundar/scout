
from typing import Any


class ChiefReviewer:
    """
    Consolidates outputs from S.C.O.U.T. agents,
    evaluates validation and review status, and
    produces an explainable final decision.
    """

    def generate_final_report(
        self,
        battle_result: dict[str, Any],
        critic_result: dict[str, Any],
    ) -> dict[str, Any]:

        attack_plan = battle_result.get("attack_plan", {})

        # Collect Critic findings.
        blocking_issues = critic_result.get(
            "blocking_issues", []
        )

        warnings = critic_result.get(
            "warnings", []
        )

        ai_findings = critic_result.get(
            "ai_findings", []
        )

        issues = critic_result.get(
            "issues", []
        )

        # Check required attack-plan fields.
        missing_fields = []

        if not attack_plan.get("army"):
            missing_fields.append("army")

        if not attack_plan.get("spell_plan"):
            missing_fields.append("spell_plan")

        if not attack_plan.get("entry_point"):
            missing_fields.append("entry_point")

        if not attack_plan.get("reasoning"):
            missing_fields.append("reasoning")

        # Extract agent statuses.
        battle_status = battle_result.get("status")
        critic_status = critic_result.get("status")

        python_status = critic_result.get(
            "python_validation",
            "unknown",
        )

        ai_status = critic_result.get(
            "ai_review_status",
            "unknown",
        )

        # Count AI findings by severity.
        severity_counts = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "info": 0,
        }

        for finding in ai_findings:
            severity = finding.get("severity", "info")

            if severity in severity_counts:
                severity_counts[severity] += 1

        # Determine the final decision.
        if battle_status != "success":
            decision = "rejected"
            reason = (
                "Battle Tactician failed to generate "
                "a valid attack proposal."
            )

        elif missing_fields:
            decision = "incomplete"
            reason = (
                "Required attack-plan information is missing: "
                + ", ".join(missing_fields)
            )

        elif critic_status == "not_run":
            decision = "needs_review"
            reason = (
                "Critic review was not completed. "
                "Human review is required."
            )

        elif blocking_issues:
            decision = "rejected"
            reason = (
                "Python validation identified blocking "
                "issues in the attack proposal."
            )

        elif critic_status != "passed":
            decision = "needs_review"
            reason = (
                "The Critic identified tactical concerns, "
                "unverified assumptions, or unavailable review services."
            )

        else:
            decision = "ready_for_human_review"
            reason = (
                "Structural validation and AI review passed. "
                "Human approval is still required before using the plan."
            )

        # Build a concise top concern.
        top_concern = (
            blocking_issues[0]
            if blocking_issues
            else warnings[0]
            if warnings
            else "No unresolved concerns reported."
        )

        # Model information for transparency.
        generation_source = battle_result.get(
            "generation_source",
            "unknown",
        )

        # Final report.
        return {
            "decision": decision,
            "reason": reason,

            "agent_status": {
                "battle_tactician": battle_status,
                "critic": critic_status,
                "python_validation": python_status,
                "gemini_critic": ai_status,
            },

            "validation_summary": {
                "blocking_issue_count": len(blocking_issues),
                "warning_count": len(warnings),
                "ai_findings_by_severity": severity_counts,
                "missing_fields": missing_fields,
            },

            "top_concern": top_concern,

            "critic_issues": issues,
            "critic_ai_findings": ai_findings,

            "model_information": {
                "battle_tactician_source": generation_source,
                "battle_tactician_model": battle_result.get(
                "generation_model", "unknown"
            ),
            "critic_ai_status": ai_status,
            "critic_model": critic_result.get(
            "generation_model", "unknown"
            ),
},

            "human_confirmation_required": True,
        }
