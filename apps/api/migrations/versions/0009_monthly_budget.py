"""a monthly budget on each category

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-10 21:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0009'
down_revision: Union[str, Sequence[str], None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('categories', sa.Column('monthly_budget', sa.Numeric(14, 2), nullable=True))
    op.create_check_constraint('ck_categories_monthly_budget', 'categories', 'monthly_budget > 0')


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint('ck_categories_monthly_budget', 'categories', type_='check')
    op.drop_column('categories', 'monthly_budget')
