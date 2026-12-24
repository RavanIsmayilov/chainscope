import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.types import normalize_address, normalize_hash
from chainscope.models.address import AddressLabel
from chainscope.models.alert import Alert
from chainscope.models.block import Block
from chainscope.models.investigation import Investigation
from chainscope.models.transaction import Transaction
from chainscope.models.watchlist import Watchlist, WatchlistEntry


class SearchService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def search(self, workspace_id: uuid.UUID, query: str, limit: int = 20) -> dict:
        results: dict[str, list] = {
            "transactions": [],
            "blocks": [],
            "addresses": [],
            "labels": [],
            "watchlists": [],
            "alerts": [],
            "investigations": [],
        }

        stripped = query.strip()

        try:
            tx_hash = normalize_hash(stripped)
            tx_result = await self._session.execute(
                select(Transaction).where(Transaction.tx_hash == tx_hash).limit(limit)
            )
            results["transactions"] = list(tx_result.scalars().all())
            block_by_hash = await self._session.execute(
                select(Block).where(Block.block_hash == tx_hash).limit(limit)
            )
            results["blocks"].extend(block_by_hash.scalars().all())
        except ValueError:
            pass

        try:
            address = normalize_address(stripped)
            label_result = await self._session.execute(
                select(AddressLabel).where(
                    AddressLabel.address == address,
                    (AddressLabel.workspace_id == workspace_id) | (AddressLabel.workspace_id.is_(None)),
                ).limit(limit)
            )
            results["labels"] = list(label_result.scalars().all())
            results["addresses"] = [address]
        except ValueError:
            pass

        if not results["addresses"]:
            named_result = await self._session.execute(
                select(AddressLabel).where(
                    AddressLabel.label.ilike(f"%{stripped}%"),
                    AddressLabel.superseded_at.is_(None),
                    (AddressLabel.workspace_id == workspace_id) | (AddressLabel.workspace_id.is_(None)),
                ).limit(limit)
            )
            results["labels"] = list(named_result.scalars().all())

        if stripped.isdigit():
            block_result = await self._session.execute(
                select(Block).where(Block.block_number == int(stripped)).limit(limit)
            )
            results["blocks"].extend(block_result.scalars().all())

        watchlist_result = await self._session.execute(
            select(Watchlist).where(
                Watchlist.workspace_id == workspace_id, Watchlist.name.ilike(f"%{stripped}%")
            ).limit(limit)
        )
        results["watchlists"] = list(watchlist_result.scalars().all())

        investigation_result = await self._session.execute(
            select(Investigation).where(
                Investigation.workspace_id == workspace_id, Investigation.title.ilike(f"%{stripped}%")
            ).limit(limit)
        )
        results["investigations"] = list(investigation_result.scalars().all())

        alert_result = await self._session.execute(
            select(Alert).where(
                Alert.workspace_id == workspace_id, Alert.explanation.ilike(f"%{stripped}%")
            ).limit(limit)
        )
        results["alerts"] = list(alert_result.scalars().all())

        return results
