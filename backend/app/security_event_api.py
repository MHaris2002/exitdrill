from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Response,
)
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.auth_api import get_current_user
from backend.app.auth_models import UserAccount
from backend.app.database import get_session
from backend.app.security_event_models import (
    AccountSecurityEvent,
)


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Account Security"],
)


class SecurityEventResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True
    )

    id: str
    actor_user_id: str
    action: str
    outcome: Literal[
        "success",
        "denied",
        "failed",
    ]
    status_code: int
    occurred_at: str


class SecurityEventPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[SecurityEventResponse]


@router.get(
    "/security-events",
    response_model=SecurityEventPage,
)
def list_security_events(
    response: Response,
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    user: UserAccount = Depends(
        get_current_user
    ),
    db: Session = Depends(get_session),
):
    condition = (
        AccountSecurityEvent.actor_user_id
        == user.id
    )

    total = db.scalar(
        select(func.count())
        .select_from(AccountSecurityEvent)
        .where(condition)
    )

    events = db.scalars(
        select(AccountSecurityEvent)
        .where(condition)
        .order_by(
            AccountSecurityEvent.occurred_at.desc(),
            AccountSecurityEvent.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    response.headers["Cache-Control"] = "no-store"

    return SecurityEventPage(
        total=total or 0,
        limit=limit,
        offset=offset,
        items=[
            SecurityEventResponse.model_validate(
                event
            )
            for event in events
        ],
    )
