import uuid
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import String, DateTime, Float, Text, ForeignKey, Integer, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class EnumAsString(TypeDecorator):
    """
    Store a Python enum as a plain VARCHAR.

    The jobs table columns are VARCHAR in the schema, so a native PostgreSQL
    ENUM would fail under asyncpg. This keeps the typed Python enum API
    (`.value`, equality) while binding/reading plain strings.
    """

    impl = String
    cache_ok = True

    def __init__(self, enum_cls, length: int):
        self.enum_cls = enum_cls
        super().__init__(length)

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, self.enum_cls):
            return value.value
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return self.enum_cls(value)


class JobStage(str, enum.Enum):
    detect = "detect"
    demod = "demod"
    identify = "identify"
    deinterleave = "deinterleave"
    fec = "fec"
    correlate = "correlate"


class JobStatus(str, enum.Enum):
    queued = "queued"
    processing = "processing"
    complete = "complete"
    failed = "failed"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    stage: Mapped[JobStage] = mapped_column(EnumAsString(JobStage, 32), nullable=False)
    status: Mapped[JobStatus] = mapped_column(EnumAsString(JobStatus, 16), nullable=False, default=JobStatus.queued)
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 0–100
    celery_task_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    params_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON params used for this run
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=__import__("sqlalchemy").func.now())

    # Relationships
    project: Mapped["Project"] = relationship("Project", back_populates="jobs")
