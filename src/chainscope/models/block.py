from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Block(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "blocks"
    __table_args__ = (
        UniqueConstraint("network_id", "block_hash", name="uq_block_network_hash"),
        Index("ix_blocks_network_number", "network_id", "block_number"),
        Index(
            "ix_blocks_canonical_lookup",
            "network_id",
            "block_number",
            postgresql_where="is_canonical = true",
        ),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    block_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    block_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    parent_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    gas_used: Mapped[int] = mapped_column(BigInteger, nullable=False)
    gas_limit: Mapped[int] = mapped_column(BigInteger, nullable=False)
    base_fee_per_gas: Mapped[str | None] = mapped_column(Numeric(precision=78, scale=0), nullable=True)
    transaction_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    is_canonical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    confirmation_state: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
