from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class DependencyGraph(Base):
    __tablename__ = "dependency_graphs"

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    workspace_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    nodes: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    requirements: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )

    created_at: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).isoformat(),
    )
