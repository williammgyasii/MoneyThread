import datetime as dt
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from moneythread.categories.models import Category

# An expense is on track, ahead of the month's pace, or over; income is short until it's all in.
Standing = Literal["on_track", "ahead", "over", "reached", "short"]


@dataclass(frozen=True)
class BudgetLine:
    """A budgeted category in one month. `actual` is money out for an expense, money in for income."""

    category: Category
    amount: Decimal
    actual: Decimal
    # What's still to spend, or still to come in; negative once an expense is over.
    left: Decimal
    standing: Standing


@dataclass(frozen=True)
class Unbudgeted:
    category: Category
    actual: Decimal
    # What Set budget starts from; this month only.
    suggested: Decimal | None


@dataclass(frozen=True)
class TypeTotals:
    budgeted: Decimal
    actual: Decimal
    left: Decimal


@dataclass(frozen=True)
class BudgetSheet:
    month: dt.date
    budgeted: list[BudgetLine]
    not_budgeted: list[Unbudgeted]
    expense: TypeTotals
    income: TypeTotals
