import uuid

from pydantic import BaseModel, Field

from chainscope.common.enums import WorkspaceRole


class WorkspaceCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)


class WorkspaceResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str

    model_config = {"from_attributes": True}


class WorkspaceMemberAddRequest(BaseModel):
    user_id: uuid.UUID
    role: WorkspaceRole


class WorkspaceMemberResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    role: WorkspaceRole

    model_config = {"from_attributes": True}
