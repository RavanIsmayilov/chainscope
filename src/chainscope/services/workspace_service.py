import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import WorkspaceRole
from chainscope.common.errors import ConflictError, NotFoundError
from chainscope.models.workspace import Workspace, WorkspaceMember
from chainscope.repositories.workspace import WorkspaceRepository

_SLUG_PATTERN = re.compile(r"[^a-z0-9-]+")


def _slugify(name: str) -> str:
    return _SLUG_PATTERN.sub("-", name.lower()).strip("-")


class WorkspaceService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = WorkspaceRepository(session)

    async def create(self, name: str, owner_user_id: uuid.UUID) -> Workspace:
        slug = _slugify(name)
        if await self._repository.get_by_slug(slug) is not None:
            slug = f"{slug}-{uuid.uuid4().hex[:6]}"
        workspace = Workspace(name=name, slug=slug)
        self._session.add(workspace)
        await self._session.flush()
        await self._repository.add_member(workspace.id, owner_user_id, WorkspaceRole.OWNER)
        return workspace

    async def list_for_user(self, user_id: uuid.UUID) -> list[Workspace]:
        return await self._repository.list_for_user(user_id)

    async def add_member(
        self, workspace_id: uuid.UUID, user_id: uuid.UUID, role: WorkspaceRole
    ) -> WorkspaceMember:
        existing = await self._repository.get_membership(workspace_id, user_id)
        if existing is not None:
            raise ConflictError("user is already a member of this workspace")
        return await self._repository.add_member(workspace_id, user_id, role)

    async def list_members(self, workspace_id: uuid.UUID) -> list[WorkspaceMember]:
        return await self._repository.list_members(workspace_id)

    async def remove_member(self, workspace_id: uuid.UUID, user_id: uuid.UUID) -> None:
        existing = await self._repository.get_membership(workspace_id, user_id)
        if existing is None:
            raise NotFoundError("membership not found")
        await self._repository.remove_member(workspace_id, user_id)
