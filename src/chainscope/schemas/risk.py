import uuid
from datetime import datetime

from pydantic import BaseModel

from chainscope.common.enums import RuleCategory, Severity


class RiskRuleCreateRequest(BaseModel):
    name: str
    description: str | None = None
    category: RuleCategory
    severity: Severity
    weight: int = 10
    network_scope: str | None = None
    condition_config: dict
    observation_window_seconds: int = 3600
    cooldown_seconds: int = 3600


class RiskRuleResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    category: RuleCategory
    enabled: bool
    severity: Severity
    weight: int
    version: int
    condition_config: dict

    model_config = {"from_attributes": True}


class RiskFindingResponse(BaseModel):
    id: uuid.UUID
    network_id: str
    address: str
    rule_id: uuid.UUID
    severity: Severity
    score_contribution: int
    related_tx_hash: str | None
    evidence: dict
    occurred_at: datetime

    model_config = {"from_attributes": True}


class RiskScoreExplanationResponse(BaseModel):
    address: str
    total_score: int
    risk_level: str
    contributing_findings: list[dict]
    disclaimer: str = (
        "score reflects matches against configured rules on indexed public data; "
        "it is not proof of fraud, a legal conclusion, or financial advice"
    )
