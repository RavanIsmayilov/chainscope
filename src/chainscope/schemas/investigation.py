import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from chainscope.common.enums import InvestigationStatus


class InvestigationCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    priority: int = Field(default=2, ge=1, le=4)
    related_addresses: list[str] = Field(default_factory=list, max_length=100)


class InvestigationResponse(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: InvestigationStatus
    priority: int
    related_addresses: list[str]
    created_at: datetime
    closed_at: datetime | None

    model_config = {"from_attributes": True}


class InvestigationStatusUpdateRequest(BaseModel):
    status: InvestigationStatus


class InvestigationNoteCreateRequest(BaseModel):
    body: str = Field(min_length=1, max_length=8000)


class InvestigationNoteResponse(BaseModel):
    id: uuid.UUID
    body: str
    author_user_id: uuid.UUID | None
    created_at: datetime

    model_config = {"from_attributes": True}
