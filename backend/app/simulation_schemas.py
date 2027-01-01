from datetime import datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from backend.app.graph_schemas import Name
from backend.app.engine.dependency import Availability
from backend.app.engine.simulation import SimulationResult


NodeKey = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=100,
    ),
]


class SimulationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name

    failed_node_ids: list[NodeKey] = Field(
        min_length=1,
        max_length=1000,
    )

    baseline_states: dict[
        NodeKey, Availability
    ] = Field(
        default_factory=dict,
        max_length=1000,
    )


class SimulationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    graph_id: str
    name: str
    engine_version: str
    failed_node_ids: list[str]
    created_at: datetime


class SimulationResponse(SimulationSummary):
    baseline_states: dict[str, Availability]
    result: SimulationResult
