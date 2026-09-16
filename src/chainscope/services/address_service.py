from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.models.address import Address
from chainscope.models.transaction import Transaction, TransactionReceipt
from chainscope.repositories.address import AddressRepository


class AddressAggregationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._addresses = AddressRepository(session)

    async def recalculate(self, network_id: str, address: str) -> Address:
        record = await self._addresses.get_or_create(network_id, address)

        outgoing_result = await self._session.execute(
            select(Transaction).where(
                Transaction.network_id == network_id,
                Transaction.from_address == address,
                Transaction.is_canonical.is_(True),
            )
        )
        outgoing = list(outgoing_result.scalars().all())

        incoming_result = await self._session.execute(
            select(Transaction).where(
                Transaction.network_id == network_id,
                Transaction.to_address == address,
                Transaction.is_canonical.is_(True),
            )
        )
        incoming = list(incoming_result.scalars().all())

        counterparties = {tx.to_address for tx in outgoing if tx.to_address} | {
            tx.from_address for tx in incoming
        }

        failed_count = 0
        for tx in outgoing + incoming:
            receipt_result = await self._session.execute(
                select(TransactionReceipt).where(
                    TransactionReceipt.network_id == network_id,
                    TransactionReceipt.tx_hash == tx.tx_hash,
                    TransactionReceipt.is_canonical.is_(True),
                )
            )
            receipt = receipt_result.scalar_one_or_none()
            if receipt is not None and not receipt.status:
                failed_count += 1

        record.outgoing_tx_count = len(outgoing)
        record.incoming_tx_count = len(incoming)
        record.failed_tx_count = failed_count
        record.unique_counterparty_count = len(counterparties)
        record.native_sent = str(sum((Decimal(tx.value) for tx in outgoing), Decimal(0)))
        record.native_received = str(sum((Decimal(tx.value) for tx in incoming), Decimal(0)))

        all_blocks = [tx.block_number for tx in outgoing + incoming]
        if all_blocks:
            record.first_observed_block = min(all_blocks)
            record.last_observed_block = max(all_blocks)
        all_times = [tx.created_at for tx in outgoing + incoming]
        if all_times:
            record.first_activity_at = min(all_times)
            record.last_activity_at = max(all_times)

        await self._session.flush()
        return record
