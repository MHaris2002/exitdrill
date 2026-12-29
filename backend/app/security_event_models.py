from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(
        timespec="microseconds"
    ).replace("+00:00", "Z")


class AccountSecurityEvent(Base):
    __tablename__ = "account_security_events"

    __table_args__ = (
        Index(
            "ix_security_actor_time",
            "actor_user_id",
            "occurred_at",
            "id",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    actor_user_id: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    action: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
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
        default=utc_timestamp,
        nullable=False,
    )
