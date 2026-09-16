from sqlalchemy import select, update

from chainscope.models.token import Token, TokenTransfer
from chainscope.repositories.base import BaseRepository


class TokenRepository(BaseRepository):
    async def get_or_create_token(
        self, network_id: str, contract_address: str, standard: str
    ) -> Token:
        result = await self._session.execute(
            select(Token).where(
                Token.network_id == network_id, Token.contract_address == contract_address
            )
        )
        token = result.scalar_one_or_none()
        if token is None:
            token = Token(
                network_id=network_id, contract_address=contract_address, standard=standard
            )
            self._session.add(token)
            await self._session.flush()
        return token

    async def insert_transfer(self, transfer: TokenTransfer) -> TokenTransfer:
        self._session.add(transfer)
        await self._session.flush()
        return transfer

    async def mark_non_canonical_from(self, network_id: str, from_block_number: int) -> None:
        await self._session.execute(
            update(TokenTransfer)
            .where(
                TokenTransfer.network_id == network_id,
                TokenTransfer.block_number >= from_block_number,
            )
            .values(is_canonical=False)
        )

    async def list_for_address(
        self, network_id: str, address: str, limit: int, offset: int
    ) -> tuple[list[TokenTransfer], int]:
        base = select(TokenTransfer).where(
            TokenTransfer.network_id == network_id,
            TokenTransfer.is_canonical.is_(True),
            (TokenTransfer.from_address == address) | (TokenTransfer.to_address == address),
        )
        count_result = await self._session.execute(
            select(TokenTransfer.id).where(
                TokenTransfer.network_id == network_id,
                TokenTransfer.is_canonical.is_(True),
                (TokenTransfer.from_address == address) | (TokenTransfer.to_address == address),
            )
        )
        total = len(count_result.scalars().all())
        result = await self._session.execute(
            base.order_by(TokenTransfer.block_number.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total
