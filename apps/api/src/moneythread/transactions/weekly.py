"""The rows under the filters added up: week by week for the headers between the weeks on Transactions, or all
together."""

import datetime as dt
from decimal import Decimal

from moneythread.platform.weeks import weeks_of
from moneythread.transactions.models import DayMoney, MoneyInOut, WeekTotal

ZERO = Decimal("0.00")


def week_totals(month: dt.date, by_day: list[DayMoney]) -> list[WeekTotal]:
    """Every week of the month, in order; a week with no rows adds up to nothing rather than going missing."""
    totals = []
    for week in weeks_of(month):
        days = in_and_out([day for day in by_day if week.holds(day.day)])
        totals.append(WeekTotal(week=week, money_in=days.money_in, money_out=days.money_out, count=days.count))
    return totals


def in_and_out(by_day: list[DayMoney]) -> MoneyInOut:
    return MoneyInOut(
        money_in=sum((day.money_in for day in by_day), ZERO),
        money_out=sum((day.money_out for day in by_day), ZERO),
        count=sum(day.count for day in by_day),
    )
