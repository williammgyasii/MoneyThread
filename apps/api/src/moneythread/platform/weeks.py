"""Weeks inside a month: Monday to Sunday, clipped at the month's edges, so a week never counts another month's days."""

import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class Week:
    start: dt.date
    end: dt.date

    def holds(self, day: dt.date) -> bool:
        return self.start <= day <= self.end


def _last_day(day: dt.date) -> dt.date:
    after = dt.date(day.year + day.month // 12, day.month % 12 + 1, 1)
    return after - dt.timedelta(days=1)


def week_span(start: dt.date) -> Week:
    """The week whose first day is `start`: a Monday, or the 1st of the month. Any other day starts no week."""
    if start.weekday() != 0 and start.day != 1:
        raise ValueError(f"{start.isoformat()} is not the first day of a week")
    sunday = start + dt.timedelta(days=6 - start.weekday())
    return Week(start, min(sunday, _last_day(start)))


def weeks_of(month: dt.date) -> list[Week]:
    """Every week of the month starting on `month`, first to last."""
    weeks = [week_span(month)]
    while weeks[-1].end < _last_day(month):
        weeks.append(week_span(weeks[-1].end + dt.timedelta(days=1)))
    return weeks
