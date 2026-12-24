import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.enums import InvestigationStatus
from chainscope.common.errors import NotFoundError
from chainscope.common.types import normalize_address, utc_now
from chainscope.models.investigation import Investigation, InvestigationEvent, InvestigationNote
from chainscope.repositories.investigation import InvestigationRepository


class InvestigationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = InvestigationRepository(session)

    async def create(
        self,
        workspace_id: uuid.UUID,
        title: str,
        description: str | None,
        priority: int,
        created_by: uuid.UUID,
        related_addresses: list[str] | None = None,
    ) -> Investigation:
        investigation = Investigation(
            workspace_id=workspace_id,
            title=title,
            description=description,
            priority=priority,
            created_by_user_id=created_by,
            related_addresses=[normalize_address(a) for a in related_addresses or []],
        )
        created = await self._repository.create(investigation)
        await self._repository.add_event(
            InvestigationEvent(
                investigation_id=created.id,
                actor_user_id=created_by,
                event_type="created",
                payload={"title": title},
            )
        )
        return created

    async def get(self, workspace_id: uuid.UUID, investigation_id: uuid.UUID) -> Investigation:
        investigation = await self._repository.get(workspace_id, investigation_id)
        if investigation is None:
            raise NotFoundError("investigation not found")
        return investigation

    async def list_for_workspace(
        self, workspace_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Investigation], int]:
        return await self._repository.list_for_workspace(workspace_id, limit, offset)

    async def update_status(
        self,
        workspace_id: uuid.UUID,
        investigation_id: uuid.UUID,
        status: InvestigationStatus,
        actor_user_id: uuid.UUID,
    ) -> Investigation:
        investigation = await self.get(workspace_id, investigation_id)
        previous_status = investigation.status
        investigation.status = status
        if status in (InvestigationStatus.CLOSED, InvestigationStatus.ARCHIVED):
            investigation.closed_at = utc_now()
        await self._repository.add_event(
            InvestigationEvent(
                investigation_id=investigation.id,
                actor_user_id=actor_user_id,
                event_type="status_changed",
                payload={"from": previous_status.value, "to": status.value},
            )
        )
        await self._session.flush()
        return investigation

    async def add_note(
        self, workspace_id: uuid.UUID, investigation_id: uuid.UUID, body: str, author_user_id: uuid.UUID
    ) -> InvestigationNote:
        await self.get(workspace_id, investigation_id)
        note = InvestigationNote(
            investigation_id=investigation_id, author_user_id=author_user_id, body=body
        )
        created = await self._repository.add_note(note)
        await self._repository.add_event(
            InvestigationEvent(
                investigation_id=investigation_id,
                actor_user_id=author_user_id,
                event_type="note_added",
                payload={"note_id": str(created.id)},
            )
        )
        return created

    async def list_notes(self, workspace_id: uuid.UUID, investigation_id: uuid.UUID) -> list[InvestigationNote]:
        await self.get(workspace_id, investigation_id)
        return await self._repository.list_notes(investigation_id)
