from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class RecentTransfer:
    counterparty: str
    direction: str
    value_wei: int
    occurred_at: datetime
    success: bool
    tx_hash: str


@dataclass(frozen=True)
class AddressEvaluationContext:
    network_id: str
    address: str
    address_first_activity_at: datetime | None
    recent_transfers: list[RecentTransfer]
    recent_token_transfers: list[RecentTransfer]
    matched_labels: list[str] = field(default_factory=list)
    watchlist_senders: set[str] = field(default_factory=set)
    watchlist_recipients: set[str] = field(default_factory=set)
    fan_in_senders: set[str] = field(default_factory=set)
    fan_out_recipients: set[str] = field(default_factory=set)
    circular_path: list[str] | None = None
    now: datetime | None = None
