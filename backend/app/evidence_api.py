from dataclasses import replace
from datetime import datetime, timezone

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from backend.app.database import get_session

from backend.app.graph_api import (
    require_workspace,
    require_graph,
)

from backend.app.graph_schemas import (
    GraphCreate,
    NodeSpec,
)

from backend.app.recovery_api import (
    get_recovery_run,
    find_references,
)

from backend.app.recovery_schemas import (
    RecoveryRunResponse,
)

from backend.app.simulation_api import get_simulation

from backend.app.simulation_models import SimulationRun

from backend.app.simulation_schemas import (
    SimulationResponse,
)

from backend.app.evidence_models import (
    EvidenceSimulationRecord,
)

from backend.app.evidence_schemas import (
    EvidenceLink,
    EvidenceDecision,
    EvidenceSimulationCreate,
    EvidenceSimulationResponse,
)

from backend.app.engine.dependency import (
    Availability,
    DependencyError,
    DependencyNode,
    RequirementGroup,
)

from backend.app.engine.recovery import CheckStatus

from backend.app.engine.evidence import (
    resolve_recovery_state,
)

from backend.app.engine.simulation import (
    simulate_disruption,
)


ENGINE_VERSION = "evidence-linked-simulation-v1"


router = APIRouter(
    prefix=(
        "/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs/{graph_id}"
        "/evidence-simulations"
    ),
    tags=["Evidence-Linked Simulations"],
)


def parse_timestamp(value):
    if value is None:
        return None

    if isinstance(value, datetime):
        return value

    return datetime.fromisoformat(value)


def manifests_match(
    workspace_id: str,
    saved: RecoveryRunResponse,
    db: Session,
) -> bool:

    candidates = [
        item
        for item in saved.evidence
        if item.role == "candidate"
    ]

    if len(candidates) != 1:
        return False

    if candidates[0].dataset_id != saved.dataset_id:
        return False

    if saved.result.dataset_id != saved.dataset_id:
        return False

    if saved.result.overall_status != saved.overall_status:
        return False

    ids = {
        item.dataset_id
        for item in saved.evidence
    }

    datasets = find_references(
        workspace_id,
        ids,
        db,
    )

    if set(datasets) != ids:
        return False

    for manifest in saved.evidence:

        dataset = datasets[manifest.dataset_id]

        if (
            dataset.checksum != manifest.checksum
            or dataset.row_count != manifest.row_count
            or parse_timestamp(dataset.snapshot_at)
            != manifest.snapshot_at
        ):
            return False

    if saved.overall_status == CheckStatus.PASS:

        expected = {
            rule.reference_dataset_id
            for rule in saved.policy_snapshot.relationships
        }

        supplied = {
            item.dataset_id
            for item in saved.evidence
            if item.role == "reference"
        }

        if expected != supplied:
            return False

    return True


def resolve_node_evidence(
    *,
    workspace_id: str,
    node: NodeSpec,
    link: EvidenceLink | None,
    evaluated_at: datetime,
    max_evidence_age_minutes: int,
    db: Session,
) -> EvidenceDecision:

    if link is None:
        return EvidenceDecision(
            node_id=node.id,
            dataset_id=node.dataset_id,
            effective_state=Availability.UNKNOWN,
            reason=(
                "No recovery verification evidence "
                "was supplied for this dataset node."
            ),
        )

    if node.dataset_id is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Evidence can only be linked to a "
                "node with an imported dataset ID"
            ),
        )

    run = get_recovery_run(
        workspace_id,
        link.policy_id,
        link.run_id,
        db,
    )

    saved = RecoveryRunResponse.model_validate(run)

    if saved.dataset_id != node.dataset_id:
        raise HTTPException(
            status_code=422,
            detail=(
                "Recovery evidence belongs to a "
                "different dataset"
            ),
        )

    candidate = next(
        (
            item
            for item in saved.evidence
            if item.role == "candidate"
        ),
        None,
    )

    state, reason = resolve_recovery_state(
        status=saved.overall_status,
        verified_at=saved.evaluated_at,
        evaluated_at=evaluated_at,
        max_evidence_age_minutes=max_evidence_age_minutes,

        manifest_matches=manifests_match(
            workspace_id,
            saved,
            db,
        ),

        snapshot_at=(
            candidate.snapshot_at
            if candidate
            else None
        ),

        max_snapshot_age_minutes=(
            saved.policy_snapshot.max_snapshot_age_minutes
        ),
    )

    return EvidenceDecision(
        node_id=node.id,
        dataset_id=node.dataset_id,
        policy_id=saved.policy_id,
        recovery_run_id=saved.id,
        verification_status=saved.overall_status,
        verification_evaluated_at=saved.evaluated_at,

        candidate_checksum=(
            candidate.checksum
            if candidate
            else None
        ),

        effective_state=state,
        reason=reason,
    )


