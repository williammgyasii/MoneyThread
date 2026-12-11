"""the reader's own categories under a type, Plaid's codes mapped to them, rules, and each row's pick

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-05 03:00:00.000000

Schema only: each reader's starter list and the filing of their rows are done by `scripts/file_categories.py`, and by
every sync after it.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '0008'
down_revision: Union[str, Sequence[str], None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _id() -> sa.Column:
    return sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text('gen_random_uuid()'))


def _owner(name: str, table: str) -> sa.Column:
    return sa.Column(name, postgresql.UUID(as_uuid=True), sa.ForeignKey(f'{table}.id', ondelete='CASCADE'), nullable=False)


def _created_at() -> sa.Column:
    return sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'categories',
        _id(),
        _owner('user_id', 'users'),
        sa.Column('type', sa.Text(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('color', sa.Text(), nullable=False),
        sa.Column('icon', sa.Text(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True)),
        _created_at(),
        sa.UniqueConstraint('user_id', 'name', name='uq_categories_user_id'),
        sa.CheckConstraint("type in ('income', 'expense', 'transfer')", name='ck_categories_type'),
    )
    op.create_table(
        'plaid_category_map',
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('plaid_code', sa.Text(), primary_key=True),
        _owner('category_id', 'categories'),
    )
    op.create_table(
        'category_rules',
        _id(),
        _owner('user_id', 'users'),
        sa.Column('field', sa.Text(), nullable=False),
        sa.Column('match', sa.Text(), nullable=False),
        sa.Column('value', sa.Text(), nullable=False),
        _owner('category_id', 'categories'),
        sa.Column('position', sa.Integer(), nullable=False),
        _created_at(),
        sa.CheckConstraint("field in ('description', 'merchant')", name='ck_category_rules_field'),
        sa.CheckConstraint("match in ('contains', 'is')", name='ck_category_rules_match'),
        sa.CheckConstraint("length(trim(value)) > 0", name='ck_category_rules_value'),
    )
    op.create_index('ix_category_rules_user_id', 'category_rules', ['user_id'])
    op.add_column(
        'transactions',
        sa.Column('category_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('categories.id', ondelete='SET NULL')),
    )
    op.add_column('transactions', sa.Column('category_set_by', sa.Text()))
    op.add_column('transactions', sa.Column('rule_clash', postgresql.ARRAY(postgresql.UUID(as_uuid=True))))
    op.create_check_constraint(
        'ck_transactions_category_set_by', 'transactions', "category_set_by in ('plaid', 'rule', 'you')"
    )
    op.create_index('ix_transactions_category_id', 'transactions', ['category_id'])


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_transactions_category_id', table_name='transactions')
    op.drop_constraint('ck_transactions_category_set_by', 'transactions', type_='check')
    op.drop_column('transactions', 'rule_clash')
    op.drop_column('transactions', 'category_set_by')
    op.drop_column('transactions', 'category_id')
    op.drop_index('ix_category_rules_user_id', table_name='category_rules')
    op.drop_table('category_rules')
    op.drop_table('plaid_category_map')
    op.drop_table('categories')
