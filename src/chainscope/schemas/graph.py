from datetime import datetime

from pydantic import BaseModel, Field

from chainscope.schemas.types import AmountStr


class GraphQueryRequest(BaseModel):
    network_id: str
    address: str
    depth: int = Field(default=2, ge=1, le=6)
    direction: str = Field(default="both", pattern="^(in|out|both)$")
    include_native: bool = True
    include_tokens: bool = True
    min_transfer_value: str = "0"
    start_time: datetime | None = None
    end_time: datetime | None = None


class GraphNodeResponse(BaseModel):
    address: str
    labels: list[str]
    risk_level: str | None


class GraphEdgeResponse(BaseModel):
    source: str
    target: str
    asset_key: str
    total_value: AmountStr
    transaction_count: int
    first_interaction_at: datetime | None
    last_interaction_at: datetime | None


class GraphResponse(BaseModel):
    nodes: list[GraphNodeResponse]
    edges: list[GraphEdgeResponse]
