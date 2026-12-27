from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from moneythread.platform.weeks import Week

# Plaid categories for money that stays yours, only moved: counting it would count it twice
# (the card's spending, then paying the card). Payment apps, wires and withdrawals leave you.
OWN_TRANSFERS = frozenset(
    {
        "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT",
        "TRANSFER_IN_ACCOUNT_TRANSFER",
        "TRANSFER_OUT_ACCOUNT_TRANSFER",
        "TRANSFER_IN_SAVINGS",
        "TRANSFER_OUT_SAVINGS",
        "TRANSFER_IN_INVESTMENT_AND_RETIREMENT_FUNDS",
        "TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS",
    }
)


@dataclass(frozen=True)
class TransferSide:
    """One side of a move between the reader's own accounts."""

    id: UUID
    account_id: UUID
    account_name: str
    account_mask: str | None
    date: dt.date


@dataclass(frozen=True)
class TransferCandidate:
    """Money out of one account and the same amount into another within a few days: maybe one move, seen twice."""

    out: TransferSide
    into: TransferSide

    @property
    def gap(self) -> int:
        return abs((self.into.date - self.out.date).days)


@dataclass(frozen=True)
class FiledCategory:
    """The reader's category a row is filed in, with its type."""

    id: UUID
    name: str
    type: str
    color: str
    icon: str


@dataclass(frozen=True)
class TransactionView:
    id: UUID
    account_id: UUID
    account_name: str
    account_mask: str | None
    bank_link_id: UUID
    institution_name: str
    bank_has_logo: bool
    bank_primary_color: str | None
    date: dt.date
    authorized_date: dt.date | None
    name: str
    merchant_name: str | None
    # The merchant, else the bank's text: what every page calls the row.
    shown_name: str
    amount: Decimal
    iso_currency_code: str | None
    category: str | None
    category_detailed: str | None
    pending: bool
    logo_url: str | None
    payment_channel: str | None
    # The account's balance just after this row; None when pending, or on an account whose balance moves on its own.
    balance_after: Decimal | None
    # When MoneyThread first stored the row; None for rows stored before it kept this (2026-12-05).
    first_seen_at: dt.datetime | None
    # The bank's own times, when it gives them; most banks don't.
    datetime: dt.datetime | None
    authorized_datetime: dt.datetime | None
    # The reader's category, who chose it ('you', a 'rule' or 'plaid'), and every rule that matched when more than one
    # did; None until the row is first filed.
    filed: FiledCategory | None
    category_set_by: str | None
    rule_clash: tuple[UUID, ...] | None
    # His own words about the row.
    note: str | None = None
    # He deleted it: hidden from the list and left out of every total.
    deleted: bool = False
    # The other side of a move between the reader's own accounts, when one is found.
    counterpart: TransferSide | None = None


@dataclass(frozen=True)
class TransactionDetail:
    """One row as the table shows it, and everything else kept about it."""

    row: TransactionView
    account_type: str
    account_subtype: str | None
    website: str | None
    category_confidence: str | None
    original_description: str | None
    location: dict | None
    payment_meta: dict | None
    counterparties: list[dict] | None
    # When Plaid last changed the row, or first sent it.
    changed_at: dt.datetime

    @property
    def balance_before(self) -> Decimal | None:
        return None if self.row.balance_after is None else self.row.balance_after - self.row.amount


class TransactionSort(StrEnum):
    DATE = "date"
    AMOUNT = "amount"
    # The name a person sees: the merchant when Plaid knows it, else the bank's description.
    NAME = "name"


class Direction(StrEnum):
    IN = "in"
    OUT = "out"


@dataclass(frozen=True)
class TransactionCursor:
    """Where a page ended: the last row's sort value and id, under the sort that produced it."""

    sort: TransactionSort
    descending: bool
    value: dt.date | Decimal | str
    id: UUID


@dataclass(frozen=True)
class TransactionQuery:
    sort: TransactionSort = TransactionSort.DATE
    descending: bool = True
    search: str | None = None
    page_size: int = 50
    after: TransactionCursor | None = None
    # Filters; empty means any. A row must match every one that is set.
    account_ids: tuple[UUID, ...] = ()
    category_ids: tuple[UUID, ...] = ()
    direction: Direction | None = None
    pending: bool | None = None
    # Months by their first day.
    months: tuple[dt.date, ...] = ()
    # One week of the one tagged month.
    week: Week | None = None
    hide_own_transfers: bool = False
    # Only the payments Plaid counted in this recurring stream.
    stream_id: UUID | None = None
    # Only the rows he deleted, instead of only the ones he didn't.
    deleted: bool = False


@dataclass(frozen=True)
class TransactionsPage:
    transactions: list[TransactionView]
    # Every transaction the search matches, not just this page's.
    total: int
    next_cursor: TransactionCursor | None


@dataclass(frozen=True)
class FilterAccount:
    id: UUID
    name: str
    mask: str | None
    bank_link_id: UUID
    institution_name: str
    bank_has_logo: bool
    bank_primary_color: str | None


@dataclass(frozen=True)
class CategoryCount:
    category_id: UUID
    count: int


@dataclass(frozen=True)
class CategoryTotal:
    """What the settled rows filed in one category add up to: money in positive, money out negative."""

    category_id: UUID
    type: str
    total: Decimal
    count: int


@dataclass(frozen=True)
class MonthTotal:
    """One category's settled rows in one month, by its first day."""

    month: dt.date
    total: Decimal
    count: int


@dataclass(frozen=True)
class DayTotal:
    """One category's settled rows on one day."""

    day: dt.date
    total: Decimal
    count: int


@dataclass(frozen=True)
class DayMoney:
    """The rows under the filters on one day: what came in and what went out, apart."""

    day: dt.date
    money_in: Decimal
    money_out: Decimal
    count: int


@dataclass(frozen=True)
class MoneyInOut:
    """Every row under the filters, added up: what came in and what went out (negative), apart."""

    money_in: Decimal
    money_out: Decimal
    count: int


@dataclass(frozen=True)
class WeekTotal:
    week: Week
    money_in: Decimal
    money_out: Decimal
    count: int


@dataclass(frozen=True)
class MerchantTotal:
    """One category's settled rows from one merchant, named as the table names a row."""

    name: str
    total: Decimal
    count: int


@dataclass(frozen=True)
class TransactionFacets:
    """What the filters can pick from: every account, and each category the reader has, most used first."""

    accounts: list[FilterAccount]
    categories: list[CategoryCount]
