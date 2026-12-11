"""Where a budgeted category stands in its month (the pace an expense is spent at, whether income is all in), and the
amount a new budget starts from."""

import calendar
import datetime as dt
from decimal import ROUND_CEILING, Decimal
from fractions import Fraction

from moneythread.budgets.models import Standing


def month_elapsed(month: dt.date, today: dt.date) -> Fraction | None:
    """The share of `month` gone by the end of `today`; None once it has ended, when pace no longer means anything."""
    if (today.year, today.month) != (month.year, month.month):
        return None
    return Fraction(today.day, calendar.monthrange(month.year, month.month)[1])


def prefill(last_month: Decimal, so_far: Decimal) -> Decimal | None:
    """A first amount for a category with no budget: the larger month, up to whole dollars; None with nothing to go on.
    Both are what came in for income and what went out for an expense."""
    larger = max(last_month, so_far)
    return larger.to_integral_value(rounding=ROUND_CEILING) if larger > 0 else None


def standing(type: str, actual: Decimal, amount: Decimal, *, elapsed: Fraction | None) -> Standing:
    """An expense is over past its amount, ahead when its spent share outruns the month's; income is reached or short."""
    if type == "income":
        return "reached" if actual >= amount else "short"
    if actual > amount:
        return "over"
    if elapsed is not None and Fraction(actual) / Fraction(amount) > elapsed:
        return "ahead"
    return "on_track"
