import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.common.enums import LabelSource, RiskLevel
from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, value_enum


class Address(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "addresses"
    __table_args__ = (
        UniqueConstraint("network_id", "address", name="uq_address_network_address"),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    address: Mapped[str] = mapped_column(String(42), nullable=False)

    first_observed_block: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    last_observed_block: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    first_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    incoming_tx_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    outgoing_tx_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    failed_tx_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    unique_counterparty_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    native_received: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), default="0", nullable=False)
    native_sent: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), default="0", nullable=False)
    token_transfer_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    is_contract: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    contract_creation_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    contract_creator_address: Mapped[str | None] = mapped_column(String(42), nullable=True)

    current_risk_score: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    current_risk_level: Mapped[RiskLevel] = mapped_column(
        value_enum(RiskLevel, name="risk_level"), default=RiskLevel.MINIMAL, nullable=False
    )
    last_evaluated_canonical_epoch: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)


class AddressLabel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "address_labels"

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True, index=True
    )
    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    source: Mapped[LabelSource] = mapped_column(value_enum(LabelSource, name="label_source"), nullable=False)
    confidence: Mapped[int] = mapped_column(BigInteger, default=100, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
