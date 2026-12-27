import calendar as month_lengths
from collections.abc import Iterator
import datetime as dt
from itertools import count

DAYS_APART = {"WEEKLY": 7, "BIWEEKLY": 14}
MONTHS_APART = {"MONTHLY": 1, "ANNUALLY": 12}


def add_months(day: dt.date, months: int) -> dt.date:
    """The same day `months` later, or that month's last day when it is shorter."""
    index = day.year * 12 + day.month - 1 + months
    year, month = index // 12, index % 12 + 1
    return dt.date(year, month, min(day.day, month_lengths.monthrange(year, month)[1]))


def dates_from(first: dt.date, frequency: str) -> Iterator[dt.date]:
    """`first` and every due date after it; only `first` when nobody knows how often it repeats."""
    if frequency in DAYS_APART:
        step = dt.timedelta(days=DAYS_APART[frequency])
        while True:
            yield first
            first += step
    elif frequency in MONTHS_APART:
        for times in count():
            yield add_months(first, times * MONTHS_APART[frequency])
    elif frequency == "SEMI_MONTHLY":
        # Plaid gives no second day, so take the pair 15 days apart: the 1st and 16th, the 5th and 20th.
        day = first
        while True:
            yield day
            day = (
                day.replace(day=min(day.day + 15, month_lengths.monthrange(day.year, day.month)[1]))
                if day.day <= 15
                else add_months(day.replace(day=day.day - 15), 1)
            )
    else:
        yield first
