from fastapi import Request
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Response,
)
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.auth_models import UserAccount
from backend.app.authorization import (
    WorkspaceMembership,
    require_business_user,
)
from backend.app.database import get_session
from backend.app.permission_models import (
    WorkspaceAccessProfile,
)
from backend.app.permissions import (
    ROLE_PERMISSIONS,
    effective_role,
)


router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}",
    tags=["Workspace Access"],
)


AssignableRole = Literal[
    "administrator",
    "analyst",
    "viewer",
]


class MemberCreate(BaseModel):
    email: EmailStr
    role: AssignableRole


class MemberUpdate(BaseModel):
    role: AssignableRole


class MemberResponse(BaseModel):
    user_id: str
    email: str
    display_name: str
    is_active: bool
    role: str


class AccessResponse(BaseModel):
    workspace_id: str
    user_id: str
    role: str
    permissions: list[str]


def member_response(
    db: Session,
    membership: WorkspaceMembership,
    user: UserAccount,
) -> MemberResponse:

    return MemberResponse(
        user_id=user.id,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
        role=effective_role(db, membership),
    )


@router.get(
    "/access",
    response_model=AccessResponse,
)
def get_workspace_access(
    workspace_id: str,
    user: UserAccount = Depends(require_business_user),
    db: Session = Depends(get_session),
):
    membership = db.get(
        WorkspaceMembership,
        (workspace_id, user.id),
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found.",
        )

    role = effective_role(db, membership)

    return AccessResponse(
        workspace_id=workspace_id,
        user_id=user.id,
        role=role,
        permissions=sorted(
            ROLE_PERMISSIONS.get(role, frozenset())
        ),
    )


@router.get(
    "/memberships",
    response_model=list[MemberResponse],
)
def list_members(
    workspace_id: str,
    db: Session = Depends(get_session),
):
    statement = (
        select(WorkspaceMembership, UserAccount)
        .join(
            UserAccount,
            WorkspaceMembership.user_id == UserAccount.id,
        )
        .where(
            WorkspaceMembership.workspace_id
            == workspace_id
        )
        .order_by(UserAccount.email)
    )

    return [
        member_response(db, membership, user)
        for membership, user
        in db.execute(statement).all()
    ]


@router.post(
    "/memberships",
    response_model=MemberResponse,
    status_code=201,
)
def add_member(
    request: Request,
    workspace_id: str,
    payload: MemberCreate,
    db: Session = Depends(get_session),
):
    email = str(payload.email).strip().lower()

    user = db.scalar(
        select(UserAccount).where(
            UserAccount.email == email,
            UserAccount.is_active.is_(True),
        )
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Registered active user not found.",
        )

    if db.get(
        WorkspaceMembership,
        (workspace_id, user.id),
    ) is not None:

        raise HTTPException(
            status_code=409,
            detail="User is already a workspace member.",
        )

    membership = WorkspaceMembership(
        workspace_id=workspace_id,
        user_id=user.id,
        role="member",
    )

    profile = WorkspaceAccessProfile(
        workspace_id=workspace_id,
        user_id=user.id,
        role=payload.role,
    )

    try:
        db.add(membership)
        db.flush()
        db.add(profile)
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Membership could not be created.",
        )

    request.state.audit_target_id = user.id

    return member_response(db, membership, user)


@router.patch(
    "/memberships/{user_id}",
    response_model=MemberResponse,
)
def update_member(
    workspace_id: str,
    user_id: str,
    payload: MemberUpdate,
    db: Session = Depends(get_session),
):
    membership = db.get(
        WorkspaceMembership,
        (workspace_id, user_id),
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace member not found.",
        )

    if membership.role == "owner":
        raise HTTPException(
            status_code=403,
            detail="Owner membership cannot be changed.",
        )

    user = db.get(UserAccount, user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found.",
        )

    profile = db.get(
        WorkspaceAccessProfile,
        (workspace_id, user_id),
    )

    if profile is None:
        profile = WorkspaceAccessProfile(
            workspace_id=workspace_id,
            user_id=user_id,
            role=payload.role,
        )

        db.add(profile)

    else:
        profile.role = payload.role

    try:
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Membership could not be updated.",
        )

    return member_response(db, membership, user)


@router.delete(
    "/memberships/{user_id}",
    status_code=204,
)
def remove_member(
    workspace_id: str,
    user_id: str,
    db: Session = Depends(get_session),
):
    membership = db.get(
        WorkspaceMembership,
        (workspace_id, user_id),
    )

    if membership is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace member not found.",
        )

    if membership.role == "owner":
        raise HTTPException(
            status_code=403,
            detail="Owner membership cannot be removed.",
        )

    profile = db.get(
        WorkspaceAccessProfile,
        (workspace_id, user_id),
    )

    if profile is not None:
        db.delete(profile)
        db.flush()

    db.delete(membership)
    db.commit()

    return Response(status_code=204)
