from pydantic import BaseModel


class NetworkResponse(BaseModel):
    network_id: str
    display_name: str
    chain_id: int
    enabled: bool
    native_currency_symbol: str
    confirmation_depth: int


class IndexerStatusResponse(BaseModel):
    network_id: str
    latest_observed_block: int
    latest_indexed_block: int
    latest_confirmed_block: int
    canonical_epoch: int
    indexer_lag: int
    retry_attempts: int
    degraded: bool
    degraded_reason: str | None
    last_successful_ingestion_at: str | None
