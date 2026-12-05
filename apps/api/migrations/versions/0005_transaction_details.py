"""transaction details and bank branding

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-04 10:12:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0005'
down_revision: Union[str, Sequence[str], None] = '0004'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TRANSACTION_COLUMNS = [
    ('datetime', sa.DateTime(timezone=True)),
    ('authorized_datetime', sa.DateTime(timezone=True)),
    ('payment_channel', sa.Text()),
    ('logo_url', sa.Text()),
    ('website', sa.Text()),
    ('merchant_entity_id', sa.Text()),
    ('category_confidence', sa.Text()),
    ('original_description', sa.Text()),
    ('location', postgresql.JSONB()),
    ('payment_meta', postgresql.JSONB()),
    ('counterparties', postgresql.JSONB()),
]

BANK_LINK_COLUMNS = [
    ('logo', sa.Text()),
    ('primary_color', sa.Text()),
    ('url', sa.Text()),
    ('branding_checked_at', sa.DateTime(timezone=True)),
]


def upgrade() -> None:
    """Upgrade schema."""
    for name, type_ in TRANSACTION_COLUMNS:
        op.add_column('transactions', sa.Column(name, type_, nullable=True))
    for name, type_ in BANK_LINK_COLUMNS:
        op.add_column('bank_links', sa.Column(name, type_, nullable=True))
    op.add_column('bank_links', sa.Column('sync_version', sa.Integer(), server_default=sa.text('0'), nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('bank_links', 'sync_version')
    for name, _ in reversed(BANK_LINK_COLUMNS):
        op.drop_column('bank_links', name)
    for name, _ in reversed(TRANSACTION_COLUMNS):
        op.drop_column('transactions', name)
