import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.common.enums import AlertState, AlertType, Severity
from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, value_enum


class Alert(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "alerts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "fingerprint", name="uq_alert_fingerprint"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    alert_type: Mapped[AlertType] = mapped_column(value_enum(AlertType, name="alert_type"), nullable=False)
    severity: Mapped[Severity] = mapped_column(value_enum(Severity, name="alert_severity"), nullable=False)
    related_address: Mapped[str | None] = mapped_column(String(42), nullable=True)
    related_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    related_rule_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("risk_rules.id", ondelete="SET NULL"), nullable=True
    )
    explanation: Mapped[str] = mapped_column(String(2000), nullable=False)
    evidence_refs: Mapped[dict] = mapped_column(JSONB, nullable=False)
    state: Mapped[AlertState] = mapped_column(
        value_enum(AlertState, name="alert_state"), default=AlertState.OPEN, nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    cooldown_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class AlertStateTransition(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "alert_state_transitions"

    alert_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_state: Mapped[AlertState] = mapped_column(value_enum(AlertState, name="alert_state"), nullable=False)
    to_state: Mapped[AlertState] = mapped_column(value_enum(AlertState, name="alert_state"), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class WebhookChannel(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "webhook_channels"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    encrypted_secret: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AlertDelivery(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "alert_deliveries"

    alert_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    webhook_channel_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("webhook_channels.id", ondelete="CASCADE"), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_response_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dead_lettered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    history: Mapped[list[dict]] = mapped_column(JSONB, default=list, nullable=False)
