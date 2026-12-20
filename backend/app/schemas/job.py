import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class JobStatus(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    stage: str
    status: str
    progress: int
    celery_task_id: Optional[str]
    error_message: Optional[str]
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class JobRead(JobStatus):
    pass
