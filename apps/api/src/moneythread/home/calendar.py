from collections import defaultdict
import datetime as dt
from decimal import Decimal
from typing import Literal
from uuid import UUID

from moneythread.home import totals_store
from moneythread.home.models import CalendarDay, CalendarItem
from moneythread.planning import liabilities_store
from moneythread.planning.models import LiabilityView, RecurringStreamView
from moneythread.planning.recurring import read_payments, read_streams
from moneythread.planning.schedule import add_months, dates_from
from moneythread.platform.database import Database
from moneythread.platform.models import User


def occurrences(predicted: dt.date | None, frequency: str, month: dt.date) -> list[dt.date]:
    """The days in `month` a stream is due, stepping on from Plaid's next predicted date; never back from it."""
    if predicted is None:
        return []
    month_end = add_months(month, 1)
    days = []
    for day in dates_from(predicted, frequency):
        if day >= month_end:
            break
        if day >= month:
            days.append(day)
    return days


def _still_due(
    predicted: dt.date | None, frequency: str, month: dt.date, today: dt.date
) -> list[tuple[dt.date, Literal["upcoming", "late"]]]:
    """The stream's due days in `month`: upcoming from today on; a passed one is late only until the next is due."""
    days = occurrences(predicted, frequency, month)
    if predicted is None or not days:
        return []
    following = [*days[1:], next((day for day in dates_from(predicted, frequency) if day > days[-1]), None)]
    return [
        (day, "upcoming" if day >= today else "late")
        for day, next_due in zip(days, following)
        if day >= today or next_due is None or next_due > today
    ]


def calendar_days(
    streams: list[RecurringStreamView],
    bills: list[LiabilityView],
    month: dt.date,
    spent: dict[dt.date, Decimal],
    *,
    today: dt.date,
    paid: dict[UUID, list[tuple[dt.date, Decimal, UUID]]] | None = None,
) -> list[CalendarDay]:
    """Each day of `month` with something spent or due, in order; a day's biggest amount first. Bills are money out.
    A stream shows on the days it was paid, with what was paid, and on the days it is still due."""
    by_day: dict[dt.date, list[CalendarItem]] = defaultdict(list)
    for stream in streams:
        name = stream.shown_name
        for day, amount, transaction_id in (paid or {}).get(stream.id, []):
            by_day[day].append(CalendarItem("recurring", name, amount, stream.category_id, stream.id, "paid", transaction_id))
        for day, state in _still_due(stream.predicted_next_date, stream.frequency, month, today):
            by_day[day].append(CalendarItem("recurring", name, stream.average_amount, stream.category_id, stream.id, state))
    for bill in bills:
        due = bill.next_payment_due_date
        if due is not None and month <= due < add_months(month, 1):
            amount = None if bill.minimum_payment is None else -bill.minimum_payment
            by_day[due].append(CalendarItem("bill", bill.account_name, amount))
    return [
        CalendarDay(day, spent.get(day), sorted(by_day.get(day, []), key=lambda item: -abs(item.amount or 0)))
        for day in sorted(by_day.keys() | spent.keys())
    ]


async def load_calendar(database: Database, user: User, month: dt.date, today: dt.date) -> list[CalendarDay]:
    """The month's days; what was spent only up to `today`, since later days haven't happened."""
    last_day = min(add_months(month, 1) - dt.timedelta(days=1), today)

    def read(connection):
        return (
            read_streams(connection, user.id),
            liabilities_store.list_for_user(connection, user.id),
            totals_store.daily_spending(connection, user.id, month, last_day),
            read_payments(connection, user.id, month, last_day),
        )

    streams, bills, spent, paid = await database.run(read)
    return calendar_days(streams, bills, month, spent, today=today, paid=paid)
