"""blank merchant names become empty

Plaid sometimes sends "" for a transaction with no merchant; the sync now stores None,
and this clears the ones saved before.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03 01:40:00

"""
from typing import Sequence, Union

from alembic import op

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("update transactions set merchant_name = null where merchant_name = ''")
    op.execute("update recurring_streams set merchant_name = null where merchant_name = ''")


def downgrade() -> None:
    """Nothing to undo: an empty name and no name read the same."""
