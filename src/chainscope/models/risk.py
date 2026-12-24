import uuid
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from chainscope.common.enums import RuleCategory, Severity
from chainscope.database.base import Base
from chainscope.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin, value_enum


class RiskRule(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "risk_rules"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    category: Mapped[RuleCategory] = mapped_column(value_enum(RuleCategory, name="rule_category"), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    severity: Mapped[Severity] = mapped_column(value_enum(Severity, name="rule_severity"), nullable=False)
    weight: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    network_scope: Mapped[str | None] = mapped_column(String(64), nullable=True)
    condition_config: Mapped[dict] = mapped_column(JSONB, nullable=False)
    observation_window_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    cooldown_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class RiskEvaluation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "risk_evaluations"

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule_version: Mapped[int] = mapped_column(Integer, nullable=False)
    canonical_epoch_at_read: Mapped[int] = mapped_column(BigInteger, nullable=False)
    matched: Mapped[bool] = mapped_column(Boolean, nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    details: Mapped[dict] = mapped_column(JSONB, nullable=False)


class RiskFinding(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "risk_findings"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id", "rule_id", "address", "fingerprint", name="uq_risk_finding_fingerprint"
        ),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    network_id: Mapped[str] = mapped_column(String(64), nullable=False)
    address: Mapped[str] = mapped_column(String(42), nullable=False, index=True)
    rule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False, index=True
    )
    evaluation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("risk_evaluations.id", ondelete="CASCADE"), nullable=False
    )
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[Severity] = mapped_column(value_enum(Severity, name="finding_severity"), nullable=False)
    score_contribution: Mapped[int] = mapped_column(Integer, nullable=False)
    related_tx_hash: Mapped[str | None] = mapped_column(String(66), nullable=True)
    evidence: Mapped[dict] = mapped_column(JSONB, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
