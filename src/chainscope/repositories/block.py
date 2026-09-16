from sqlalchemy import select, update

from chainscope.models.block import Block
from chainscope.repositories.base import BaseRepository


class BlockRepository(BaseRepository):
    async def get_by_number(self, network_id: str, block_number: int) -> Block | None:
        result = await self._session.execute(
            select(Block).where(
                Block.network_id == network_id,
                Block.block_number == block_number,
                Block.is_canonical.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def get_by_hash(self, network_id: str, block_hash: str) -> Block | None:
        result = await self._session.execute(
            select(Block).where(Block.network_id == network_id, Block.block_hash == block_hash)
        )
        return result.scalar_one_or_none()

    async def get_canonical_head(self, network_id: str) -> Block | None:
        result = await self._session.execute(
            select(Block)
            .where(Block.network_id == network_id, Block.is_canonical.is_(True))
            .order_by(Block.block_number.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def insert(self, block: Block) -> Block:
        self._session.add(block)
        await self._session.flush()
        return block

    async def mark_non_canonical_from(self, network_id: str, from_block_number: int) -> None:
        await self._session.execute(
            update(Block)
            .where(Block.network_id == network_id, Block.block_number >= from_block_number)
            .values(is_canonical=False)
        )

    async def list_range(self, network_id: str, start: int, end: int) -> list[Block]:
        result = await self._session.execute(
            select(Block)
            .where(
                Block.network_id == network_id,
                Block.block_number >= start,
                Block.block_number <= end,
                Block.is_canonical.is_(True),
            )
            .order_by(Block.block_number.asc())
        )
        return list(result.scalars().all())
