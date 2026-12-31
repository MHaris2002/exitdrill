from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from backend.app.ai_analysis import (
    AIAnalysis,
    AIAnalysisError,
    EvidenceFact,
    MODEL_NAME,
    generate_analysis,
)

from backend.app.ai_evidence import (
    EvidenceBundle,
    build_simulation_evidence,
)

from backend.app.database import get_session

from backend.app.evidence_models import (
    EvidenceSimulationRecord,
)

from backend.app.simulation_api import get_simulation


router = APIRouter(
    prefix=(
        "/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs/{graph_id}"
        "/simulations/{simulation_id}"
    ),
    tags=["AI Resilience Analysis"],
)


class AnalysisRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    confirm: StrictBool


class AnalysisResponse(BaseModel):

    simulation_id: str

    graph_id: str

    model: str

    generated_at: datetime

    evidence_mode: Literal[
        "model-only",
        "evidence-linked",
    ]

    facts: list[EvidenceFact]

    component_aliases: dict[str, str]

    analysis: AIAnalysis

    limitation: str


def load_simulation_bundle(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session,
) -> tuple[EvidenceBundle, str]:

    run = get_simulation(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    evidence = db.get(
        EvidenceSimulationRecord,
        simulation_id,
    )

    result = run.result

    if isinstance(result, BaseModel):
        result = result.model_dump(mode="json")

    if not isinstance(result, dict):

        raise AIAnalysisError(
            "Saved simulation result is invalid.",
            422,
        )

    if run.engine_version == "evidence-linked-simulation-v1":

        if (
            evidence is None
            or not isinstance(evidence.decisions, list)
        ):

            raise AIAnalysisError(
                "Recovery evidence is missing or invalid.",
                409,
            )

        return (
            build_simulation_evidence(
                result,
                evidence.decisions,
            ),
            "evidence-linked",
        )

    if run.engine_version == "dependency-simulation-v1":

        if evidence is not None:

            raise AIAnalysisError(
                "Simulation evidence is inconsistent.",
                409,
            )

        return (
            build_simulation_evidence(result),
            "model-only",
        )

    raise AIAnalysisError(
        "Unsupported simulation engine version.",
        422,
    )


@router.post(
    "/ai-analysis",
    response_model=AnalysisResponse,
)
def create_ai_analysis(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    payload: AnalysisRequest,
    db: Session = Depends(get_session),
):

    if not payload.confirm:

        raise HTTPException(
            status_code=422,
            detail="Explicit AI analysis confirmation is required.",
        )

    try:

        bundle, evidence_mode = load_simulation_bundle(
            workspace_id,
            graph_id,
            simulation_id,
            db,
        )

        # Release the read transaction before inference.
        # This endpoint does not modify simulation records.
        db.rollback()

        analysis = generate_analysis(bundle.facts)

    except AIAnalysisError as exc:

        raise HTTPException(
            status_code=exc.status_code,
            detail=str(exc),
        ) from exc

    return AnalysisResponse(
        simulation_id=simulation_id,
        graph_id=graph_id,
        model=MODEL_NAME,
        generated_at=datetime.now(timezone.utc),
        evidence_mode=evidence_mode,
        facts=bundle.facts,
        component_aliases=bundle.component_aliases,
        analysis=analysis,
        limitation=(
            "AI-generated analysis is advisory and requires "
            "human review. Evidence references establish "
            "traceability to supplied facts but do not guarantee "
            "factual correctness. Simulation results do not "
            "establish live operational recovery."
        ),
    )