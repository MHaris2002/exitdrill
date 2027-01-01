from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    graph_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "dependency_graphs.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    engine_version: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
    )

    failed_node_ids: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    baseline_states: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    result: Mapped[dict] = mapped_column(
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
