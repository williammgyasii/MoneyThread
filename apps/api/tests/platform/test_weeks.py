import datetime as dt

import pytest

from moneythread.platform.weeks import Week, week_span, weeks_of

D = dt.date


def test_when_december_2026_is_split_then_its_weeks_run_monday_to_sunday_clipped_at_its_edges():
    assert weeks_of(D(2026, 12, 1)) == [
        Week(D(2026, 12, 1), D(2026, 12, 6)),
        Week(D(2026, 12, 7), D(2026, 12, 13)),
        Week(D(2026, 12, 14), D(2026, 12, 20)),
        Week(D(2026, 12, 21), D(2026, 12, 27)),
        Week(D(2026, 12, 28), D(2026, 12, 31)),
    ]


def test_when_a_month_starts_on_a_monday_then_its_first_week_is_a_whole_one():
    assert weeks_of(D(2026, 6, 1))[0] == Week(D(2026, 6, 1), D(2026, 6, 7))


def test_when_a_month_starts_on_a_sunday_then_its_first_week_is_that_one_day():
    assert weeks_of(D(2026, 11, 1))[:2] == [Week(D(2026, 11, 1), D(2026, 11, 1)), Week(D(2026, 11, 2), D(2026, 11, 8))]


@pytest.mark.parametrize(
    ("start", "end"),
    [(D(2026, 12, 1), D(2026, 12, 6)), (D(2026, 12, 7), D(2026, 12, 13)), (D(2026, 12, 28), D(2026, 12, 31))],
)
def test_when_a_week_is_named_by_its_first_day_then_it_ends_on_sunday_or_the_months_last_day(start, end):
    assert week_span(start) == Week(start, end)


def test_when_a_day_that_starts_no_week_is_given_then_it_is_refused():
    with pytest.raises(ValueError):
        week_span(D(2026, 12, 8))


def test_when_a_week_is_asked_whether_it_holds_a_day_then_its_ends_count():
    week = Week(D(2026, 12, 7), D(2026, 12, 13))
    assert [week.holds(D(2026, 12, day)) for day in (6, 7, 13, 14)] == [False, True, True, False]
