"""A month's rows added up week by week, for the headers between the weeks on Transactions."""

import datetime as dt
from decimal import Decimal

from moneythread.platform.weeks import weeks_of
from moneythread.transactions.models import DayMoney, WeekTotal

ZERO = Decimal("0.00")


def week_totals(month: dt.date, by_day: list[DayMoney]) -> list[WeekTotal]:
    """Every week of the month, in order; a week with no rows adds up to nothing rather than going missing."""
    totals = []
    for week in weeks_of(month):
        days = [day for day in by_day if week.holds(day.day)]
        totals.append(
            WeekTotal(
                week=week,
                money_in=sum((day.money_in for day in days), ZERO),
                money_out=sum((day.money_out for day in days), ZERO),
                count=sum(day.count for day in days),
            )
        )
    return totals
