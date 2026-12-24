from datetime import datetime
from decimal import Decimal

from sqlalchemy import and_, func, select, update

from chainscope.models.transaction import Transaction, TransactionReceipt
from chainscope.repositories.base import BaseRepository


class TransactionRepository(BaseRepository):
    async def get_by_hash(self, network_id: str, tx_hash: str) -> Transaction | None:
        result = await self._session.execute(
            select(Transaction).where(
                Transaction.network_id == network_id,
                Transaction.tx_hash == tx_hash,
                Transaction.is_canonical.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def get_receipt(self, network_id: str, tx_hash: str) -> TransactionReceipt | None:
        result = await self._session.execute(
            select(TransactionReceipt).where(
                TransactionReceipt.network_id == network_id,
                TransactionReceipt.tx_hash == tx_hash,
                TransactionReceipt.is_canonical.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def insert(self, transaction: Transaction) -> Transaction:
        self._session.add(transaction)
        await self._session.flush()
        return transaction

    async def insert_receipt(self, receipt: TransactionReceipt) -> TransactionReceipt:
        self._session.add(receipt)
        await self._session.flush()
        return receipt

    async def mark_non_canonical_from(self, network_id: str, from_block_number: int) -> None:
        await self._session.execute(
            update(Transaction)
            .where(
                Transaction.network_id == network_id,
                Transaction.block_number >= from_block_number,
            )
            .values(is_canonical=False)
        )
        await self._session.execute(
            update(TransactionReceipt)
            .where(
                TransactionReceipt.network_id == network_id,
                TransactionReceipt.tx_hash.in_(
                    select(Transaction.tx_hash).where(
                        Transaction.network_id == network_id,
                        Transaction.block_number >= from_block_number,
                    )
                ),
            )
            .values(is_canonical=False)
        )

    async def search_filtered(
        self,
        network_id: str | None,
        from_block: int | None,
        to_block: int | None,
        start_time: datetime | None,
        end_time: datetime | None,
        address: str | None,
        min_value: Decimal | None,
        max_value: Decimal | None,
        success: bool | None,
        is_contract_interaction: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Transaction], int]:
        conditions = [Transaction.is_canonical.is_(True)]
        if network_id:
            conditions.append(Transaction.network_id == network_id)
        if from_block is not None:
            conditions.append(Transaction.block_number >= from_block)
        if to_block is not None:
            conditions.append(Transaction.block_number <= to_block)
        if start_time is not None:
            conditions.append(Transaction.occurred_at >= start_time)
        if end_time is not None:
            conditions.append(Transaction.occurred_at <= end_time)
        if address is not None:
            conditions.append(
                (Transaction.from_address == address) | (Transaction.to_address == address)
            )
        if min_value is not None:
            conditions.append(Transaction.value >= min_value)
        if max_value is not None:
            conditions.append(Transaction.value <= max_value)
        if is_contract_interaction is not None:
            conditions.append(Transaction.is_contract_creation.is_(is_contract_interaction))

        query = select(Transaction).where(and_(*conditions))
        if success is not None:
            query = query.join(
                TransactionReceipt,
                and_(
                    TransactionReceipt.network_id == Transaction.network_id,
                    TransactionReceipt.tx_hash == Transaction.tx_hash,
                ),
            ).where(TransactionReceipt.status.is_(success))

        count_query = select(func.count()).select_from(query.subquery())
        total = (await self._session.execute(count_query)).scalar_one()

        result = await self._session.execute(
            query.order_by(Transaction.block_number.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all()), total
