from functools import lru_cache
from typing import Annotated

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHAINSCOPE_", env_file=".env", extra="ignore")

    environment: str = Field(default="development")
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    database_url: str = Field(
        default="postgresql+asyncpg://chainscope:chainscope@localhost:5432/chainscope",
        # The second name is what the Neon integration sets on Vercel.
        validation_alias=AliasChoices("CHAINSCOPE_DATABASE_URL", "DATABASE_URL_UNPOOLED"),
    )
    database_pool_size: int = Field(default=10)
    database_max_overflow: int = Field(default=10)

    jwt_secret_key: str = Field(default="change-me-in-production")
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_ttl_seconds: int = Field(default=900)
    jwt_refresh_token_ttl_seconds: int = Field(default=1_209_600)

    encryption_key: str = Field(default="0" * 64)

    cors_allow_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    trusted_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"]
    )

    networks_config_path: str = Field(default="examples/networks")

    indexer_batch_size: int = Field(default=25)
    indexer_max_concurrency: int = Field(default=4)
    indexer_poll_interval_seconds: float = Field(default=3.0)

    worker_concurrency: int = Field(default=4)
    worker_poll_interval_seconds: float = Field(default=1.0)
    job_lease_seconds: int = Field(default=60)
    job_max_attempts: int = Field(default=8)

    rpc_default_concurrency: int = Field(default=8)
    rpc_default_timeout_seconds: float = Field(default=10.0)
    rpc_max_retries: int = Field(default=5)
    rpc_rate_limit_per_second: float = Field(default=20.0)

    max_reorg_depth: int = Field(default=128)

    graph_max_nodes: int = Field(default=500)
    graph_max_edges: int = Field(default=2000)
    graph_max_depth: int = Field(default=4)

    alert_default_cooldown_seconds: int = Field(default=3600)

    webhook_timeout_seconds: float = Field(default=8.0)
    webhook_max_attempts: int = Field(default=6)
    webhook_max_redirects: int = Field(default=2)
    webhook_max_response_bytes: int = Field(default=65_536)

    csv_import_max_rows: int = Field(default=10_000)
    csv_import_max_bytes: int = Field(default=2_000_000)

    request_max_body_bytes: int = Field(default=5_000_000)

    log_level: str = Field(default="INFO")

    # Turns on the endpoint that deletes everything and loads the fictional data again.
    demo: bool = Field(default=False)
    cron_secret: str = Field(default="", validation_alias="CRON_SECRET")

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg(cls, value: str) -> str:
        """Hosting providers give a libpq URL. asyncpg calls sslmode "ssl" and has no channel_binding."""
        url = make_url(value)
        query = dict(url.query)
        query.pop("channel_binding", None)
        if "sslmode" in query:
            query["ssl"] = query.pop("sslmode")
        return url.set(drivername="postgresql+asyncpg", query=query).render_as_string(hide_password=False)

    @field_validator("cors_allow_origins", "trusted_hosts", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    def validate_critical(self) -> None:
        if self.environment == "production":
            if self.jwt_secret_key == "change-me-in-production":
                raise ValueError("jwt_secret_key must be set in production")
            if self.encryption_key == "0" * 64:
                raise ValueError("encryption_key must be set in production")
        if len(bytes.fromhex(self.encryption_key)) != 32:
            raise ValueError("encryption_key must be a 32-byte hex string")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_critical()
    return settings
