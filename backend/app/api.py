from fastapi import Request
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.authorization import (
    require_business_user,
)
from backend.app.auth_models import UserAccount
from backend.app.database import get_session
from backend.app.membership_models import (
    WorkspaceMembership,
)
from backend.app.models import Workspace
from backend.app.schemas import (
    WorkspaceCreate,
    WorkspaceResponse,
)


router = APIRouter(prefix="/api/v1")


@router.get("/health", tags=["Health"])
def health_check(
    db: Session = Depends(get_session),
):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )

    return {
        "status": "healthy",
        "service": "ExitDrill",
        "version": "0.1.0",
        "database": "connected",
    }


@router.post(
    "/workspaces",
    response_model=WorkspaceResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Workspaces"],
)
def create_workspace(
    request: Request,
    payload: WorkspaceCreate,
    db: Session = Depends(get_session),
    user: UserAccount = Depends(
        require_business_user
    ),
):
    workspace = Workspace(
        name=payload.name,
    )

    db.add(workspace)
    db.flush()

    membership = WorkspaceMembership(
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    )

    db.add(membership)

    db.commit()
    db.refresh(workspace)

    request.state.audit_workspace_id = workspace.id
    request.state.audit_actor_role = "owner"

    return workspace


@router.get(
    "/workspaces",
    response_model=list[WorkspaceResponse],
    tags=["Workspaces"],
)
def list_workspaces(
    db: Session = Depends(get_session),
    user: UserAccount = Depends(
        require_business_user
    ),
):
    statement = (
        select(Workspace)
        .join(
            WorkspaceMembership,
            WorkspaceMembership.workspace_id
            == Workspace.id,
        )
        .where(
            WorkspaceMembership.user_id == user.id
        )
        .order_by(
            Workspace.created_at,
            Workspace.id,
        )
    )

    return list(db.scalars(statement).all())


@router.get(
    "/workspaces/{workspace_id}",
    response_model=WorkspaceResponse,
    tags=["Workspaces"],
)
def get_workspace(
    workspace_id: str,
    db: Session = Depends(get_session),
    user: UserAccount = Depends(
        require_business_user
    ),
):
    workspace = db.get(
        Workspace,
        workspace_id,
    )

    if workspace is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found",
        )

    return workspace
