from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)

from fastapi.encoders import jsonable_encoder

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
)

from sqlalchemy.orm import Session

from backend.app.database import get_session
from backend.app.graph_api import require_graph
from backend.app.graph_schemas import GraphResponse

from backend.app.evidence_api import get_evidence_simulation

from backend.app.recovery_api import (
    find_references,
    load_evidence,
    get_recovery_run,
)

from backend.app.recovery_schemas import (
    RecoveryRunResponse,
)

from backend.app.report_api import load_report
from backend.app.engine.report_html import render_report_html

from backend.app.engine.recovery_package import (
    PackageError,
    json_bytes,
    render_dataset_preview,
    render_workspace_index,
    build_recovery_package,
)


MAX_SOURCE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_ROWS = 20000


DatasetID = Annotated[
    str,
    StringConstraints(
        pattern=r"^[a-f0-9]{32}$",
    ),
]


class PackageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_ids: list[DatasetID] = Field(
        min_length=1,
        max_length=5,
    )

    confirm_sensitive_export: Literal[True]


router = APIRouter(
    prefix=(
        "/api/v1/workspaces/{workspace_id}"
        "/dependency-graphs/{graph_id}"
        "/evidence-simulations/{simulation_id}"
    ),
    tags=["Portable Recovery Packages"],
)


README_TEXT = """
EXITDRILL PORTABLE RECOVERY PACKAGE

1. Extract the ZIP archive into a protected folder.
2. Open index.html in your browser.
3. Browse the selected dataset previews.
4. Use the full JSON files for complete normalized records.
5. Review the historical simulation and impact report.
6. Inspect individual recovery verification results.

Dataset HTML previews contain up to 200 rows.
JSON files contain the complete exported records.

The package manifest lists SHA-256 checksums for
all files except manifest.json itself.

Checksums are not digital signatures. The archive
does not establish independent data authenticity.

Verification states are historical and may have
expired since the original simulation.

This package does not establish live operational
recovery or current operational readiness.

The archive may contain sensitive business data.
It is not encrypted. Protect it appropriately.
"""


@router.post(
    "/package",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/zip": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    },
                },
            },
        },
    },
)
def create_portable_recovery_package(
    workspace_id: str,
    graph_id: str,
    simulation_id: str,
    payload: PackageCreate,
    db: Session = Depends(get_session),
):
    saved = get_evidence_simulation(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    graph = require_graph(
        workspace_id,
        graph_id,
        db,
    )

    ids = set(payload.dataset_ids)

    if len(ids) != len(payload.dataset_ids):
        raise HTTPException(
            status_code=422,
            detail="Duplicate dataset IDs",
        )

    allowed_ids = {
        node.get("dataset_id")
        for node in graph.nodes
        if node.get("kind") == "dataset"
        and node.get("dataset_id")
    }

    if not ids.issubset(allowed_ids):
        raise HTTPException(
            status_code=422,
            detail=(
                "Only datasets linked to this dependency "
                "graph may be exported"
            ),
        )

    datasets = find_references(
        workspace_id,
        ids,
        db,
    )

    if set(datasets) != ids:
        raise HTTPException(
            status_code=404,
            detail="One or more datasets are unavailable",
        )

    if (
        sum(
            dataset.size_bytes
            for dataset in datasets.values()
        ) > MAX_SOURCE_BYTES

        or sum(
            dataset.row_count
            for dataset in datasets.values()
        ) > MAX_TOTAL_ROWS
    ):
        raise HTTPException(
            status_code=413,
            detail="Selected datasets exceed export limits",
        )

    report = load_report(
        workspace_id,
        graph_id,
        simulation_id,
        db,
    )

    files = {
        "README.txt": README_TEXT.encode("utf-8"),

        "graph.json": json_bytes(
            jsonable_encoder(
                GraphResponse.model_validate(graph)
            )
        ),

        "simulation.json": json_bytes(
            jsonable_encoder(saved)
        ),

        "impact-report.html": (
            render_report_html(report).encode("utf-8")
        ),
    }

    dataset_entries = []

    for dataset_id in sorted(ids):

        dataset = datasets[dataset_id]

        evidence, manifest = load_evidence(
            dataset,
            "candidate",
            db,
        )

        decisions = [
            item
            for item in saved.decisions
            if item.dataset_id == dataset_id
        ]

        for decision in decisions:

            if (
                decision.candidate_checksum is not None
                and decision.candidate_checksum != dataset.checksum
            ):
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Dataset checksum differs from "
                        "historical verification evidence"
                    ),
                )

            if (
                decision.policy_id
                and decision.recovery_run_id
            ):

                run = get_recovery_run(
                    workspace_id,
                    decision.policy_id,
                    decision.recovery_run_id,
                    db,
                )

                verification = (
                    RecoveryRunResponse.model_validate(run)
                )

                if verification.dataset_id != dataset_id:
                    raise HTTPException(
                        status_code=409,
                        detail="Verification dataset mismatch",
                    )

                files[
                    f"verification/{verification.id}.json"
                ] = json_bytes(
                    jsonable_encoder(verification)
                )

        data_file = f"datasets/{dataset_id}.json"
        preview_file = f"datasets/{dataset_id}.html"

        files[data_file] = json_bytes({
            "dataset": jsonable_encoder(manifest),
            "name": dataset.name,
            "columns": list(evidence.columns),

            "records": [
                {
                    "row_number": index,
                    "data": record,
                }
                for index, record in enumerate(
                    evidence.records,
                    start=1,
                )
            ],
        })

        files[preview_file] = render_dataset_preview(
            dataset.name,
            evidence.columns,
            evidence.records,
        )

        dataset_entries.append({
            "dataset_id": dataset_id,
            "name": dataset.name,
            "row_count": dataset.row_count,
            "source_checksum": dataset.checksum,
            "data_file": data_file,
            "preview_file": preview_file,

            "decisions": [
                jsonable_encoder(item)
                for item in decisions
            ],
        })

    files["index.html"] = render_workspace_index(
        saved.simulation.name,
        dataset_entries,
    )

    metadata = {
        "workspace_id": workspace_id,
        "graph_id": graph_id,
        "simulation_id": simulation_id,

        "created_at": datetime.now(
            timezone.utc
        ).isoformat(),

        "datasets": dataset_entries,

        "limitation": (
            "The package contains historical evidence and "
            "selected normalized datasets. It does not "
            "establish current operational recovery."
        ),
    }

    try:
        archive = build_recovery_package(
            files,
            metadata,
        )

    except PackageError as exc:
        raise HTTPException(
            status_code=413,
            detail=str(exc),
        ) from exc

    return Response(
        content=archive,
        media_type="application/zip",

        headers={
            "Content-Disposition": (
                'attachment; filename="exitdrill-recovery-'
                f'{simulation_id}.zip"'
            ),

            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
