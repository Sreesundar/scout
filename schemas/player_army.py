
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArmyUnit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str

    level: int = Field(ge=1)

    quantity: int = Field(ge=0)

    source: Literal[
        "screenshot",
        "manual",
        "corrected"
    ]


class ArmySpell(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    level: int = Field(ge=1)
    quantity: int = Field(ge=0)
    source: Literal["screenshot", "manual", "corrected"]


class PlayerArmy(BaseModel):
    model_config = ConfigDict(extra="forbid")

    town_hall_level: int = Field(ge=1)

    units: list[ArmyUnit]

    spells: list[ArmySpell] = Field(default_factory=list)

    total_capacity: int | None = Field(
        default=None,
        ge=0
    )

    available_spell_capacity: int | None = Field(
        default=None,
        ge=0
    )

    verified_by_player: bool = False
