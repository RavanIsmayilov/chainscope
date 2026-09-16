import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from chainscope.models.address import Address, AddressLabel
from chainscope.models.risk import RiskFinding
from chainscope.repositories.address import AddressRepository
from chainscope.repositories.risk import RiskEvaluationRepository
from chainscope.repositories.watchlist import WatchlistRepository


@dataclass(frozen=True)
class AddressProfile:
    address: Address
    labels: list[AddressLabel]
    is_watchlisted: bool
    recent_findings: list[RiskFinding]


class AddressProfileService:
    def __init__(self, session: AsyncSession) -> None:
        self._addresses = AddressRepository(session)
        self._watchlists = WatchlistRepository(session)
        self._risk = RiskEvaluationRepository(session)

    async def get_profile(
        self, workspace_id: uuid.UUID | None, network_id: str, address: str
    ) -> AddressProfile:
        record = await self._addresses.get_or_create(network_id, address)
        labels = await self._addresses.list_labels(workspace_id, network_id, address)
        watchlist_entries = await self._watchlists.find_entries_for_address(
            network_id, address, workspace_id
        )
        findings: list[RiskFinding] = []
        if workspace_id is not None:
            findings = await self._risk.list_findings_for_address(
                workspace_id, network_id, address, limit=25
            )
        return AddressProfile(
            address=record,
            labels=labels,
            is_watchlisted=bool(watchlist_entries),
            recent_findings=findings,
        )
