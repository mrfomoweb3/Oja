"""created_at uses clock_timestamp

Revision ID: 0d9b9ce9461f
Revises: 5e9ea28439c8
Create Date: 2026-12-11 15:20:48.762616

"""
from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0d9b9ce9461f'
down_revision: str | Sequence[str] | None = '5e9ea28439c8'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


COLUMNS = [
    ("users", "created_at"), ("listings", "created_at"), ("threads", "created_at"), ("messages", "created_at"),
    ("offers", "created_at"), ("deals", "created_at"), ("agent_events", "created_at"), ("reports", "created_at"),
    ("telegram_updates", "received_at"),
]


def upgrade() -> None:
    for table, col in COLUMNS:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN {col} SET DEFAULT clock_timestamp()")


def downgrade() -> None:
    for table, col in COLUMNS:
        op.execute(f"ALTER TABLE {table} ALTER COLUMN {col} SET DEFAULT now()")
