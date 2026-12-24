"""time of the block on transactions and token transfers

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_TABLES = ("transactions", "token_transfers")


def upgrade() -> None:
    for table in _TABLES:
        op.add_column(table, sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True))
    op.execute(
        "UPDATE transactions t SET occurred_at = b.timestamp FROM blocks b "
        "WHERE b.network_id = t.network_id AND b.block_hash = t.block_hash"
    )
    op.execute(
        "UPDATE token_transfers tt SET occurred_at = t.occurred_at FROM transactions t "
        "WHERE t.network_id = tt.network_id AND t.tx_hash = tt.tx_hash"
    )
    for table in _TABLES:
        op.execute(f"UPDATE {table} SET occurred_at = created_at WHERE occurred_at IS NULL")
        op.alter_column(table, "occurred_at", nullable=False)
        op.create_index(f"ix_{table}_occurred_at", table, ["network_id", "occurred_at"])


def downgrade() -> None:
    for table in _TABLES:
        op.drop_index(f"ix_{table}_occurred_at", table)
        op.drop_column(table, "occurred_at")
