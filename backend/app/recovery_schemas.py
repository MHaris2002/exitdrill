from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from backend.app.graph_schemas import Name

from backend.app.engine.recovery import (
    CheckStatus,
    RecoveryPolicy,
    RecoveryResult,
    RelationshipRule,
)


Identifier = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=100,
    ),
]

ColumnName = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=200,
    ),
]


class RelationshipSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier

    mode: Literal[
        "reference_integrity",
        "expected_coverage",
    ]

    local_columns: list[ColumnName] = Field(
        min_length=1,
        max_length=100,
    )

    reference_dataset_id: Identifier

    reference_columns: list[ColumnName] = Field(
        min_length=1,
        max_length=100,
    )


class PolicyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key_columns: list[ColumnName] = Field(
        min_length=1,
        max_length=100,
    )

    required_columns: list[ColumnName] = Field(
        default_factory=list,
        max_length=100,
    )

    required_values: list[ColumnName] = Field(
        default_factory=list,
        max_length=100,
    )

    minimum_rows: int = Field(
        default=1,
        ge=1,
        le=10000,
    )

    relationships: list[RelationshipSpec] = Field(
        default_factory=list,
        max_length=20,
    )

    max_snapshot_age_minutes: int | None = Field(
        default=None,
        ge=1,
        le=5256000,
    )

    def to_engine_policy(self) -> RecoveryPolicy:

        return RecoveryPolicy(
            key_columns=tuple(self.key_columns),

            required_columns=tuple(
                self.required_columns
            ),

            required_values=tuple(
                self.required_values
            ),

            minimum_rows=self.minimum_rows,

            relationships=tuple(
                RelationshipRule(
                    id=rule.id,
                    mode=rule.mode,
                    local_columns=tuple(
                        rule.local_columns
                    ),
                    reference_dataset_id=(
                        rule.reference_dataset_id
                    ),
                    reference_columns=tuple(
                        rule.reference_columns
                    ),
                )
                for rule in self.relationships
            ),

            max_snapshot_age_minutes=(
                self.max_snapshot_age_minutes
            ),
        )


class PolicyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    config: PolicyConfig


class PolicySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    workspace_id: str
    name: str
    created_at: datetime


class PolicyResponse(PolicySummary):
    config: PolicyConfig


class RecoveryRunCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: Identifier


class EvidenceManifest(BaseModel):
    dataset_id: str

    role: Literal[
        "candidate",
        "reference",
    ]

    checksum: str
    source_system: str
    row_count: int

    snapshot_at: datetime | None
    imported_at: datetime


class RecoveryRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    policy_id: str
    dataset_id: str
    engine_version: str
    overall_status: CheckStatus
    evaluated_at: datetime


class RecoveryRunResponse(RecoveryRunSummary):
    policy_snapshot: PolicyConfig
    evidence: list[EvidenceManifest]
    result: RecoveryResult
