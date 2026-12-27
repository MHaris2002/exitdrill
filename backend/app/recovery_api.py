from datetime import datetime, timezone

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
from backend.app.graph_api import require_workspace

from backend.app.dataset_api import require_dataset
from backend.app.dataset_models import (
    Dataset,
    DatasetRecord,
)

from backend.app.recovery_models import (
    RecoveryPolicyRecord,
    RecoveryRun,
)

from backend.app.recovery_schemas import (
    PolicyConfig,
    PolicyCreate,
    PolicySummary,
    PolicyResponse,
    EvidenceManifest,
    RecoveryRunCreate,
    RecoveryRunSummary,
    RecoveryRunResponse,
)

from backend.app.engine.recovery import (
    DatasetEvidence,
    RecoveryError,
    validate_policy,
    verify_recovery,
)


ENGINE_VERSION = "data-recovery-v1"

MAX_REFERENCE_DATASETS = 5
MAX_TOTAL_ROWS = 50000
MAX_TOTAL_BYTES = 25 * 1024 * 1024


router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}/recovery-policies",
    tags=["Recovery Verification"],
)


def require_policy(
    workspace_id: str,
    policy_id: str,
    db: Session,
):
    policy = db.scalar(
        select(RecoveryPolicyRecord).where(
            RecoveryPolicyRecord.id == policy_id,
            RecoveryPolicyRecord.workspace_id == workspace_id,
        )
    )

    if policy is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery policy not found",
        )

    return policy


def reference_ids(
    config: PolicyConfig,
) -> set[str]:

    return {
        rule.reference_dataset_id
        for rule in config.relationships
    }


def find_references(
    workspace_id: str,
    ids: set[str],
    db: Session,
):
    if not ids:
        return {}

    datasets = db.scalars(
        select(Dataset).where(
            Dataset.workspace_id == workspace_id,
            Dataset.id.in_(ids),
        )
    ).all()

    return {
        dataset.id: dataset
        for dataset in datasets
    }


def load_evidence(
    dataset: Dataset,
    role: str,
    db: Session,
):
    stored = db.scalars(
        select(DatasetRecord)
        .where(
            DatasetRecord.dataset_id == dataset.id
        )
        .order_by(
            DatasetRecord.row_number
        )
    ).all()

    if (
        len(stored) != dataset.row_count

        or any(
            record.row_number != index
            for index, record in enumerate(
                stored, start=1
            )
        )
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Dataset records do not match "
                "stored metadata"
            ),
        )

    manifest = EvidenceManifest(
        dataset_id=dataset.id,
        role=role,
        checksum=dataset.checksum,
        source_system=dataset.source_system,
        row_count=dataset.row_count,
        snapshot_at=dataset.snapshot_at,
        imported_at=dataset.imported_at,
    )

    evidence = DatasetEvidence(
        dataset_id=dataset.id,
        columns=tuple(dataset.columns),
        records=tuple(
            record.data
            for record in stored
        ),
        snapshot_at=manifest.snapshot_at,
    )

    return evidence, manifest


