"""who sent each row or stream, cleaned from the bank's text, and his answers to "same payer?"

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-13 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0016'
down_revision: Union[str, Sequence[str], None] = '0015'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('transactions', sa.Column('payer_key', sa.Text(), nullable=True))
    op.add_column('recurring_streams', sa.Column('payer_key', sa.Text(), nullable=True))
    op.create_table(
        'payer_answers',
        sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('payer_key', sa.Text(), primary_key=True),
        sa.Column('same', sa.Boolean(), nullable=False),
        sa.Column('answered_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('payer_answers')
    op.drop_column('recurring_streams', 'payer_key')
    op.drop_column('transactions', 'payer_key')
