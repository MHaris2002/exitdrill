from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=lambda: uuid4().hex,
    )

    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    source_system: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )

    source_filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    columns: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
    )

    original_columns: Mapped[list[str]] = mapped_column(
        JSON,
        nullable=False,
    )

    row_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    size_bytes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    checksum: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    snapshot_at: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
    )

    imported_at: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=lambda: datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        ),
    )


class DatasetRecord(Base):
    __tablename__ = "dataset_records"

    dataset_id: Mapped[str] = mapped_column(
        ForeignKey("datasets.id", ondelete="CASCADE"),
        primary_key=True,
    )

    row_number: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
    )

    data: Mapped[dict[str, str | None]] = mapped_column(
        JSON,
        nullable=False,
    )
