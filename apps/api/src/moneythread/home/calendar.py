import calendar as month_lengths
from collections import defaultdict
from collections.abc import Iterator
import datetime as dt
from decimal import Decimal
from itertools import count

from moneythread.home import totals_store
from moneythread.home.models import CalendarDay, CalendarItem
from moneythread.planning import liabilities_store, recurring_store
from moneythread.planning.models import LiabilityView, RecurringStreamView
from moneythread.planning.recurring import with_policy
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions.models import OWN_TRANSFERS

DAYS_APART = {"WEEKLY": 7, "BIWEEKLY": 14}
MONTHS_APART = {"MONTHLY": 1, "ANNUALLY": 12}


def _add_months(day: dt.date, months: int) -> dt.date:
    """The same day `months` later, or that month's last day when it is shorter."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return dt.date(year, month, min(day.day, month_lengths.monthrange(year, month)[1]))


def _dates_from(predicted: dt.date, frequency: str) -> Iterator[dt.date]:
    if frequency in DAYS_APART:
        step = dt.timedelta(days=DAYS_APART[frequency])
        while True:
            yield predicted
            predicted += step
    elif frequency in MONTHS_APART:
        for times in count():
            yield _add_months(predicted, times * MONTHS_APART[frequency])
    elif frequency == "SEMI_MONTHLY":
        # Plaid gives no second day, so take the pair 15 days apart: the 1st and 16th, the 5th and 20th.
        day = predicted
        while True:
            yield day
            day = (
                day.replace(day=min(day.day + 15, month_lengths.monthrange(day.year, day.month)[1]))
                if day.day <= 15
                else _add_months(day.replace(day=day.day - 15), 1)
            )
    else:
        yield predicted


def occurrences(predicted: dt.date | None, frequency: str, month: dt.date) -> list[dt.date]:
    """The days in `month` a stream is due, stepping on from Plaid's next predicted date; never back from it."""
    if predicted is None:
        return []
    month_end = _add_months(month, 1)
    days = []
    for day in _dates_from(predicted, frequency):
        if day >= month_end:
            break
        if day >= month:
            days.append(day)
    return days


def calendar_days(
    streams: list[RecurringStreamView], bills: list[LiabilityView], month: dt.date, spent: dict[dt.date, Decimal]
) -> list[CalendarDay]:
    """Each day of `month` with something spent or due, in order; a day's biggest amount first. Bills are money out."""
    by_day: dict[dt.date, list[CalendarItem]] = defaultdict(list)
    for stream in streams:
        item = CalendarItem("recurring", stream.merchant_name or stream.description, stream.average_amount, stream.is_transfer)
        for day in occurrences(stream.predicted_next_date, stream.frequency, month):
            by_day[day].append(item)
    for bill in bills:
        due = bill.next_payment_due_date
        if due is not None and month <= due < _add_months(month, 1):
            amount = None if bill.minimum_payment is None else -bill.minimum_payment
            by_day[due].append(CalendarItem("bill", bill.account_name, amount, False))
    return [
        CalendarDay(day, spent.get(day), sorted(by_day.get(day, []), key=lambda item: -abs(item.amount or 0)))
        for day in sorted(by_day.keys() | spent.keys())
    ]


async def load_calendar(database: Database, user: User, month: dt.date, today: dt.date) -> list[CalendarDay]:
    """The month's days; what was spent only up to `today`, since later days haven't happened."""
    last_day = min(_add_months(month, 1) - dt.timedelta(days=1), today)

    def read(connection):
        return (
            recurring_store.list_active_for_user(connection, user.id),
            liabilities_store.list_for_user(connection, user.id),
            totals_store.daily_spending(connection, user.id, month, last_day, leave_out=OWN_TRANSFERS),
        )

    streams, bills, spent = await database.run(read)
    return calendar_days(with_policy(streams), bills, month, spent)
