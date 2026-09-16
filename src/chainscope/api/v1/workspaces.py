import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.schemas.workspace import (
    WorkspaceCreateRequest,
    WorkspaceMemberAddRequest,
    WorkspaceMemberResponse,
    WorkspaceResponse,
)
from chainscope.security.dependencies import (
    WorkspaceContext,
    get_current_user,
    get_db_session,
    get_workspace_context,
    require_role,
)
from chainscope.services.audit_service import AuditService
from chainscope.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("", response_model=WorkspaceResponse)
async def create_workspace(
    body: WorkspaceCreateRequest,
    current_user=Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> WorkspaceResponse:
    service = WorkspaceService(session)
    workspace = await service.create(body.name, current_user.id)
    await AuditService(session).record(
        workspace.id, current_user.id, "workspace.create", "workspace", str(workspace.id)
    )
    return WorkspaceResponse.model_validate(workspace)


@router.get("", response_model=list[WorkspaceResponse])
async def list_workspaces(
    current_user=Depends(get_current_user), session: AsyncSession = Depends(get_db_session)
) -> list[WorkspaceResponse]:
    service = WorkspaceService(session)
    workspaces = await service.list_for_user(current_user.id)
    return [WorkspaceResponse.model_validate(w) for w in workspaces]


@router.get("/{workspace_id}/members", response_model=list[WorkspaceMemberResponse])
async def list_members(
    workspace_id: uuid.UUID,
    context: WorkspaceContext = Depends(get_workspace_context),
    session: AsyncSession = Depends(get_db_session),
) -> list[WorkspaceMemberResponse]:
    service = WorkspaceService(session)
    members = await service.list_members(workspace_id)
    return [WorkspaceMemberResponse.model_validate(m) for m in members]


@router.post("/{workspace_id}/members", response_model=WorkspaceMemberResponse)
async def add_member(
    workspace_id: uuid.UUID,
    body: WorkspaceMemberAddRequest,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.OWNER)),
    session: AsyncSession = Depends(get_db_session),
) -> WorkspaceMemberResponse:
    service = WorkspaceService(session)
    member = await service.add_member(workspace_id, body.user_id, body.role)
    await AuditService(session).record(
        workspace_id, context.user.id, "workspace.member.add", "workspace_member", str(member.id)
    )
    return WorkspaceMemberResponse.model_validate(member)


@router.delete("/{workspace_id}/members/{user_id}")
async def remove_member(
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
    context: WorkspaceContext = Depends(require_role(WorkspaceRole.OWNER)),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    service = WorkspaceService(session)
    await service.remove_member(workspace_id, user_id)
    await AuditService(session).record(
        workspace_id, context.user.id, "workspace.member.remove", "workspace_member", str(user_id)
    )
    return {"status": "removed"}
