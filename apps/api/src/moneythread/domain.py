from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

LiabilityKind = Literal["credit", "student", "mortgage"]
StreamDirection = Literal["inflow", "outflow"]


@dataclass(frozen=True)
class User:
    id: UUID
    email: str


@dataclass(frozen=True)
class BankLink:
    id: UUID
    user_id: UUID
    plaid_item_id: str
    institution_name: str
    access_token_encrypted: str
    sync_cursor: str | None
    last_synced_at: dt.datetime | None


@dataclass(frozen=True)
class AccountRecord:
    plaid_account_id: str
    name: str
    official_name: str | None
    mask: str | None
    type: str
    subtype: str | None
    current_balance: Decimal | None
    available_balance: Decimal | None
    iso_currency_code: str | None


@dataclass(frozen=True)
class TransactionRecord:
    plaid_transaction_id: str
    plaid_account_id: str
    date: dt.date
    authorized_date: dt.date | None
    name: str
    merchant_name: str | None
    amount: Decimal
    iso_currency_code: str | None
    category: str | None
    category_detailed: str | None
    pending: bool


@dataclass(frozen=True)
class SyncChanges:
    accounts: list[AccountRecord]
    upserts: list[TransactionRecord]
    removed_ids: list[str]
    next_cursor: str


@dataclass(frozen=True)
class AccountView:
    id: UUID
    bank_link_id: UUID
    institution_name: str
    name: str
    mask: str | None
    type: str
    subtype: str | None
    current_balance: Decimal | None
    available_balance: Decimal | None
    iso_currency_code: str | None
    balance_as_of: dt.datetime | None


@dataclass(frozen=True)
class LiabilityRecord:
    """A credit card's or loan's bill, as Plaid reports it: amounts due and paid are positive."""

    plaid_account_id: str
    kind: LiabilityKind
    minimum_payment: Decimal | None
    next_payment_due_date: dt.date | None
    last_statement_balance: Decimal | None
    last_payment_amount: Decimal | None
    last_payment_date: dt.date | None
    interest_rate_percent: Decimal | None
    is_overdue: bool | None
    details: dict[str, Any]


@dataclass(frozen=True)
class LiabilityView:
    account_id: UUID
    account_name: str
    mask: str | None
    institution_name: str
    kind: str
    minimum_payment: Decimal | None
    next_payment_due_date: dt.date | None
    last_statement_balance: Decimal | None
    interest_rate_percent: Decimal | None
    is_overdue: bool | None
    iso_currency_code: str | None


@dataclass(frozen=True)
class RecurringStreamRecord:
    """Money that comes in or goes out on a schedule; money in is positive, like transactions."""

    plaid_stream_id: str
    plaid_account_id: str
    direction: StreamDirection
    description: str
    merchant_name: str | None
    frequency: str
    average_amount: Decimal
    last_amount: Decimal
    iso_currency_code: str | None
    first_date: dt.date
    last_date: dt.date
    predicted_next_date: dt.date | None
    is_active: bool
    status: str
    category: str | None
    category_detailed: str | None


@dataclass(frozen=True)
class RecurringStreamView:
    id: UUID
    account_name: str
    direction: str
    description: str
    merchant_name: str | None
    frequency: str
    average_amount: Decimal
    monthly_amount: Decimal | None
    iso_currency_code: str | None
    last_date: dt.date
    predicted_next_date: dt.date | None
    category: str | None
    category_detailed: str | None
    # Money moving between your own accounts (a card payment, savings): listed, but not in the totals.
    is_transfer: bool


@dataclass(frozen=True)
class Recurring:
    streams: list[RecurringStreamView]
    monthly_in: Decimal
    monthly_out: Decimal


@dataclass(frozen=True)
class Ledger:
    bank_links: list[BankLink]
    accounts: list["AccountView"]
    transactions: list["TransactionView"]


@dataclass(frozen=True)
class TransactionView:
    id: UUID
    account_id: UUID
    account_name: str
    date: dt.date
    name: str
    merchant_name: str | None
    amount: Decimal
    iso_currency_code: str | None
    category: str | None
    pending: bool
