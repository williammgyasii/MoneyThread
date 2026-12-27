from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
    UniqueConstraint,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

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
    # No longer read or written (own-categories, 2026-12-05); dropped in a later release.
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
    # When Plaid first said he must sign in to the bank again (ITEM_LOGIN_REQUIRED); cleared by its next good sync.
    Column("login_needed_at", DateTime(timezone=True)),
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
    # Who sends or takes the money, cleaned from the description (payers.cleaning).
    Column("payer_key", Text),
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

# By Plaid's stream id: a sync deletes and re-adds the streams, and the answer has to outlive that.
recurring_answers = Table(
    "recurring_answers",
    metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("plaid_stream_id", Text, primary_key=True),
    Column("recurring", Boolean, nullable=False),
    # Not recurring because he stopped it, as against never recurring.
    Column("cancelled", Boolean, nullable=False, server_default=false()),
    _timestamp("answered_at"),
)

# His answer to "are these the same payer?", by the cleaned key; one per key. Yes shows every row and stream with
# the key by the key.
payer_answers = Table(
    "payer_answers",
    metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("payer_key", Text, primary_key=True),
    Column("same", Boolean, nullable=False),
    _timestamp("answered_at"),
)

# What he said is recurring, by name and direction; its payments are worked out from his rows when read.
recurring_marks = Table(
    "recurring_marks",
    metadata,
    _id(),
    _owner("user_id", "users"),
    # payers.naming.match_name of the row he marked.
    Column("match_name", Text, nullable=False),
    Column("direction", Text, nullable=False),
    Column("frequency", Text, nullable=False),
    # The marked row's day and amount: the first payment.
    Column("started_on", Date, nullable=False),
    Column("started_amount", MONEY, nullable=False),
    # What it's for, in his words.
    Column("purpose", Text, CheckConstraint("char_length(purpose) <= 500", name="ck_recurring_marks_purpose_length")),
    Column("stopped", Boolean, nullable=False, server_default=false()),
    Column("cancelled", Boolean, nullable=False, server_default=false()),
    _timestamp("marked_at"),
    UniqueConstraint("user_id", "match_name", "direction", name="uq_recurring_marks_name"),
)

# The payments Plaid counted in a stream, by Plaid's transaction id; replaced with the streams at each sync.
recurring_stream_transactions = Table(
    "recurring_stream_transactions",
    metadata,
    Column("stream_id", UUID(as_uuid=True), ForeignKey("recurring_streams.id", ondelete="CASCADE"), primary_key=True),
    Column("plaid_transaction_id", Text, primary_key=True),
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
    # Who sent or took the money, cleaned from the bank's text (payers.cleaning); written with the row.
    Column("payer_key", Text),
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
    # On a posted row, Plaid's id for the pending row it replaces.
    Column("pending_transaction_id", Text),
    # When MoneyThread first stored the row; null for rows stored before 2026-12-05. Never updated.
    Column("first_seen_at", DateTime(timezone=True), server_default=func.now()),
    # The reader's category for the row, and who chose it: 'you', a 'rule', or 'plaid' (its code, mapped). Null until
    # the row is first filed. The sync never writes these; filing does.
    Column("category_id", UUID(as_uuid=True), ForeignKey("categories.id", ondelete="SET NULL")),
    Column("category_set_by", Text),
    # Every rule that matched, when more than one did.
    Column("rule_clash", ARRAY(UUID(as_uuid=True))),
    # His own words about the row; the sync never writes it, and it moves with him when a pending row posts.
    Column("note", Text, CheckConstraint("char_length(note) <= 500", name="ck_transactions_note_length")),
    # When he deleted the row: hidden, and in no total, though balances still count it. The sync never writes it, and
    # it moves with him when a pending row posts. Null: not deleted.
    Column("deleted_at", DateTime(timezone=True)),
    # When Plaid last changed the row; an unchanged re-send leaves it.
    _timestamp("updated_at"),
    Index(None, "account_id", "date"),
    Index(None, "category_id"),
)

# Which text each row was embedded with, per Vectorize index. No foreign keys: a removed row's entry stays until its
# vector is dropped from the index (meaning.catching_up).
transaction_embeddings = Table(
    "transaction_embeddings",
    metadata,
    Column("transaction_id", UUID(as_uuid=True), primary_key=True),
    Column("index_name", Text, primary_key=True),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("text_md5", Text, nullable=False),
    _timestamp("embedded_at"),
)

# How many questions he asked Coin on his own calendar day; the words are never stored.
coin_questions = Table(
    "coin_questions",
    metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("day", Date, primary_key=True),
    Column("asked", Integer, nullable=False),
)

# The reader's categories, each under a type (income, expense or transfer); `position` orders them within it.
categories = Table(
    "categories",
    metadata,
    _id(),
    _owner("user_id", "users"),
    Column("type", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("color", Text, nullable=False),
    Column("icon", Text, nullable=False),
    Column("position", Integer, nullable=False),
    Column("archived_at", DateTime(timezone=True)),
    # The same amount every month; none means not budgeted.
    Column("monthly_budget", MONEY, CheckConstraint("monthly_budget > 0", name="ck_categories_monthly_budget")),
    _timestamp("created_at"),
    UniqueConstraint("user_id", "name"),
)

# Which of the reader's categories each Plaid code files a row in.
plaid_category_map = Table(
    "plaid_category_map",
    metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("plaid_code", Text, primary_key=True),
    _owner("category_id", "categories"),
)

# Files rows whose description or merchant matches `value`; the lowest `position` wins.
category_rules = Table(
    "category_rules",
    metadata,
    _id(),
    _owner("user_id", "users"),
    Column("field", Text, nullable=False),
    Column("match", Text, nullable=False),
    Column("value", Text, nullable=False),
    _owner("category_id", "categories"),
    Column("position", Integer, nullable=False),
    _timestamp("created_at"),
    Index(None, "user_id"),
)
