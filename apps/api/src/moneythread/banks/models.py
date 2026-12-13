from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

LiabilityKind = Literal["credit", "student", "mortgage"]
StreamDirection = Literal["inflow", "outflow"]


@dataclass(frozen=True)
class BankLink:
    id: UUID
    user_id: UUID
    plaid_item_id: str
    institution_name: str
    access_token_encrypted: str
    sync_cursor: str | None
    last_synced_at: dt.datetime | None
    institution_id: str | None
    # Whether Plaid gave the bank a logo (read on its own: it's a few KB), and its brand colour.
    has_logo: bool
    primary_color: str | None
    # When Plaid last answered what the bank looks like; None means ask on the next sync.
    branding_checked_at: dt.datetime | None
    # The sync that last walked this bank's whole history; below SYNC_VERSION, the next sync walks it again.
    sync_version: int
    # When Plaid last reached the bank for transactions, which can be hours before our own sync; None until it says.
    plaid_checked_at: dt.datetime | None
    # When Plaid said he must sign in to the bank again; None while it syncs.
    login_needed_at: dt.datetime | None = None


@dataclass(frozen=True)
class InstitutionBranding:
    # A 152x152 PNG, base64; Plaid doesn't own the logos it shares.
    logo: str | None
    # Hex, like "#1f8ad1".
    primary_color: str | None
    url: str | None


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
    datetime: dt.datetime | None = None
    authorized_datetime: dt.datetime | None = None
    payment_channel: str | None = None
    logo_url: str | None = None
    website: str | None = None
    merchant_entity_id: str | None = None
    category_confidence: str | None = None
    original_description: str | None = None
    # Only the parts Plaid filled in; None when it filled none.
    location: dict[str, Any] | None = None
    payment_meta: dict[str, Any] | None = None
    counterparties: list[dict[str, Any]] | None = None
    # On a posted row, Plaid's id for the pending row it replaces.
    pending_transaction_id: str | None = None


@dataclass(frozen=True)
class SyncChanges:
    accounts: list[AccountRecord]
    upserts: list[TransactionRecord]
    removed_ids: list[str]
    next_cursor: str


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
    # The payments Plaid counted in it, by Plaid's transaction id.
    transaction_ids: tuple[str, ...] = ()