@router.post(
    "",
    response_model=PolicyResponse,
    status_code=201,
)
def create_recovery_policy(
    workspace_id: str,
    payload: PolicyCreate,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    try:
        validate_policy(
            None,
            payload.config.to_engine_policy(),
        )

    except RecoveryError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    ids = reference_ids(payload.config)

    if len(ids) > MAX_REFERENCE_DATASETS:
        raise HTTPException(
            status_code=422,
            detail="Too many reference datasets",
        )

    references = find_references(
        workspace_id,
        ids,
        db,
    )

    if set(references) != ids:
        raise HTTPException(
            status_code=422,
            detail=(
                "One or more reference datasets "
                "do not exist in this workspace"
            ),
        )

    policy = RecoveryPolicyRecord(
        workspace_id=workspace_id,
        name=payload.name,
        config=payload.config.model_dump(
            mode="json"
        ),
    )

    db.add(policy)
    db.commit()
    db.refresh(policy)

    return policy


@router.get(
    "",
    response_model=list[PolicySummary],
)
def list_recovery_policies(
    workspace_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    statement = (
        select(RecoveryPolicyRecord)
        .where(
            RecoveryPolicyRecord.workspace_id
            == workspace_id
        )
        .order_by(
            RecoveryPolicyRecord.created_at.desc(),
            RecoveryPolicyRecord.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{policy_id}",
    response_model=PolicyResponse,
)
def get_recovery_policy(
    workspace_id: str,
    policy_id: str,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    return require_policy(
        workspace_id,
        policy_id,
        db,
    )


@router.post(
    "/{policy_id}/runs",
    response_model=RecoveryRunResponse,
    status_code=201,
)
def execute_recovery_verification(
    workspace_id: str,
    policy_id: str,
    payload: RecoveryRunCreate,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    policy = require_policy(
        workspace_id,
        policy_id,
        db,
    )

    candidate = require_dataset(
        workspace_id,
        payload.dataset_id,
        db,
    )

    config = PolicyConfig.model_validate(
        policy.config
    )

    ids = reference_ids(config)

    if candidate.id in ids:
        raise HTTPException(
            status_code=422,
            detail=(
                "Candidate dataset cannot serve "
                "as its own reference evidence"
            ),
        )

    references = find_references(
        workspace_id,
        ids,
        db,
    )

    all_datasets = [
        candidate,
        *references.values(),
    ]

    if (
        sum(
            item.row_count
            for item in all_datasets
        ) > MAX_TOTAL_ROWS

        or sum(
            item.size_bytes
            for item in all_datasets
        ) > MAX_TOTAL_BYTES
    ):
        raise HTTPException(
            status_code=413,
            detail="Combined evidence exceeds verification limits",
        )

    evidence, manifest = load_evidence(
        candidate,
        "candidate",
        db,
    )

    manifests = [manifest]
    reference_evidence = {}

    for dataset_id in sorted(references):

        reference, reference_manifest = load_evidence(
            references[dataset_id],
            "reference",
            db,
        )

        reference_evidence[dataset_id] = reference

        manifests.append(reference_manifest)

    evaluated_at = datetime.now(timezone.utc)

    try:
        result = verify_recovery(
            dataset=evidence,
            policy=config.to_engine_policy(),
            evaluated_at=evaluated_at,
            references=reference_evidence,
        )

    except RecoveryError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    run = RecoveryRun(
        policy_id=policy.id,
        dataset_id=candidate.id,

        engine_version=ENGINE_VERSION,

        overall_status=result.overall_status.value,

        evaluated_at=evaluated_at.isoformat(),

        policy_snapshot=config.model_dump(
            mode="json"
        ),

        evidence=[
            item.model_dump(mode="json")
            for item in manifests
        ],

        result=jsonable_encoder(result),
    )

    db.add(run)
    db.commit()
    db.refresh(run)

    return run


@router.get(
    "/{policy_id}/runs",
    response_model=list[RecoveryRunSummary],
)
def list_recovery_runs(
    workspace_id: str,
    policy_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    require_policy(
        workspace_id,
        policy_id,
        db,
    )

    statement = (
        select(RecoveryRun)
        .where(
            RecoveryRun.policy_id == policy_id
        )
        .order_by(
            RecoveryRun.evaluated_at.desc(),
            RecoveryRun.id,
        )
        .offset(offset)
        .limit(limit)
    )

    return db.scalars(statement).all()


@router.get(
    "/{policy_id}/runs/{run_id}",
    response_model=RecoveryRunResponse,
)
def get_recovery_run(
    workspace_id: str,
    policy_id: str,
    run_id: str,
    db: Session = Depends(get_session),
):
    require_workspace(workspace_id, db)

    require_policy(
        workspace_id,
        policy_id,
        db,
    )

    run = db.scalar(
        select(RecoveryRun).where(
            RecoveryRun.id == run_id,
            RecoveryRun.policy_id == policy_id,
        )
    )

    if run is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery verification run not found",
        )

    return run
