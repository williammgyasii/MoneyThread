from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

metadata = MetaData(
    naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
)

MONEY = Numeric(14, 2)


def _id() -> Column:
    return Column("id", UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))


def _timestamp(name: str) -> Column:
    return Column(name, DateTime(timezone=True), nullable=False, server_default=func.now())


def _owner(name: str, table: str) -> Column:
    return Column(name, UUID(as_uuid=True), ForeignKey(f"{table}.id", ondelete="CASCADE"), nullable=False)


users = Table(
    "users",
    metadata,
    _id(),
    Column("email", Text, nullable=False, unique=True),
    # When the reader last opened Transactions; rows first seen after it are new to them.
    Column("transactions_seen_at", DateTime(timezone=True)),
    # The first posted day of transactions the reader keeps; the sync drops older ones. Null keeps everything.
    Column("history_starts_on", Date),
    _timestamp("created_at"),
)

bank_links = Table(
    "bank_links",
    metadata,
    _id(),
    _owner("user_id", "users"),
    Column("plaid_item_id", Text, nullable=False, unique=True),
    Column("institution_id", Text),
    Column("institution_name", Text, nullable=False),
    Column("access_token_encrypted", Text, nullable=False),
    Column("sync_cursor", Text),
    Column("last_synced_at", DateTime(timezone=True)),
    Column("logo", Text),
    Column("primary_color", Text),
    Column("url", Text),
    Column("branding_checked_at", DateTime(timezone=True)),
    # When Plaid last reached the bank for transactions (/item/get), which can be hours before our own sync.
    Column("plaid_checked_at", DateTime(timezone=True)),
    Column("sync_version", Integer, nullable=False, server_default=text("0")),
    _timestamp("created_at"),
    Index(None, "user_id"),
)

accounts = Table(
    "accounts",
    metadata,
    _id(),
    _owner("bank_link_id", "bank_links"),
    Column("plaid_account_id", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("official_name", Text),
    Column("mask", Text),
    Column("type", Text, nullable=False),
    Column("subtype", Text),
    Column("current_balance", MONEY),
    Column("available_balance", MONEY),
    Column("iso_currency_code", Text),
    # When the balance was asked of the bank live; empty when it is the one Plaid cached at the last sync.
    Column("balance_as_of", DateTime(timezone=True)),
    _timestamp("updated_at"),
    Index(None, "bank_link_id"),
)

liabilities = Table(
    "liabilities",
    metadata,
    _id(),
    Column("account_id", UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, unique=True),
    Column("kind", Text, nullable=False),
    # Amounts due and paid, as Plaid reports them: positive.
    Column("minimum_payment", MONEY),
    Column("next_payment_due_date", Date),
    Column("last_statement_balance", MONEY),
    Column("last_payment_amount", MONEY),
    Column("last_payment_date", Date),
    Column("interest_rate_percent", Numeric(7, 3)),
    Column("is_overdue", Boolean),
    Column("details", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    _timestamp("updated_at"),
)

recurring_streams = Table(
    "recurring_streams",
    metadata,
    _id(),
    _owner("account_id", "accounts"),
    Column("plaid_stream_id", Text, nullable=False, unique=True),
    Column("direction", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("merchant_name", Text),
    Column("frequency", Text, nullable=False),
    # Money in is positive, money out is negative, like transactions.
    Column("average_amount", MONEY, nullable=False),
    Column("last_amount", MONEY, nullable=False),
    Column("iso_currency_code", Text),
    Column("first_date", Date, nullable=False),
    Column("last_date", Date, nullable=False),
    Column("predicted_next_date", Date),
    Column("is_active", Boolean, nullable=False),
    Column("status", Text, nullable=False),
    Column("category", Text),
    Column("category_detailed", Text),
    _timestamp("updated_at"),
    Index(None, "account_id"),
)

# One balance per account per day (UTC), the day's last sync winning: the history a net worth chart is drawn from.
balance_snapshots = Table(
    "balance_snapshots",
    metadata,
    Column("account_id", UUID(as_uuid=True), ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("current_balance", MONEY, nullable=False),
)

transactions = Table(
    "transactions",
    metadata,
    _id(),
    _owner("account_id", "accounts"),
    Column("plaid_transaction_id", Text, nullable=False, unique=True),
    Column("date", Date, nullable=False),
    Column("authorized_date", Date),
    Column("name", Text, nullable=False),
    Column("merchant_name", Text),
    # Money in is positive, money out is negative (Plaid's sign, flipped on the way in).
    Column("amount", MONEY, nullable=False),
    Column("iso_currency_code", Text),
    Column("category", Text),
    Column("category_detailed", Text),
    Column("pending", Boolean, nullable=False),
    Column("datetime", DateTime(timezone=True)),
    Column("authorized_datetime", DateTime(timezone=True)),
    Column("payment_channel", Text),
    Column("logo_url", Text),
    Column("website", Text),
    Column("merchant_entity_id", Text),
    Column("category_confidence", Text),
    Column("original_description", Text),
    # none_as_null: Python None is SQL NULL, not the JSON value null.
    Column("location", JSONB(none_as_null=True)),
    Column("payment_meta", JSONB(none_as_null=True)),
    Column("counterparties", JSONB(none_as_null=True)),
    # When MoneyThread first stored the row; null for rows stored before 2026-12-05. Never updated.
    Column("first_seen_at", DateTime(timezone=True), server_default=func.now()),
    # When Plaid last changed the row; an unchanged re-send leaves it.
    _timestamp("updated_at"),
    Index(None, "account_id", "date"),
)
