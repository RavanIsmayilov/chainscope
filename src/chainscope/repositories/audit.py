import uuid

from sqlalchemy import select

from chainscope.models.audit import AuditLog
from chainscope.repositories.base import BaseRepository


class AuditRepository(BaseRepository):
    async def add(
        self,
        workspace_id: uuid.UUID | None,
        actor_user_id: uuid.UUID | None,
        action: str,
        entity_type: str,
        entity_id: str | None,
        request_id: str | None,
        metadata: dict,
    ) -> AuditLog:
        entry = AuditLog(
            workspace_id=workspace_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            request_id=request_id,
            metadata_json=metadata,
        )
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def list_for_workspace(
        self, workspace_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[AuditLog], int]:
        base = select(AuditLog).where(AuditLog.workspace_id == workspace_id)
        count_result = await self._session.execute(
            select(AuditLog.id).where(AuditLog.workspace_id == workspace_id)
        )
        total = len(count_result.scalars().all())
        result = await self._session.execute(
            base.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total
