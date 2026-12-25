from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)


Identifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
    ),
]

Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150,
    ),
]


class NodeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    label: Name

    kind: Literal[
        "system",
        "dataset",
        "process",
        "resource",
    ]

    critical: bool = False
    dataset_id: Identifier | None = None


class RequirementSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dependent_id: Identifier
    group_id: Identifier

    prerequisite_ids: list[Identifier] = Field(
        min_length=1,
        max_length=1000,
    )


class GraphCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name

    nodes: list[NodeSpec] = Field(
        min_length=1,
        max_length=1000,
    )

    requirements: list[RequirementSpec] = Field(
        default_factory=list,
        max_length=10000,
    )


class GraphSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    name: str
    created_at: datetime


class GraphResponse(GraphSummary):
    nodes: list[NodeSpec]
    requirements: list[RequirementSpec]


class FailureImpactResponse(BaseModel):
    failed_node_id: str
    affected_nodes: list[str]
    affected_critical_processes: list[str]


class GraphAnalysisResponse(BaseModel):
    graph_id: str
    node_count: int
    requirement_group_count: int
    root_ids: list[str]
    topological_order: list[str]
    single_points_of_failure: list[FailureImpactResponse]
    assumption: str
