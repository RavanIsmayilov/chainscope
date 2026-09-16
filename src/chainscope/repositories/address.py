import uuid

from sqlalchemy import select

from chainscope.models.address import Address, AddressLabel
from chainscope.repositories.base import BaseRepository


class AddressRepository(BaseRepository):
    async def get(self, network_id: str, address: str) -> Address | None:
        result = await self._session.execute(
            select(Address).where(Address.network_id == network_id, Address.address == address)
        )
        return result.scalar_one_or_none()

    async def get_or_create(self, network_id: str, address: str) -> Address:
        record = await self.get(network_id, address)
        if record is None:
            record = Address(network_id=network_id, address=address)
            self._session.add(record)
            await self._session.flush()
        return record

    async def list_labels(
        self, workspace_id: uuid.UUID | None, network_id: str, address: str
    ) -> list[AddressLabel]:
        conditions = [
            AddressLabel.network_id == network_id,
            AddressLabel.address == address,
            AddressLabel.superseded_at.is_(None),
        ]
        if workspace_id is not None:
            conditions.append(
                (AddressLabel.workspace_id == workspace_id) | (AddressLabel.workspace_id.is_(None))
            )
        else:
            conditions.append(AddressLabel.workspace_id.is_(None))
        result = await self._session.execute(select(AddressLabel).where(*conditions))
        return list(result.scalars().all())

    async def add_label(self, label: AddressLabel) -> AddressLabel:
        self._session.add(label)
        await self._session.flush()
        return label

    async def top_by_tx_count(self, network_id: str, limit: int) -> list[Address]:
        result = await self._session.execute(
            select(Address)
            .where(Address.network_id == network_id)
            .order_by((Address.incoming_tx_count + Address.outgoing_tx_count).desc())
            .limit(limit)
        )
        return list(result.scalars().all())
