from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")


class AuditEvent(Base):

    __tablename__ = "audit_events"

    __table_args__ = (
        Index(
            "ix_audit_workspace_time",
            "workspace_id",
            "occurred_at",
            "id",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    workspace_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    actor_user_id: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    actor_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
    )

    resource_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    target_id: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    outcome: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    status_code: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    occurred_at: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=utc_timestamp,
    )
