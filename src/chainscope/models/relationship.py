from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class AddressRelationship(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "address_relationships"
    __table_args__ = (
        UniqueConstraint(
            "network_id", "address_a", "address_b", "asset_key", name="uq_address_relationship"
        ),
    )

    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    address_a: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    address_b: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    asset_key: Mapped[str] = mapped_column(String(80), nullable=False)
    transfer_count: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    total_value: Mapped[str] = mapped_column(Numeric(precision=78, scale=0), default="0", nullable=False)
    first_interaction_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_interaction_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
