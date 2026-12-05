
from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class ThreatBuilding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(description="Short ID like t1, t2")

    type: str = Field(
        description="Detected defensive building name"
    )

    mode: Literal[
        "Single",
        "Multi",
        "Ground",
        "Air",
        "Standard"
    ] = "Standard"

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)

    radius: float = Field(ge=0.05, le=0.18)


class ScoutReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    town_hall_level: int

    base_archetype: str

    threats: list[ThreatBuilding]

    scout_summary: str
