from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class WorkspaceAccessProfile(Base):
    __tablename__ = "workspace_access_profiles"

    __table_args__ = (
        ForeignKeyConstraint(
            ["workspace_id", "user_id"],
            [
                "workspace_memberships.workspace_id",
                "workspace_memberships.user_id",
            ],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "role IN ('administrator', 'analyst', 'viewer')",
            name="valid_workspace_access_role",
        ),
    )

    workspace_id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
    )

    user_id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
    )

    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
