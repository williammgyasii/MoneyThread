"""transactions he said are recurring: how often, since when, and what for

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-27 03:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0017'
down_revision: Union[str, Sequence[str], None] = '0016'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'recurring_marks',
        sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), primary_key=True),
        sa.Column('user_id', sa.UUID(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('match_name', sa.Text(), nullable=False),
        sa.Column('direction', sa.Text(), nullable=False),
        sa.Column('frequency', sa.Text(), nullable=False),
        sa.Column('started_on', sa.Date(), nullable=False),
        sa.Column('started_amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('purpose', sa.Text(), nullable=True),
        sa.Column('stopped', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('cancelled', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('marked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.UniqueConstraint('user_id', 'match_name', 'direction', name='uq_recurring_marks_name'),
        sa.CheckConstraint('char_length(purpose) <= 500', name='ck_recurring_marks_purpose_length'),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('recurring_marks')
