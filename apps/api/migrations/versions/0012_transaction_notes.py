"""his note on a row, and Plaid's link from a posted row to the pending one it replaces

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-11 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0012'
down_revision: Union[str, Sequence[str], None] = '0011'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('transactions', sa.Column('note', sa.Text(), nullable=True))
    op.create_check_constraint('ck_transactions_note_length', 'transactions', 'char_length(note) <= 500')
    op.add_column('transactions', sa.Column('pending_transaction_id', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('transactions', 'pending_transaction_id')
    op.drop_constraint('ck_transactions_note_length', 'transactions', type_='check')
    op.drop_column('transactions', 'note')
