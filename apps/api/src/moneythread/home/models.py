from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from uuid import UUID
from typing import Literal


@dataclass(frozen=True)
class NetWorth:
    """What you have minus what you owe, and the buckets it comes from; owed money is negative."""

    net_worth: Decimal
    cash: Decimal
    investments: Decimal
    credit_owed: Decimal
    loans_owed: Decimal
    # The oldest live balance behind it, so it never claims to be fresher than its stalest account.
    as_of: dt.datetime | None


@dataclass(frozen=True)
class MonthFlow:
    """One month's settled money in and out; own transfers are left out."""

    month: dt.date
    money_in: Decimal
    money_out: Decimal


@dataclass(frozen=True)
class CategoryAmount:
    # One of the reader's categories; None holds the rest, past the top few.
    category_id: UUID | None
    amount: Decimal


@dataclass(frozen=True)
class Spending:
    """A month's expenses by the reader's category, net of refunds, biggest first; the rest past the top few together."""

    month: dt.date
    total: Decimal
    categories: list[CategoryAmount]


@dataclass(frozen=True)
class CalendarItem:
    kind: Literal["recurring", "bill"]
    name: str
    # None for a bill the bank gave no minimum for.
    amount: Decimal | None
    is_transfer: bool


@dataclass(frozen=True)
class CalendarDay:
    date: dt.date
    # Settled money out that day, own transfers left out; None for a day still to come or with none.
    spent: Decimal | None
    items: list[CalendarItem]


@dataclass(frozen=True)
class NetWorthPoint:
    date: dt.date
    net_worth: Decimal
    # True when any account's balance that day was worked out rather than kept.
    estimated: bool


@dataclass(frozen=True)
class NetWorthHistory:
    points: list[NetWorthPoint]
    change: Decimal
    # Of the first day's net worth, to one decimal; None when that was zero.
    change_percent: Decimal | None
