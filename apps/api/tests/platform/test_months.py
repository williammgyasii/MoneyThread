import datetime as dt

from moneythread.platform.months import first_days, months_back

D = dt.date


def test_when_six_months_are_asked_for_then_they_end_with_this_month_oldest_first():
    assert months_back(D(2026, 12, 3), 6) == [D(2026, m, 1) for m in range(7, 13)]


def test_when_the_months_cross_new_year_then_they_run_on_from_last_year():
    assert months_back(D(2026, 2, 10), 3) == [D(2025, 12, 1), D(2026, 1, 1), D(2026, 2, 1)]


def test_when_months_come_from_the_address_then_each_is_its_first_day():
    assert first_days(["2026-12", "2026-01"]) == (D(2026, 12, 1), D(2026, 1, 1))
    assert first_days(None) == ()
