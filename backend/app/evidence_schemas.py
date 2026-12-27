from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from backend.app.engine.dependency import Availability
from backend.app.engine.recovery import CheckStatus

from backend.app.simulation_schemas import (
    NodeKey,
    SimulationCreate,
    SimulationResponse,
)


class EvidenceLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    node_id: NodeKey
    policy_id: NodeKey
    run_id: NodeKey


class EvidenceSimulationCreate(SimulationCreate):

    evidence_links: list[EvidenceLink] = Field(
        default_factory=list,
        max_length=100,
    )

    max_evidence_age_minutes: int = Field(
        default=1440,
        ge=1,
        le=10080,
    )


class EvidenceDecision(BaseModel):
    node_id: str
    dataset_id: str | None = None

    policy_id: str | None = None
    recovery_run_id: str | None = None

    verification_status: CheckStatus | None = None
    verification_evaluated_at: datetime | None = None

    candidate_checksum: str | None = None

    effective_state: Availability
    reason: str


class EvidenceSimulationResponse(BaseModel):

    simulation: SimulationResponse

    requested_baseline_states: dict[
        str, Availability
    ]

    max_evidence_age_minutes: int

    decisions: list[EvidenceDecision]
