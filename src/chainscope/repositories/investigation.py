import uuid

from sqlalchemy import select

from chainscope.models.investigation import Investigation, InvestigationEvent, InvestigationNote
from chainscope.repositories.base import BaseRepository


class InvestigationRepository(BaseRepository):
    async def get(
        self, workspace_id: uuid.UUID, investigation_id: uuid.UUID
    ) -> Investigation | None:
        result = await self._session.execute(
            select(Investigation).where(
                Investigation.id == investigation_id, Investigation.workspace_id == workspace_id
            )
        )
        return result.scalar_one_or_none()

    async def list_for_workspace(
        self, workspace_id: uuid.UUID, limit: int, offset: int
    ) -> tuple[list[Investigation], int]:
        count_result = await self._session.execute(
            select(Investigation.id).where(Investigation.workspace_id == workspace_id)
        )
        total = len(count_result.scalars().all())
        result = await self._session.execute(
            select(Investigation)
            .where(Investigation.workspace_id == workspace_id)
            .order_by(Investigation.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().all()), total

    async def create(self, investigation: Investigation) -> Investigation:
        self._session.add(investigation)
        await self._session.flush()
        return investigation

    async def add_note(self, note: InvestigationNote) -> InvestigationNote:
        self._session.add(note)
        await self._session.flush()
        return note

    async def add_event(self, event: InvestigationEvent) -> InvestigationEvent:
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_notes(self, investigation_id: uuid.UUID) -> list[InvestigationNote]:
        result = await self._session.execute(
            select(InvestigationNote)
            .where(InvestigationNote.investigation_id == investigation_id)
            .order_by(InvestigationNote.created_at.asc())
        )
        return list(result.scalars().all())

    async def list_events(self, investigation_id: uuid.UUID) -> list[InvestigationEvent]:
        result = await self._session.execute(
            select(InvestigationEvent)
            .where(InvestigationEvent.investigation_id == investigation_id)
            .order_by(InvestigationEvent.created_at.asc())
        )
        return list(result.scalars().all())
