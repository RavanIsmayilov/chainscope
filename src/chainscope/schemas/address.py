import uuid
from datetime import datetime

from pydantic import BaseModel

from chainscope.common.enums import LabelSource, RiskLevel
from chainscope.schemas.types import AmountStr


class AddressLabelResponse(BaseModel):
    id: uuid.UUID
    label: str
    source: LabelSource
    confidence: int

    model_config = {"from_attributes": True}


class AddressLabelCreateRequest(BaseModel):
    network_id: str
    address: str
    label: str
    confidence: int = 100


class RiskFindingSummary(BaseModel):
    id: uuid.UUID
    rule_id: uuid.UUID
    severity: str
    score_contribution: int
    occurred_at: datetime

    model_config = {"from_attributes": True}


class AddressProfileResponse(BaseModel):
    network_id: str
    address: str
    first_observed_block: int | None
    last_observed_block: int | None
    first_activity_at: datetime | None
    last_activity_at: datetime | None
    incoming_tx_count: int
    outgoing_tx_count: int
    failed_tx_count: int
    unique_counterparty_count: int
    native_received: AmountStr
    native_sent: AmountStr
    token_transfer_count: int
    is_contract: bool
    current_risk_score: int
    current_risk_level: RiskLevel
    is_watchlisted: bool
    labels: list[AddressLabelResponse]
    recent_findings: list[RiskFindingSummary]
    balance_disclaimer: str = (
        "native/token totals reflect indexed transfer history, not a confirmed on-chain balance"
    )
