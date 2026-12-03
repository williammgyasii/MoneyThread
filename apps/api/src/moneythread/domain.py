from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from uuid import UUID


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
