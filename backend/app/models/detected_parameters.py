import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class DetectedParameters(Base):
    __tablename__ = "detected_parameters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True, index=True)

    # Sample rate
    sample_rate_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Modulation
    modulation_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    modulation_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0.0–1.0
    modulation_candidates: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)  # JSON list

    # FEC
    fec_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fec_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Interleaving
    interleaving_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    interleaving_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Signal characteristics
    snr_db: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    center_freq_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    signal_bandwidth: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    symbol_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="detected_parameters")
