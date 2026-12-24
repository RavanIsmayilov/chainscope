from datetime import datetime

from pydantic import BaseModel

from chainscope.common.enums import RiskLevel
from chainscope.schemas.types import AmountStr


class AnalyticsSummaryRequest(BaseModel):
    network_id: str | None = None
    range: str = "last_24h"
    start_time: datetime | None = None
    end_time: datetime | None = None


class RiskyAddress(BaseModel):
    address: str
    risk_score: int
    risk_level: RiskLevel


class ActivityBucket(BaseModel):
    start: datetime
    transaction_count: int
    native_value: AmountStr


class AnalyticsSummaryResponse(BaseModel):
    indexed_block_count: int
    indexed_transaction_count: int
    token_transfer_count: int
    unique_observed_addresses: int
    top_addresses_by_transaction_count: list[dict]
    riskiest_addresses: list[RiskyAddress]
    activity: list[ActivityBucket]
    risk_findings_by_severity: dict[str, int]
    alert_counts_by_state: dict[str, int]
    average_transaction_fee: str | None
    failed_transaction_percentage: float
    indexer_lag_blocks: int
    rpc_error_rate: float
    note: str