def make_response(
    simulation: SimulationRun,
    evidence: EvidenceSimulationRecord,
) -> EvidenceSimulationResponse:

    return EvidenceSimulationResponse(
        simulation=SimulationResponse.model_validate(
            simulation
        ),

        requested_baseline_states=(
            evidence.requested_baseline_states
        ),

        max_evidence_age_minutes=(
            evidence.max_evidence_age_minutes
        ),

        decisions=evidence.decisions,
    )


@router.post(
    "",
    response_model=EvidenceSimulationResponse,
    status_code=201,
)
def create_evidence_simulation(
    workspace_id: str,
    graph_id: str,
    payload: EvidenceSimulationCreate,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    graph = require_graph(
        workspace_id,
        graph_id,
        db,
    )

    config = GraphCreate(
        name=graph.name,
        nodes=graph.nodes,
        requirements=graph.requirements,
    )

    dataset_nodes = {
        node.id: node
        for node in config.nodes
        if node.kind == "dataset"
    }

    links = {}

    for link in payload.evidence_links:

        if link.node_id not in dataset_nodes:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Evidence links must identify "
                    "dataset nodes in this graph"
                ),
            )

        if link.node_id in links:
            raise HTTPException(
                status_code=422,
                detail=(
                    "Duplicate evidence links "
                    "are not allowed"
                ),
            )

        links[link.node_id] = link

    if set(payload.baseline_states) & set(dataset_nodes):
        raise HTTPException(
            status_code=422,
            detail=(
                "Dataset availability must be "
                "derived from recovery evidence, "
                "not manually overridden"
            ),
        )

    evaluated_at = datetime.now(timezone.utc)

    decisions = [
        resolve_node_evidence(
            workspace_id=workspace_id,
            node=dataset_nodes[node_id],
            link=links.get(node_id),
            evaluated_at=evaluated_at,
            max_evidence_age_minutes=(
                payload.max_evidence_age_minutes
            ),
            db=db,
        )
        for node_id in sorted(dataset_nodes)
    ]

    effective_states = dict(
        payload.baseline_states
    )

    for decision in decisions:
        effective_states[decision.node_id] = (
            decision.effective_state
        )

    nodes = [
        DependencyNode(
            id=node.id,
            label=node.label,
            kind=node.kind,
            critical=node.critical,
        )
        for node in config.nodes
    ]

    requirements = [
        RequirementGroup(
            dependent_id=group.dependent_id,
            group_id=group.group_id,
            prerequisite_ids=tuple(
                group.prerequisite_ids
            ),
        )
        for group in config.requirements
    ]

    try:
        result = simulate_disruption(
            nodes=nodes,
            requirements=requirements,
            failed_node_ids=payload.failed_node_ids,
            baseline_states=effective_states,
        )

    except DependencyError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    result = replace(
        result,
        assumption=(
            "Dataset availability was derived from "
            "selected recovery verification evidence. "
            "Non-dataset availability remains a supplied "
            "assumption or model-derived state. "
            "Passing data checks does not establish "
            "independent evidence provenance, live system "
            "recovery or complete operational readiness."
        ),
    )

    simulation = SimulationRun(
        graph_id=graph.id,
        name=payload.name,
        engine_version=ENGINE_VERSION,
        failed_node_ids=list(
            result.failed_node_ids
        ),

        baseline_states=jsonable_encoder(
            effective_states
        ),

        result=jsonable_encoder(result),

        created_at=evaluated_at.isoformat(),
    )

    db.add(simulation)
    db.flush()

    evidence = EvidenceSimulationRecord(
        simulation_id=simulation.id,

        requested_baseline_states=jsonable_encoder(
            payload.baseline_states
        ),

        max_evidence_age_minutes=(
            payload.max_evidence_age_minutes
        ),

        decisions=jsonable_encoder(decisions),
    )

    db.add(evidence)
    db.commit()

    db.refresh(simulation)
    db.refresh(evidence)

    return make_response(
        simulation,
        evidence,
    )


@router.get(
    "/{simulation_id}",
    response_model=EvidenceSimulationResponse,
)
def get_evidence_simulation(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session = Depends(get_session),
):
    simulation = get_simulation(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    evidence = db.get(
        EvidenceSimulationRecord,
        simulation_id,
    )

    if evidence is None:
        raise HTTPException(
            status_code=404,
            detail="Evidence-linked simulation not found",
        )

    return make_response(
        simulation,
        evidence,
    )
