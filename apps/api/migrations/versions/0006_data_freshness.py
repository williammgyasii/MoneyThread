"""when rows were first seen, when Plaid last reached each bank, and each reader's last visit

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-05 00:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Added bare, then given its default: rows already stored stay null rather than all reading this moment.
    op.add_column('transactions', sa.Column('first_seen_at', sa.DateTime(timezone=True), nullable=True))
    op.alter_column('transactions', 'first_seen_at', server_default=sa.func.now())
    op.add_column('bank_links', sa.Column('plaid_checked_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('transactions_seen_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'transactions_seen_at')
    op.drop_column('bank_links', 'plaid_checked_at')
    op.drop_column('transactions', 'first_seen_at')
