from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from backend.app.database import get_session
from backend.app.simulation_api import get_simulation
from backend.app.simulation_schemas import SimulationResponse

from backend.app.engine.reporting import (
    BusinessImpactReport,
    build_impact_report,
)

from backend.app.engine.report_html import (
    render_report_html,
)


router = APIRouter(
    prefix=(
        "/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs/{graph_id}"
        "/simulations/{simulation_id}"
    ),
    tags=["Business Impact Reports"],
)


def load_report(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session,
) -> BusinessImpactReport:

    run = get_simulation(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    saved = SimulationResponse.model_validate(run)

    return build_impact_report(
        simulation_id=saved.id,
        graph_id=saved.graph_id,
        name=saved.name,
        engine_version=saved.engine_version,
        created_at=saved.created_at,
        result=saved.result,
    )


@router.get(
    "/report",
    response_model=BusinessImpactReport,
)
def get_business_impact_report(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session = Depends(get_session),
):

    return load_report(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )


@router.get(
    "/report/download",
    response_class=HTMLResponse,
)
def download_business_impact_report(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    db: Session = Depends(get_session),
):

    report = load_report(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    return HTMLResponse(
        content=render_report_html(report),
        headers={
            "Content-Disposition": (
                'attachment; filename="exitdrill-impact-'
                f'{report.simulation_id}.html"'
            ),
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'none'; "
                "style-src 'unsafe-inline'; "
                "base-uri 'none'; "
                "form-action 'none'"
            ),
        },
    )
