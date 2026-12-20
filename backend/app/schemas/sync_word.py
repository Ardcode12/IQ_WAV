import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class SyncWordCreate(BaseModel):
    name: str
    bit_pattern: str
    description: Optional[str] = None


class SyncWordUpdate(BaseModel):
    name: Optional[str] = None
    bit_pattern: Optional[str] = None
    description: Optional[str] = None


class SyncWordRead(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    name: str
    bit_pattern: str
    description: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
