from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.common.enums import TokenStandard
from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, value_enum


class Token(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "tokens"
    __table_args__ = (
        UniqueConstraint("network_id", "contract_address", name="uq_token_network_address"),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_address: Mapped[str] = mapped_column(String(42), nullable=False)
    standard: Mapped[TokenStandard] = mapped_column(value_enum(TokenStandard, name="token_standard"), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decimals: Mapped[int | None] = mapped_column(Integer, nullable=True)


class TokenTransfer(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "token_transfers"
    __table_args__ = (
        UniqueConstraint(
            "network_id", "tx_hash", "log_index", name="uq_token_transfer_network_tx_log"
        ),
        Index("ix_token_transfer_from", "network_id", "from_address"),
        Index("ix_token_transfer_to", "network_id", "to_address"),
        Index("ix_token_transfer_block", "network_id", "block_number"),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tx_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    log_index: Mapped[int] = mapped_column(BigInteger, nullable=False)
    block_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    token_contract_address: Mapped[str] = mapped_column(String(42), nullable=False)
    standard: Mapped[TokenStandard] = mapped_column(value_enum(TokenStandard, name="token_standard"), nullable=False)
    from_address: Mapped[str] = mapped_column(String(42), nullable=False)
    to_address: Mapped[str] = mapped_column(String(42), nullable=False)
    token_id: Mapped[str | None] = mapped_column(Numeric(precision=78, scale=0), nullable=True)
    amount: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), nullable=False)
    # When the block was made. created_at is when it was indexed, which can be much later.
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    is_canonical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
