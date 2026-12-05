
from pydantic import BaseModel, ConfigDict, Field


class PlannedUnit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str

    quantity: int = Field(ge=1)


class AttackPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    army: list[PlannedUnit] = Field(
        description="Troops selected exclusively from the player's available army"
    )

    entry_point: str = Field(
        description="Proposed attack entry direction"
    )

    spell_plan: list[str] = Field(
        description="Proposed spell deployment plan"
    )

    target_threats: list[str] = Field(
        description="IDs of detected threats the plan intends to address"
    )

    funneling: str = Field(
        default="", description="How to funnel troops from the entry point"
    )

    live_callouts: list[str] = Field(
        default_factory=list,
        description="Short ordered callouts for the raid, each with its trigger",
    )

    reasoning: str = Field(
        description="Explanation of the proposed strategy"
    )

    assumptions: list[str] = Field(
        default_factory=list,
        description="Unverified assumptions requiring confirmation"
    )
