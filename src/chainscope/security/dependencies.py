import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.config import Settings, get_settings
from chainscope.database import get_database
from chainscope.models.user import User
from chainscope.repositories.user import UserRepository
from chainscope.repositories.workspace import WorkspaceRepository
from chainscope.security.jwt import decode_access_token

_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

_ROLE_RANK = {
    WorkspaceRole.VIEWER: 0,
    WorkspaceRole.INVESTIGATOR: 1,
    WorkspaceRole.ANALYST: 2,
    WorkspaceRole.OWNER: 3,
}


async def get_db_session() -> AsyncSession:
    database = get_database()
    async with database.session_scope() as session:
        yield session


async def get_current_user(
    token: str | None = Depends(_oauth2_scheme),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> User:
    if token is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    user_id = decode_access_token(settings, token)
    user = await UserRepository(session).get_by_id(user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "user not found or inactive")
    return user


@dataclass(frozen=True)
class WorkspaceContext:
    workspace_id: uuid.UUID
    role: WorkspaceRole
    user: User


async def get_workspace_context(
    x_workspace_id: str = Header(..., alias="X-Workspace-Id"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> WorkspaceContext:
    try:
        workspace_id = uuid.UUID(x_workspace_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid workspace id") from exc
    membership = await WorkspaceRepository(session).get_membership(workspace_id, current_user.id)
    if membership is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not a member of this workspace")
    return WorkspaceContext(workspace_id=workspace_id, role=membership.role, user=current_user)


def require_role(minimum_role: WorkspaceRole) -> object:
    async def dependency(
        context: WorkspaceContext = Depends(get_workspace_context),
    ) -> WorkspaceContext:
        if _ROLE_RANK[context.role] < _ROLE_RANK[minimum_role]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient workspace role")
        return context

    return dependency
