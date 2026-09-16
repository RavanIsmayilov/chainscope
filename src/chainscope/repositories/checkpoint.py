from sqlalchemy import select

from chainscope.models.network import FailedBlockRange, IndexerCheckpoint
from chainscope.repositories.base import BaseRepository


class CheckpointRepository(BaseRepository):
    async def get(self, network_id: str) -> IndexerCheckpoint | None:
        result = await self._session.execute(
            select(IndexerCheckpoint).where(IndexerCheckpoint.network_id == network_id)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, network_id: str) -> IndexerCheckpoint:
        checkpoint = await self.get(network_id)
        if checkpoint is None:
            checkpoint = IndexerCheckpoint(network_id=network_id)
            self._session.add(checkpoint)
            await self._session.flush()
        return checkpoint

    async def add_failed_range(
        self, network_id: str, start_block: int, end_block: int, reason: str
    ) -> FailedBlockRange:
        failed = FailedBlockRange(
            network_id=network_id, start_block=start_block, end_block=end_block, reason=reason
        )
        self._session.add(failed)
        await self._session.flush()
        return failed

    async def list_unresolved_gaps(self, network_id: str) -> list[FailedBlockRange]:
        result = await self._session.execute(
            select(FailedBlockRange).where(
                FailedBlockRange.network_id == network_id,
                FailedBlockRange.resolved.is_(False),
            )
        )
        return list(result.scalars().all())

    async def mark_gap_resolved(self, gap_id: object) -> None:
        gap = await self._session.get(FailedBlockRange, gap_id)
        if gap is not None:
            gap.resolved = True
            await self._session.flush()
