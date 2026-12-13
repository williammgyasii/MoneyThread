"""One category, opened: its figures, a bar per month, its biggest merchants, and how the latest month moved."""

import datetime as dt
from dataclasses import replace
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from moneythread.categories import categories_store
from moneythread.categories.models import CategorySummary, Change, WeekBar
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.months import months_back
from moneythread.platform.weeks import weeks_of
from moneythread.transactions import transactions_store
from moneythread.transactions.models import DayTotal, MerchantTotal, MonthTotal

BARS = 6
TOP_MERCHANTS = 5
ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def summary_window(months: tuple[dt.date, ...], today: dt.date) -> list[dt.date]:
    """The bars end at the latest month asked about, or this month when every month is."""
    return months_back(max(months) if months else today, BARS)


def months_to_read(months: tuple[dt.date, ...], today: dt.date) -> tuple[dt.date, ...]:
    """The months asked about and the bars' months, once each; none when every month counts."""
    return tuple(sorted({*months, *summary_window(months, today)})) if months else ()


def summarize(by_month: list[MonthTotal], merchants: list[MerchantTotal], months: tuple[dt.date, ...], today: dt.date) -> CategorySummary:
    """`by_month` covers at least the months asked about and the bars; only the months asked about add up."""
    counted = [row for row in by_month if not months or row.month in months]
    total = sum((row.total for row in counted), ZERO)
    count = sum(row.count for row in counted)
    found = {row.month: row for row in by_month}
    bars = [found.get(month, MonthTotal(month, ZERO, 0)) for month in summary_window(months, today)]
    latest, previous = bars[-1], bars[-2]
    return CategorySummary(
        total=total,
        count=count,
        average=(total / count).quantize(CENT, ROUND_HALF_UP) if count else ZERO,
        months=bars,
        merchants=merchants,
        change=Change(month=latest.month, amount=latest.total, previous_month=previous.month, previous_amount=previous.total),
    )


def week_bars(month: dt.date, by_day: list[DayTotal]) -> list[WeekBar]:
    """A bar per week of the month; a week with no rows is a bar of nothing rather than a gap."""
    bars = []
    for week in weeks_of(month):
        days = [day for day in by_day if week.holds(day.day)]
        bars.append(WeekBar(week=week, total=sum((day.total for day in days), ZERO), count=sum(day.count for day in days)))
    return bars


async def load_summary(database: Database, user: User, category_id: UUID, months: tuple[dt.date, ...], today: dt.date) -> CategorySummary | None:
    """None when the category isn't the reader's."""

    def read(connection):
        if categories_store.find_category(connection, user.id, category_id) is None:
            return None
        by_month = transactions_store.category_by_month(connection, user.id, category_id, months_to_read(months, today))
        merchants = transactions_store.top_merchants(connection, user.id, category_id, months, keep=TOP_MERCHANTS)
        summary = summarize(by_month, merchants, months, today)
        if len(months) != 1:
            return summary
        (month,) = months
        return replace(summary, weeks=week_bars(month, transactions_store.category_by_day(connection, user.id, category_id, month)))

    return await database.run(read)
