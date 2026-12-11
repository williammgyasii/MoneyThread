import datetime as dt
from typing import Annotated

from fastapi import Query
from pydantic import StringConstraints

# A calendar month as the address writes it: 2026-12.
Month = Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
# Repeated, `month=2026-12&month=2026-11`; none means every month.
Months = Annotated[list[Month] | None, Query()]


def months_back(today: dt.date, count: int) -> list[dt.date]:
    """The first day of this month and the `count - 1` before it, oldest first."""
    index = today.year * 12 + today.month - 1
    return [dt.date(i // 12, i % 12 + 1, 1) for i in range(index - count + 1, index + 1)]


def reader_today(today: dt.date | None) -> dt.date:
    """The app sends the reader's own date, so a month or a day ends when theirs does."""
    return today or dt.datetime.now(dt.UTC).date()


def first_days(months: list[str] | None) -> tuple[dt.date, ...]:
    """2026-12 → Dec 1, 2026: how the stores take a month."""
    return tuple(dt.date(int(month[:4]), int(month[5:]), 1) for month in months or [])
