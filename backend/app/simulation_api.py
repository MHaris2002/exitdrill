from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_session

from backend.app.graph_api import (
    require_workspace,
    require_graph,
)

from backend.app.graph_schemas import GraphCreate
from backend.app.simulation_models import SimulationRun

from backend.app.simulation_schemas import (
    SimulationCreate,
    SimulationSummary,
    SimulationResponse,
)

from backend.app.engine.dependency import (
    DependencyError,
    DependencyNode,
    RequirementGroup,
)

from backend.app.engine.simulation import (
    simulate_disruption,
)


ENGINE_VERSION = "dependency-simulation-v1"


router = APIRouter(
    prefix=(
        "/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs/{graph_id}/simulations"
    ),
    tags=["Disruption Simulations"],
)


@router.post(
    "",
    response_model=SimulationResponse,
    status_code=201,
)
def create_simulation(
    workspace_id: str,
    graph_id: str,
    payload: SimulationCreate,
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
            baseline_states=payload.baseline_states,
        )

    except DependencyError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    run = SimulationRun(
        graph_id=graph.id,
        name=payload.name,
        engine_version=ENGINE_VERSION,
        failed_node_ids=list(result.failed_node_ids),
        baseline_states=payload.model_dump(
            mode="json"
        )["baseline_states"],
        result=jsonable_encoder(result),
    )

    db.add(run)
    db.commit()
    db.refresh(run)

    return run


@router.get(
    "",
    response_model=list[SimulationSummary],
)
def list_simulations(
    workspace_id: str,
    graph_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    require_graph(
        workspace_id,
        graph_id,
        db,
    )

    statement = (
        select(SimulationRun)
        .where(
            SimulationRun.graph_id == graph_id
        )
        .order_by(
            SimulationRun.created_at.desc(),
            SimulationRun.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{simulation_id}",
    response_model=SimulationResponse,
)
def get_simulation(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    require_graph(
        workspace_id,
        graph_id,
        db,
    )

    run = db.scalar(
        select(SimulationRun).where(
            SimulationRun.id == simulation_id,
            SimulationRun.graph_id == graph_id,
        )
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Simulation not found",
        )

    return run
