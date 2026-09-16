"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-01-01 00:00:00
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[Sequence[str], None] = None
depends_on: Union[Sequence[str], None] = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        *_timestamps(),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "refresh_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(128), nullable=False, unique=True),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"])

    op.create_table(
        "workspaces",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("slug", sa.String(160), nullable=False, unique=True),
        *_timestamps(),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"])

    workspace_role = postgresql.ENUM(
        "owner", "analyst", "investigator", "viewer", name="workspace_role", create_type=False
    )
    workspace_role.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "workspace_members",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", workspace_role, nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_member"),
    )
    op.create_index("ix_workspace_members_workspace_id", "workspace_members", ["workspace_id"])
    op.create_index("ix_workspace_members_user_id", "workspace_members", ["user_id"])

    op.create_table(
        "networks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("chain_id", sa.BigInteger, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("native_currency_symbol", sa.String(16), nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_networks_network_id", "networks", ["network_id"])

    op.create_table(
        "indexer_checkpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False, unique=True),
        sa.Column("latest_observed_block", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("latest_indexed_block", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("latest_confirmed_block", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("retry_attempts", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_successful_ingestion_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("degraded", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("degraded_reason", sa.String(500), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_indexer_checkpoints_network_id", "indexer_checkpoints", ["network_id"])

    op.create_table(
        "failed_block_ranges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("start_block", sa.BigInteger, nullable=False),
        sa.Column("end_block", sa.BigInteger, nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("resolved", sa.Boolean, nullable=False, server_default=sa.false()),
        *_timestamps(),
    )
    op.create_index("ix_failed_block_ranges_network_id", "failed_block_ranges", ["network_id"])

    op.create_table(
        "blocks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("block_number", sa.BigInteger, nullable=False),
        sa.Column("block_hash", sa.String(66), nullable=False),
        sa.Column("parent_hash", sa.String(66), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("gas_used", sa.BigInteger, nullable=False),
        sa.Column("gas_limit", sa.BigInteger, nullable=False),
        sa.Column("base_fee_per_gas", sa.Numeric(78, 0), nullable=True),
        sa.Column("transaction_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("is_canonical", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("confirmation_state", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "block_hash", name="uq_block_network_hash"),
    )
    op.create_index("ix_blocks_network_number", "blocks", ["network_id", "block_number"])
    op.execute(
        "CREATE INDEX ix_blocks_canonical_lookup ON blocks (network_id, block_number) "
        "WHERE is_canonical = true"
    )

    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("tx_hash", sa.String(66), nullable=False),
        sa.Column("block_number", sa.BigInteger, nullable=False),
        sa.Column("block_hash", sa.String(66), nullable=False),
        sa.Column("transaction_index", sa.BigInteger, nullable=False),
        sa.Column("from_address", sa.String(42), nullable=False),
        sa.Column("to_address", sa.String(42), nullable=True),
        sa.Column("value", sa.Numeric(78, 0), nullable=False),
        sa.Column("gas_limit", sa.BigInteger, nullable=False),
        sa.Column("gas_price", sa.Numeric(78, 0), nullable=False),
        sa.Column("nonce", sa.BigInteger, nullable=False),
        sa.Column("input_data", sa.String, nullable=False, server_default="0x"),
        sa.Column("is_contract_creation", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_contract_address", sa.String(42), nullable=True),
        sa.Column("is_canonical", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "tx_hash", name="uq_transaction_network_hash"),
    )
    op.create_index("ix_transactions_network_block", "transactions", ["network_id", "block_number"])
    op.create_index("ix_transactions_from", "transactions", ["network_id", "from_address"])
    op.create_index("ix_transactions_to", "transactions", ["network_id", "to_address"])

    op.create_table(
        "transaction_receipts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("tx_hash", sa.String(66), nullable=False),
        sa.Column("status", sa.Boolean, nullable=False),
        sa.Column("gas_used", sa.BigInteger, nullable=False),
        sa.Column("effective_gas_price", sa.Numeric(78, 0), nullable=False),
        sa.Column("transaction_fee", sa.Numeric(78, 0), nullable=False),
        sa.Column("log_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("is_canonical", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "tx_hash", name="uq_receipt_network_hash"),
    )

    token_standard = postgresql.ENUM(
        "erc20", "erc721", "erc1155", name="token_standard", create_type=False
    )
    token_standard.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("contract_address", sa.String(42), nullable=False),
        sa.Column("standard", token_standard, nullable=False),
        sa.Column("symbol", sa.String(32), nullable=True),
        sa.Column("name", sa.String(128), nullable=True),
        sa.Column("decimals", sa.Integer, nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "contract_address", name="uq_token_network_address"),
    )

    op.create_table(
        "token_transfers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("tx_hash", sa.String(66), nullable=False),
        sa.Column("log_index", sa.BigInteger, nullable=False),
        sa.Column("block_number", sa.BigInteger, nullable=False),
        sa.Column("token_contract_address", sa.String(42), nullable=False),
        sa.Column("standard", token_standard, nullable=False),
        sa.Column("from_address", sa.String(42), nullable=False),
        sa.Column("to_address", sa.String(42), nullable=False),
        sa.Column("token_id", sa.Numeric(78, 0), nullable=True),
        sa.Column("amount", sa.Numeric(78, 0), nullable=False),
        sa.Column("is_canonical", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "tx_hash", "log_index", name="uq_token_transfer_network_tx_log"),
    )
    op.create_index("ix_token_transfer_from", "token_transfers", ["network_id", "from_address"])
    op.create_index("ix_token_transfer_to", "token_transfers", ["network_id", "to_address"])
    op.create_index("ix_token_transfer_block", "token_transfers", ["network_id", "block_number"])

    risk_level = postgresql.ENUM(
        "minimal", "low", "moderate", "high", "critical", name="risk_level", create_type=False
    )
    risk_level.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "addresses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("first_observed_block", sa.BigInteger, nullable=True),
        sa.Column("last_observed_block", sa.BigInteger, nullable=True),
        sa.Column("first_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("incoming_tx_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("outgoing_tx_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("failed_tx_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("unique_counterparty_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("native_received", sa.Numeric(78, 0), nullable=False, server_default="0"),
        sa.Column("native_sent", sa.Numeric(78, 0), nullable=False, server_default="0"),
        sa.Column("token_transfer_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("is_contract", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("contract_creation_tx_hash", sa.String(66), nullable=True),
        sa.Column("contract_creator_address", sa.String(42), nullable=True),
        sa.Column("current_risk_score", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("current_risk_level", risk_level, nullable=False, server_default="minimal"),
        sa.Column("last_evaluated_canonical_epoch", sa.BigInteger, nullable=False, server_default="0"),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "address", name="uq_address_network_address"),
    )

    label_source = postgresql.ENUM("manual", "system", name="label_source", create_type=False)
    label_source.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "address_labels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("label", sa.String(160), nullable=False),
        sa.Column("source", label_source, nullable=False),
        sa.Column("confidence", sa.BigInteger, nullable=False, server_default="100"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_address_labels_workspace_id", "address_labels", ["workspace_id"])
    op.create_index("ix_address_labels_address", "address_labels", ["address"])

    op.create_table(
        "address_relationships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address_a", sa.String(42), nullable=False),
        sa.Column("address_b", sa.String(42), nullable=False),
        sa.Column("asset_key", sa.String(80), nullable=False),
        sa.Column("transfer_count", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("total_value", sa.Numeric(78, 0), nullable=False, server_default="0"),
        sa.Column("first_interaction_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_interaction_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("network_id", "address_a", "address_b", "asset_key", name="uq_address_relationship"),
    )
    op.create_index("ix_address_relationships_a", "address_relationships", ["address_a"])
    op.create_index("ix_address_relationships_b", "address_relationships", ["address_b"])

    op.create_table(
        "watchlists",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_watchlists_workspace_id", "watchlists", ["workspace_id"])

    watchlist_severity = postgresql.ENUM(
        "informational", "low", "medium", "high", "critical",
        name="watchlist_severity", create_type=False,
    )
    watchlist_severity.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "watchlist_entries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("watchlist_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("reason", sa.String(500), nullable=True),
        sa.Column("severity", watchlist_severity, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("added_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("watchlist_id", "network_id", "address", name="uq_watchlist_entry_address"),
    )
    op.create_index("ix_watchlist_entries_watchlist_id", "watchlist_entries", ["watchlist_id"])
    op.create_index("ix_watchlist_entries_address", "watchlist_entries", ["address"])

    op.create_table(
        "csv_import_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("watchlist_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("watchlists.id", ondelete="CASCADE"), nullable=False),
        sa.Column("total_rows", sa.Integer, nullable=False),
        sa.Column("imported_rows", sa.Integer, nullable=False),
        sa.Column("failed_rows", sa.Integer, nullable=False),
        sa.Column("row_results", postgresql.JSONB, nullable=False),
        sa.Column("imported_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_csv_import_results_watchlist_id", "csv_import_results", ["watchlist_id"])

    rule_category = postgresql.ENUM(
        "large_native_transfer", "large_token_transfer", "high_transaction_frequency",
        "rapid_fund_movement", "repeated_failed_transactions", "many_unique_counterparties",
        "labeled_address_interaction", "watchlist_funds_received", "watchlist_funds_sent",
        "circular_transfer_pattern", "fan_in_pattern", "fan_out_pattern",
        "dormant_address_activation", "new_address_large_transfer", "value_threshold",
        "count_threshold_window", name="rule_category", create_type=False,
    )
    rule_category.create(op.get_bind(), checkfirst=True)
    rule_severity = postgresql.ENUM(
        "informational", "low", "medium", "high", "critical",
        name="rule_severity", create_type=False,
    )
    rule_severity.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "risk_rules",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("category", rule_category, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("severity", rule_severity, nullable=False),
        sa.Column("weight", sa.Integer, nullable=False, server_default="10"),
        sa.Column("network_scope", sa.String(64), nullable=True),
        sa.Column("condition_config", postgresql.JSONB, nullable=False),
        sa.Column("observation_window_seconds", sa.Integer, nullable=False, server_default="3600"),
        sa.Column("cooldown_seconds", sa.Integer, nullable=False, server_default="3600"),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_risk_rules_workspace_id", "risk_rules", ["workspace_id"])

    op.create_table(
        "risk_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rule_version", sa.Integer, nullable=False),
        sa.Column("canonical_epoch_at_read", sa.BigInteger, nullable=False),
        sa.Column("matched", sa.Boolean, nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("details", postgresql.JSONB, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_risk_evaluations_workspace_id", "risk_evaluations", ["workspace_id"])
    op.create_index("ix_risk_evaluations_address", "risk_evaluations", ["address"])
    op.create_index("ix_risk_evaluations_rule_id", "risk_evaluations", ["rule_id"])

    finding_severity = postgresql.ENUM(
        "informational", "low", "medium", "high", "critical",
        name="finding_severity", create_type=False,
    )
    finding_severity.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "risk_findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("risk_rules.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("risk_evaluations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fingerprint", sa.String(128), nullable=False),
        sa.Column("severity", finding_severity, nullable=False),
        sa.Column("score_contribution", sa.Integer, nullable=False),
        sa.Column("related_tx_hash", sa.String(66), nullable=True),
        sa.Column("evidence", postgresql.JSONB, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("workspace_id", "rule_id", "address", "fingerprint", name="uq_risk_finding_fingerprint"),
    )
    op.create_index("ix_risk_findings_workspace_id", "risk_findings", ["workspace_id"])
    op.create_index("ix_risk_findings_address", "risk_findings", ["address"])
    op.create_index("ix_risk_findings_rule_id", "risk_findings", ["rule_id"])

    alert_type = postgresql.ENUM(
        "watched_address_sent", "watched_address_received", "risk_rule_match",
        "risk_level_increase", "graph_pattern", "indexer_unhealthy", "deep_reorg",
        name="alert_type", create_type=False,
    )
    alert_type.create(op.get_bind(), checkfirst=True)
    alert_severity = postgresql.ENUM(
        "informational", "low", "medium", "high", "critical",
        name="alert_severity", create_type=False,
    )
    alert_severity.create(op.get_bind(), checkfirst=True)
    alert_state = postgresql.ENUM(
        "open", "acknowledged", "investigating", "resolved", "dismissed",
        name="alert_state", create_type=False,
    )
    alert_state.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("network_id", sa.String(64), nullable=False),
        sa.Column("alert_type", alert_type, nullable=False),
        sa.Column("severity", alert_severity, nullable=False),
        sa.Column("related_address", sa.String(42), nullable=True),
        sa.Column("related_tx_hash", sa.String(66), nullable=True),
        sa.Column("related_rule_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("risk_rules.id", ondelete="SET NULL"), nullable=True),
        sa.Column("explanation", sa.String(2000), nullable=False),
        sa.Column("evidence_refs", postgresql.JSONB, nullable=False),
        sa.Column("state", alert_state, nullable=False, server_default="open"),
        sa.Column("fingerprint", sa.String(128), nullable=False),
        sa.Column("cooldown_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("workspace_id", "fingerprint", name="uq_alert_fingerprint"),
    )
    op.create_index("ix_alerts_workspace_id", "alerts", ["workspace_id"])

    op.create_table(
        "alert_state_transitions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("alert_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_state", alert_state, nullable=False),
        sa.Column("to_state", alert_state, nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("note", sa.String(1000), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_alert_state_transitions_alert_id", "alert_state_transitions", ["alert_id"])

    op.create_table(
        "webhook_channels",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("url", sa.String(2000), nullable=False),
        sa.Column("encrypted_secret", sa.LargeBinary, nullable=False),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        *_timestamps(),
    )
    op.create_index("ix_webhook_channels_workspace_id", "webhook_channels", ["workspace_id"])

    op.create_table(
        "alert_deliveries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("alert_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("alerts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("webhook_channel_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("webhook_channels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False, unique=True),
        sa.Column("attempt_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_response_status", sa.Integer, nullable=True),
        sa.Column("delivered", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("dead_lettered", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("history", postgresql.JSONB, nullable=False, server_default="[]"),
        *_timestamps(),
    )
    op.create_index("ix_alert_deliveries_alert_id", "alert_deliveries", ["alert_id"])
    op.create_index("ix_alert_deliveries_webhook_channel_id", "alert_deliveries", ["webhook_channel_id"])

    investigation_status = postgresql.ENUM(
        "open", "in_progress", "pending_review", "closed", "archived",
        name="investigation_status", create_type=False,
    )
    investigation_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "investigations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.String(4000), nullable=True),
        sa.Column("status", investigation_status, nullable=False, server_default="open"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="2"),
        sa.Column("assigned_user_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False, server_default="{}"),
        sa.Column("related_addresses", postgresql.ARRAY(sa.String(42)), nullable=False, server_default="{}"),
        sa.Column("related_tx_hashes", postgresql.ARRAY(sa.String(66)), nullable=False, server_default="{}"),
        sa.Column("related_alert_ids", postgresql.ARRAY(postgresql.UUID(as_uuid=True)), nullable=False, server_default="{}"),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_investigations_workspace_id", "investigations", ["workspace_id"])

    op.create_table(
        "investigation_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("body", sa.String(8000), nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_investigation_notes_investigation_id", "investigation_notes", ["investigation_id"])

    op.create_table(
        "investigation_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("investigation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_investigation_events_investigation_id", "investigation_events", ["investigation_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("workspace_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(160), nullable=False),
        sa.Column("entity_type", sa.String(80), nullable=False),
        sa.Column("entity_id", sa.String(80), nullable=True),
        sa.Column("request_id", sa.String(80), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB, nullable=False, server_default="{}"),
        *_timestamps(),
    )
    op.create_index("ix_audit_logs_workspace_id", "audit_logs", ["workspace_id"])

    job_type = postgresql.ENUM(
        "block_ingestion", "receipt_fetch", "token_transfer_extraction",
        "address_aggregate_update", "risk_evaluation", "graph_pattern_analysis",
        "alert_delivery", "historical_recalculation", name="job_type", create_type=False,
    )
    job_type.create(op.get_bind(), checkfirst=True)
    job_state = postgresql.ENUM(
        "pending", "leased", "processing", "completed", "failed", "cancelled",
        "dead_lettered", name="job_state", create_type=False,
    )
    job_state.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_type", job_type, nullable=False),
        sa.Column("state", job_state, nullable=False, server_default="pending"),
        sa.Column("priority", sa.Integer, nullable=False, server_default="100"),
        sa.Column("payload", postgresql.JSONB, nullable=False),
        sa.Column("idempotency_key", sa.String(200), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("worker_id", sa.String(120), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fencing_token", sa.BigInteger, nullable=False, server_default="0"),
        sa.Column("attempt_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer, nullable=False, server_default="8"),
        sa.Column("last_error", sa.String(2000), nullable=True),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("idempotency_key", name="uq_job_idempotency_key"),
    )
    op.create_index("ix_jobs_state", "jobs", ["state"])
    op.create_index("ix_jobs_available_at", "jobs", ["available_at"])


def downgrade() -> None:
    op.drop_table("jobs")
    op.drop_table("audit_logs")
    op.drop_table("investigation_events")
    op.drop_table("investigation_notes")
    op.drop_table("investigations")
    op.drop_table("alert_deliveries")
    op.drop_table("webhook_channels")
    op.drop_table("alert_state_transitions")
    op.drop_table("alerts")
    op.drop_table("risk_findings")
    op.drop_table("risk_evaluations")
    op.drop_table("risk_rules")
    op.drop_table("csv_import_results")
    op.drop_table("watchlist_entries")
    op.drop_table("watchlists")
    op.drop_table("address_relationships")
    op.drop_table("address_labels")
    op.drop_table("addresses")
    op.drop_table("token_transfers")
    op.drop_table("tokens")
    op.drop_table("transaction_receipts")
    op.drop_table("transactions")
    op.drop_table("blocks")
    op.drop_table("failed_block_ranges")
    op.drop_table("indexer_checkpoints")
    op.drop_table("networks")
    op.drop_table("workspace_members")
    op.drop_table("workspaces")
    op.drop_table("refresh_tokens")
    op.drop_table("users")

    for enum_name in [
        "job_state", "job_type", "investigation_status", "alert_state", "alert_severity",
        "alert_type", "finding_severity", "rule_severity", "rule_category",
        "watchlist_severity", "label_source", "risk_level", "token_standard",
        "workspace_role",
    ]:
        postgresql.ENUM(name=enum_name).drop(op.get_bind(), checkfirst=True)
