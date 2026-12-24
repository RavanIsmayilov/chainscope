from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, DateTime, Index, Numeric, String, UniqueConstraint, exists
from sqlalchemy.orm import Mapped, column_property, mapped_column

from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Transaction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "transactions"
    __table_args__ = (
        UniqueConstraint("network_id", "tx_hash", name="uq_transaction_network_hash"),
        Index("ix_transactions_network_block", "network_id", "block_number"),
        Index("ix_transactions_from", "network_id", "from_address"),
        Index("ix_transactions_to", "network_id", "to_address"),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tx_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    block_number: Mapped[int] = mapped_column(BigInteger, nullable=False)
    block_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    transaction_index: Mapped[int] = mapped_column(BigInteger, nullable=False)
    from_address: Mapped[str] = mapped_column(String(42), nullable=False)
    to_address: Mapped[str | None] = mapped_column(String(42), nullable=True)
    value: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), nullable=False)
    gas_limit: Mapped[int] = mapped_column(BigInteger, nullable=False)
    gas_price: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), nullable=False)
    nonce: Mapped[int] = mapped_column(BigInteger, nullable=False)
    input_data: Mapped[str] = mapped_column(String, default="0x", nullable=False)
    is_contract_creation: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_contract_address: Mapped[str | None] = mapped_column(String(42), nullable=True)
    # When the block was made. created_at is when it was indexed, which can be much later.
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    if TYPE_CHECKING:
        failed: Mapped[bool]

    is_canonical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class TransactionReceipt(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "transaction_receipts"
    __table_args__ = (
        UniqueConstraint("network_id", "tx_hash", name="uq_receipt_network_hash"),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    tx_hash: Mapped[str] = mapped_column(String(66), nullable=False)
    status: Mapped[bool] = mapped_column(Boolean, nullable=False)
    gas_used: Mapped[int] = mapped_column(BigInteger, nullable=False)
    effective_gas_price: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), nullable=False)
    transaction_fee: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), nullable=False)
    log_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    is_canonical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


# A failed transaction stays on the chain, but its value never moved.
Transaction.failed = column_property(
    exists()
    .where(
        TransactionReceipt.network_id == Transaction.network_id,
        TransactionReceipt.tx_hash == Transaction.tx_hash,
        TransactionReceipt.is_canonical.is_(True),
        TransactionReceipt.status.is_(False),
    )
    .correlate_except(TransactionReceipt)
)
