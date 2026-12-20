import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Float, Text, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)  # 'wav' | 'iq'
    file_size_bytes: Mapped[Optional[int]] = mapped_column(nullable=True)
    known_center_freq: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Hz
    known_sample_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # samples/sec
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="projects")
    jobs: Mapped[list["Job"]] = relationship("Job", back_populates="project", cascade="all, delete-orphan", order_by="Job.started_at")
    detected_parameters: Mapped[Optional["DetectedParameters"]] = relationship("DetectedParameters", back_populates="project", uselist=False, cascade="all, delete-orphan")
    analysis_results: Mapped[list["AnalysisResult"]] = relationship("AnalysisResult", back_populates="project", cascade="all, delete-orphan")
