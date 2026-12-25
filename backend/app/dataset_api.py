from datetime import datetime, timezone
from pathlib import PurePosixPath

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.database import get_session
from backend.app.dataset_models import Dataset, DatasetRecord
from backend.app.dataset_schemas import (
    DatasetRecordsPage,
    DatasetResponse,
)
from backend.app.engine.ingestion import (
    IngestionError,
    MAX_FILE_BYTES,
)
from backend.app.engine.formats import (
    SUPPORTED_EXTENSIONS,
    parse_dataset,
)
from backend.app.models import Workspace


router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/datasets",
    tags=["Datasets"],
)


def require_workspace(workspace_id: str, db: Session):
    if db.get(Workspace, workspace_id) is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found",
        )


def require_dataset(
    workspace_id: str,
    dataset_id: str,
    db: Session,
):
    dataset = db.scalar(
        select(Dataset).where(
            Dataset.id == dataset_id,
            Dataset.workspace_id == workspace_id,
        )
    )

    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found",
        )

    return dataset


@router.post(
    "",
    response_model=DatasetResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_dataset(
    workspace_id: str,
    file: UploadFile = File(...),
    name: str = Form(..., min_length=1, max_length=150),
    source_system: str = Form(
        ..., min_length=1, max_length=150
    ),
    snapshot_at: datetime | None = Form(None),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    name = name.strip()
    source_system = source_system.strip()

    if not name or not source_system:
        raise HTTPException(
            status_code=422,
            detail="Name and source system must not be empty",
        )

    filename = PurePosixPath(
        (file.filename or "").replace("\\", "/")
    ).name

    if (
        PurePosixPath(filename).suffix.lower() not in SUPPORTED_EXTENSIONS
        or len(filename) > 255
    ):
        raise HTTPException(
            status_code=415,
            detail="A valid CSV, JSON or XLSX file is required",
        )

    if snapshot_at is not None:
        if snapshot_at.utcoffset() is None:
            raise HTTPException(
                status_code=422,
                detail="Snapshot timestamp must include timezone",
            )

        snapshot_at = snapshot_at.astimezone(timezone.utc)

    content = file.file.read(MAX_FILE_BYTES + 1)

    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File exceeds the 5 MB size limit",
        )

    try:
        parsed = parse_dataset(filename, content)
    except IngestionError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    dataset = Dataset(
        workspace_id=workspace_id,
        name=name,
        source_system=source_system,
        source_filename=filename,
        columns=parsed.columns,
        original_columns=parsed.original_columns,
        row_count=parsed.row_count,
        size_bytes=len(content),
        checksum=parsed.checksum,
        snapshot_at=(
            snapshot_at.isoformat(timespec="seconds")
            if snapshot_at is not None
            else None
        ),
    )

    db.add(dataset)
    db.flush()

    db.add_all([
        DatasetRecord(
            dataset_id=dataset.id,
            row_number=index,
            data=record,
        )
        for index, record in enumerate(
            parsed.records,
            start=1,
        )
    ])

    db.commit()
    db.refresh(dataset)

    return dataset


@router.get("", response_model=list[DatasetResponse])
def list_datasets(
    workspace_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    statement = (
        select(Dataset)
        .where(Dataset.workspace_id == workspace_id)
        .order_by(Dataset.imported_at, Dataset.id)
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


@router.get(
    "/{dataset_id}",
    response_model=DatasetResponse,
)
def get_dataset(
    workspace_id: str,
    dataset_id: str,
    db: Session = Depends(get_session),
):
    return require_dataset(workspace_id, dataset_id, db)


@router.get(
    "/{dataset_id}/records",
    response_model=DatasetRecordsPage,
)
def get_dataset_records(
    workspace_id: str,
    dataset_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_session),
):
    dataset = require_dataset(
        workspace_id,
        dataset_id,
        db,
    )

    statement = (
        select(DatasetRecord)
        .where(DatasetRecord.dataset_id == dataset_id)
        .order_by(DatasetRecord.row_number)
        .offset(offset)
        .limit(limit)
    )

    return {
        "dataset_id": dataset.id,
        "total": dataset.row_count,
        "offset": offset,
        "limit": limit,
        "records": list(db.scalars(statement).all()),
    }
