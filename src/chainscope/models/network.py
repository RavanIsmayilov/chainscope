from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Network(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "networks"

    network_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    chain_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    native_currency_symbol: Mapped[str] = mapped_column(String(16), nullable=False)


class IndexerCheckpoint(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "indexer_checkpoints"

    network_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    latest_observed_block: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    latest_indexed_block: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    latest_confirmed_block: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    retry_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_successful_ingestion_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    degraded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    degraded_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)


class FailedBlockRange(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "failed_block_ranges"

    network_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    start_block: Mapped[int] = mapped_column(BigInteger, nullable=False)
    end_block: Mapped[int] = mapped_column(BigInteger, nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
