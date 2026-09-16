from sqlalchemy import select

from chainscope.models.relationship import AddressRelationship
from chainscope.repositories.base import BaseRepository


class RelationshipRepository(BaseRepository):
    async def get_or_create(
        self, network_id: str, address_a: str, address_b: str, asset_key: str
    ) -> AddressRelationship:
        low, high = sorted([address_a, address_b])
        result = await self._session.execute(
            select(AddressRelationship).where(
                AddressRelationship.network_id == network_id,
                AddressRelationship.address_a == low,
                AddressRelationship.address_b == high,
                AddressRelationship.asset_key == asset_key,
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            record = AddressRelationship(
                network_id=network_id, address_a=low, address_b=high, asset_key=asset_key
            )
            self._session.add(record)
            await self._session.flush()
        return record

    async def list_for_address(self, network_id: str, address: str) -> list[AddressRelationship]:
        result = await self._session.execute(
            select(AddressRelationship).where(
                AddressRelationship.network_id == network_id,
                (AddressRelationship.address_a == address)
                | (AddressRelationship.address_b == address),
            )
        )
        return list(result.scalars().all())
