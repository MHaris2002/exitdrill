from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_session
from backend.app.models import Workspace
from backend.app.dataset_models import Dataset
from backend.app.graph_models import DependencyGraph

from backend.app.graph_schemas import (
    GraphCreate,
    GraphSummary,
    GraphResponse,
    GraphAnalysisResponse,
    FailureImpactResponse,
)

from backend.app.engine.dependency import (
    DependencyError,
    DependencyModel,
    DependencyNode,
    RequirementGroup,
)


router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/dependency-graphs",
    tags=["Dependency Intelligence"],
)


def require_workspace(
    workspace_id: str,
    db: Session,
):
    workspace = db.get(Workspace, workspace_id)

    if workspace is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found",
        )

    return workspace


def require_graph(
    workspace_id: str,
    graph_id: str,
    db: Session,
):
    graph = db.scalar(
        select(DependencyGraph).where(
            DependencyGraph.id == graph_id,
            DependencyGraph.workspace_id == workspace_id,
        )
    )

    if graph is None:
        raise HTTPException(
            status_code=404,
            detail="Dependency graph not found",
        )

    return graph


def build_model(payload: GraphCreate) -> DependencyModel:
    nodes = [
        DependencyNode(
            id=node.id,
            label=node.label,
            kind=node.kind,
            critical=node.critical,
        )
        for node in payload.nodes
    ]

    requirements = [
        RequirementGroup(
            dependent_id=group.dependent_id,
            group_id=group.group_id,
            prerequisite_ids=tuple(group.prerequisite_ids),
        )
        for group in payload.requirements
    ]

    try:
        return DependencyModel(nodes, requirements)

    except DependencyError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


def validate_dataset_links(
    workspace_id: str,
    payload: GraphCreate,
    db: Session,
):
    dataset_ids = set()

    for node in payload.nodes:
        if node.dataset_id is None:
            continue

        if node.kind != "dataset":
            raise HTTPException(
                status_code=422,
                detail="Only dataset nodes may link to imported datasets",
            )

        dataset_ids.add(node.dataset_id)

    if not dataset_ids:
        return

    existing_ids = set(
        db.scalars(
            select(Dataset.id).where(
                Dataset.workspace_id == workspace_id,
                Dataset.id.in_(dataset_ids),
            )
        ).all()
    )

    if existing_ids != dataset_ids:
        raise HTTPException(
            status_code=422,
            detail="One or more linked datasets do not exist in this workspace",
        )


@router.post(
    "",
    response_model=GraphResponse,
    status_code=201,
)
def create_dependency_graph(
    workspace_id: str,
    payload: GraphCreate,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    build_model(payload)

    validate_dataset_links(
        workspace_id,
        payload,
        db,
    )

    graph = DependencyGraph(
        workspace_id=workspace_id,
        name=payload.name,
        nodes=[
            node.model_dump(mode="json")
            for node in payload.nodes
        ],
        requirements=[
            group.model_dump(mode="json")
            for group in payload.requirements
        ],
    )

    db.add(graph)
    db.commit()
    db.refresh(graph)

    return graph


@router.get(
    "",
    response_model=list[GraphSummary],
)
def list_dependency_graphs(
    workspace_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    statement = (
        select(DependencyGraph)
        .where(
            DependencyGraph.workspace_id == workspace_id
        )
        .order_by(
            DependencyGraph.created_at.desc(),
            DependencyGraph.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{graph_id}",
    response_model=GraphResponse,
)
def get_dependency_graph(
    workspace_id: str,
    graph_id: str,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    return require_graph(
        workspace_id,
        graph_id,
        db,
    )


@router.get(
    "/{graph_id}/analysis",
    response_model=GraphAnalysisResponse,
)
def analyse_dependency_graph(
    workspace_id: str,
    graph_id: str,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    graph = require_graph(
        workspace_id,
        graph_id,
        db,
    )

    payload = GraphCreate(
        name=graph.name,
        nodes=graph.nodes,
        requirements=graph.requirements,
    )

    model = build_model(payload)

    impacts = model.structural_single_points_of_failure()

    return GraphAnalysisResponse(
        graph_id=graph.id,
        node_count=len(payload.nodes),
        requirement_group_count=len(payload.requirements),
        root_ids=list(model.root_ids),
        topological_order=list(model.topological_order),
        single_points_of_failure=[
            FailureImpactResponse(
                failed_node_id=impact.failed_node_id,
                affected_nodes=list(impact.affected_nodes),
                affected_critical_processes=list(
                    impact.affected_critical_processes
                ),
            )
            for impact in impacts
        ],
        assumption=(
            "Hypothetical structural analysis assuming all root "
            "nodes are initially available. This is not verified "
            "operational recovery evidence."
        ),
    )
