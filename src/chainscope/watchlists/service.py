import uuid
from dataclasses import asdict

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.common.errors import NotFoundError
from chainscope.common.types import normalize_address
from chainscope.config import Settings
from chainscope.models.watchlist import CsvImportResult, Watchlist, WatchlistEntry
from chainscope.repositories.watchlist import WatchlistRepository
from chainscope.watchlists.csv_import import import_watchlist_csv


class WatchlistService:
    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._repository = WatchlistRepository(session)

    async def create_watchlist(
        self, workspace_id: uuid.UUID, name: str, description: str | None, created_by: uuid.UUID
    ) -> Watchlist:
        watchlist = Watchlist(
            workspace_id=workspace_id,
            name=name,
            description=description,
            created_by_user_id=created_by,
        )
        return await self._repository.create(watchlist)

    async def list_watchlists(self, workspace_id: uuid.UUID) -> list[Watchlist]:
        return await self._repository.list_for_workspace(workspace_id)

    async def get_watchlist(self, workspace_id: uuid.UUID, watchlist_id: uuid.UUID) -> Watchlist:
        watchlist = await self._repository.get(workspace_id, watchlist_id)
        if watchlist is None:
            raise NotFoundError("watchlist not found")
        return watchlist

    async def add_entry(
        self,
        workspace_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        network_id: str,
        address: str,
        reason: str | None,
        severity,
        expires_at,
        added_by: uuid.UUID,
    ) -> WatchlistEntry:
        await self.get_watchlist(workspace_id, watchlist_id)
        normalized_address = normalize_address(address)
        entry = WatchlistEntry(
            watchlist_id=watchlist_id,
            network_id=network_id,
            address=normalized_address,
            reason=reason,
            severity=severity,
            expires_at=expires_at,
            added_by_user_id=added_by,
        )
        return await self._repository.add_entry(entry)

    async def remove_entry(self, workspace_id: uuid.UUID, watchlist_id: uuid.UUID, entry_id: uuid.UUID) -> None:
        await self.get_watchlist(workspace_id, watchlist_id)
        await self._repository.remove_entry(entry_id)

    async def list_entries(self, workspace_id: uuid.UUID, watchlist_id: uuid.UUID) -> list[WatchlistEntry]:
        await self.get_watchlist(workspace_id, watchlist_id)
        return await self._repository.list_entries(watchlist_id)

    async def import_csv(
        self,
        workspace_id: uuid.UUID,
        watchlist_id: uuid.UUID,
        file_bytes: bytes,
        imported_by: uuid.UUID,
    ) -> CsvImportResult:
        await self.get_watchlist(workspace_id, watchlist_id)
        row_results = await import_watchlist_csv(
            self._repository, self._settings, watchlist_id, imported_by, file_bytes
        )
        imported = sum(1 for r in row_results if r.success)
        failed = len(row_results) - imported
        record = CsvImportResult(
            watchlist_id=watchlist_id,
            total_rows=len(row_results),
            imported_rows=imported,
            failed_rows=failed,
            row_results=[asdict(r) for r in row_results],
            imported_by_user_id=imported_by,
        )
        return await self._repository.save_import_result(record)
