from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class RecoveryPolicyRecord(Base):
    __tablename__ = "recovery_policies"

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    workspace_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "workspaces.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    config: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=lambda: datetime.now(
            timezone.utc
        ).isoformat(),
    )


class RecoveryRun(Base):
    __tablename__ = "recovery_runs"

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    policy_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "recovery_policies.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    dataset_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "datasets.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    engine_version: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    overall_status: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    evaluated_at: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    policy_snapshot: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    evidence: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    result: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )
