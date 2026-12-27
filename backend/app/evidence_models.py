from sqlalchemy import ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database import Base


class EvidenceSimulationRecord(Base):
    __tablename__ = "evidence_simulations"

    simulation_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey(
            "simulation_runs.id",
            ondelete="CASCADE",
        ),
        primary_key=True,
    )

    requested_baseline_states: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    max_evidence_age_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    decisions: Mapped[list] = mapped_column(
        JSON,
        nullable=False,
    )
