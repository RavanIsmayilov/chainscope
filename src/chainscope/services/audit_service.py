import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.repositories.audit import AuditRepository


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = AuditRepository(session)

    async def record(
        self,
        workspace_id: uuid.UUID | None,
        actor_user_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        request_id: str | None = None,
        metadata: dict | None = None,
    ) -> None:
        await self._repository.add(
            workspace_id, actor_user_id, action, entity_type, entity_id, request_id, metadata or {}
        )
