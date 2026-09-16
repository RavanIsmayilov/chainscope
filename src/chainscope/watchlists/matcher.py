from chainscope.common.types import utc_now
from chainscope.repositories.watchlist import WatchlistRepository


class WatchlistMatcher:
    def __init__(self, repository: WatchlistRepository) -> None:
        self._repository = repository

    async def is_watchlisted(self, network_id: str, address: str, workspace_id) -> bool:
        entries = await self._repository.find_entries_for_address(network_id, address, workspace_id)
        now = utc_now()
        active = [e for e in entries if e.expires_at is None or e.expires_at > now]
        return bool(active)

    async def matching_entries(self, network_id: str, address: str, workspace_id):
        entries = await self._repository.find_entries_for_address(network_id, address, workspace_id)
        now = utc_now()
        return [e for e in entries if e.expires_at is None or e.expires_at > now]
