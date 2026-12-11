"""the payments Plaid counted in each recurring stream, and "cancelled" as a kind of not-recurring answer

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-11 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0011'
down_revision: Union[str, Sequence[str], None] = '0010'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'recurring_stream_transactions',
        sa.Column('stream_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('recurring_streams.id', ondelete='CASCADE'), nullable=False),
        sa.Column('plaid_transaction_id', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('stream_id', 'plaid_transaction_id'),
    )
    op.add_column('recurring_answers', sa.Column('cancelled', sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('recurring_answers', 'cancelled')
    op.drop_table('recurring_stream_transactions')
