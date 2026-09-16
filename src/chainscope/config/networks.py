import json
from pathlib import Path

from pydantic import BaseModel, Field


class RetryPolicy(BaseModel):
    max_retries: int = 5
    base_delay_seconds: float = 0.5
    max_delay_seconds: float = 20.0
    jitter_seconds: float = 0.25


class RateLimitPolicy(BaseModel):
    requests_per_second: float = 20.0
    burst: int = 40


class FinalizedBlockPolicy(BaseModel):
    mode: str = "confirmation_depth"
    poll_interval_seconds: float = 12.0


class NetworkConfig(BaseModel):
    network_id: str
    display_name: str
    chain_id: int
    rpc_url: str
    enabled: bool = True
    native_currency_symbol: str = "ETH"
    confirmation_depth: int = 12
    start_block: int = 0
    max_batch_size: int = 25
    request_timeout_seconds: float = 10.0
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    rate_limit: RateLimitPolicy = Field(default_factory=RateLimitPolicy)
    finalized_block_policy: FinalizedBlockPolicy = Field(default_factory=FinalizedBlockPolicy)


def load_networks(directory: str) -> dict[str, NetworkConfig]:
    path = Path(directory)
    networks: dict[str, NetworkConfig] = {}
    if not path.exists():
        return networks
    for file in sorted(path.glob("*.json")):
        data = json.loads(file.read_text())
        config = NetworkConfig.model_validate(data)
        networks[config.network_id] = config
    return networks
