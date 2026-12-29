from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.audit_models import AuditEvent
from backend.app.auth_models import UserAccount
from backend.app.database import get_session


router = APIRouter(
    prefix="/api/v1/workspaces/{workspace_id}",
    tags=["Audit Activity"],
)


AuditOutcome = Literal[
    "success",
    "denied",
    "failed",
]


class AuditEventResponse(BaseModel):

    id: str
    workspace_id: str

    actor_user_id: str
    actor_name: str | None
    actor_role: str

    action: str
    resource_type: str
    target_id: str | None

    outcome: AuditOutcome
    status_code: int
    occurred_at: str


class AuditEventPage(BaseModel):

    total: int
    limit: int
    offset: int
    items: list[AuditEventResponse]


@router.get(
    "/audit-events",
    response_model=AuditEventPage,
)
def list_audit_events(

    workspace_id: str,

    action: str | None = Query(
        default=None,
        max_length=80,
    ),

    outcome: AuditOutcome | None = None,

    offset: int = Query(
        default=0,
        ge=0,
    ),

    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),

    db: Session = Depends(get_session),
):

    conditions = [
        AuditEvent.workspace_id == workspace_id,
    ]

    if action is not None:
        conditions.append(
            AuditEvent.action == action
        )

    if outcome is not None:
        conditions.append(
            AuditEvent.outcome == outcome
        )

    total = db.scalar(
        select(func.count())
        .select_from(AuditEvent)
        .where(*conditions)
    ) or 0

    statement = (
        select(
            AuditEvent,
            UserAccount.display_name,
        )
        .outerjoin(
            UserAccount,
            UserAccount.id == AuditEvent.actor_user_id,
        )
        .where(*conditions)
        .order_by(
            AuditEvent.occurred_at.desc(),
            AuditEvent.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    items = []

    for event, actor_name in db.execute(statement).all():

        items.append(AuditEventResponse(
            id=event.id,
            workspace_id=event.workspace_id,
            actor_user_id=event.actor_user_id,
            actor_name=actor_name,
            actor_role=event.actor_role,
            action=event.action,
            resource_type=event.resource_type,
            target_id=event.target_id,
            outcome=event.outcome,
            status_code=event.status_code,
            occurred_at=event.occurred_at,
        ))

    return AuditEventPage(
        total=total,
        limit=limit,
        offset=offset,
        items=items,
    )
