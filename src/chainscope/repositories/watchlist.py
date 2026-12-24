import uuid

from sqlalchemy import select

from chainscope.models.watchlist import CsvImportResult, Watchlist, WatchlistEntry
from chainscope.repositories.base import BaseRepository


class WatchlistRepository(BaseRepository):
    async def get(self, workspace_id: uuid.UUID, watchlist_id: uuid.UUID) -> Watchlist | None:
        result = await self._session.execute(
            select(Watchlist).where(
                Watchlist.id == watchlist_id, Watchlist.workspace_id == workspace_id
            )
        )
        return result.scalar_one_or_none()

    async def list_for_workspace(self, workspace_id: uuid.UUID) -> list[Watchlist]:
        result = await self._session.execute(
            select(Watchlist).where(Watchlist.workspace_id == workspace_id)
        )
        return list(result.scalars().all())

    async def create(self, watchlist: Watchlist) -> Watchlist:
        self._session.add(watchlist)
        await self._session.flush()
        return watchlist

    async def get_entry(
        self, watchlist_id: uuid.UUID, network_id: str, address: str
    ) -> WatchlistEntry | None:
        result = await self._session.execute(
            select(WatchlistEntry).where(
                WatchlistEntry.watchlist_id == watchlist_id,
                WatchlistEntry.network_id == network_id,
                WatchlistEntry.address == address,
            )
        )
        return result.scalar_one_or_none()

    async def add_entry(self, entry: WatchlistEntry) -> WatchlistEntry:
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def remove_entry(self, entry_id: uuid.UUID) -> None:
        entry = await self._session.get(WatchlistEntry, entry_id)
        if entry is not None:
            await self._session.delete(entry)
            await self._session.flush()

    async def list_entries(self, watchlist_id: uuid.UUID) -> list[WatchlistEntry]:
        result = await self._session.execute(
            select(WatchlistEntry).where(WatchlistEntry.watchlist_id == watchlist_id)
        )
        return list(result.scalars().all())

    async def workspaces_watching(self, network_id: str, addresses: set[str]) -> set[tuple[uuid.UUID, str]]:
        result = await self._session.execute(
            select(Watchlist.workspace_id, WatchlistEntry.address)
            .join(Watchlist, Watchlist.id == WatchlistEntry.watchlist_id)
            .where(WatchlistEntry.network_id == network_id, WatchlistEntry.address.in_(addresses))
        )
        return {(workspace_id, address) for workspace_id, address in result.all()}

    async def find_entries_for_address(
        self, network_id: str, address: str, workspace_id: uuid.UUID | None = None
    ) -> list[WatchlistEntry]:
        query = select(WatchlistEntry).join(
            Watchlist, Watchlist.id == WatchlistEntry.watchlist_id
        ).where(WatchlistEntry.network_id == network_id, WatchlistEntry.address == address)
        if workspace_id is not None:
            query = query.where(Watchlist.workspace_id == workspace_id)
        result = await self._session.execute(query)
        return list(result.scalars().all())

    async def save_import_result(self, record: CsvImportResult) -> CsvImportResult:
        self._session.add(record)
        await self._session.flush()
        return record
