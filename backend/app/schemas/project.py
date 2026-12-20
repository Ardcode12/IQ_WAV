import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class ProjectCreate(BaseModel):
    name: str
    known_center_freq: Optional[float] = None
    known_sample_rate: Optional[float] = None
    notes: Optional[str] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = None
    known_center_freq: Optional[float] = None
    known_sample_rate: Optional[float] = None
    notes: Optional[str] = None


class ProjectSummary(BaseModel):
    id: uuid.UUID
    name: str
    source_filename: str
    file_type: str
    file_size_bytes: Optional[int]
    known_center_freq: Optional[float]
    known_sample_rate: Optional[float]
    created_at: datetime
    latest_job_status: Optional[str] = None
    detected_modulation: Optional[str] = None

    model_config = {"from_attributes": True}


class ProjectRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    source_filename: str
    stored_filename: str
    file_type: str
    file_size_bytes: Optional[int]
    known_center_freq: Optional[float]
    known_sample_rate: Optional[float]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
