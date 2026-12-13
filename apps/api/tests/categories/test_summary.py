import datetime as dt
from decimal import Decimal

from moneythread.categories.models import Change
from moneythread.categories.summary import months_to_read, summarize, summary_window, week_bars
from moneythread.transactions.models import DayTotal, MerchantTotal, MonthTotal

D = dt.date
TODAY = D(2026, 12, 5)
DEC, NOV, OCT = D(2026, 12, 1), D(2026, 11, 1), D(2026, 10, 1)


def test_when_december_and_november_are_tagged_then_the_bars_run_july_to_december():
    assert summary_window((DEC, NOV), TODAY) == [D(2026, m, 1) for m in range(7, 13)]


def test_when_only_october_is_tagged_then_the_bars_end_in_october():
    assert summary_window((OCT,), TODAY) == [D(2026, m, 1) for m in range(5, 11)]


def test_when_every_month_is_counted_then_the_bars_end_this_month():
    assert summary_window((), TODAY) == [D(2026, m, 1) for m in range(7, 13)]


def test_when_months_are_tagged_then_those_and_the_bars_are_read_once_each():
    assert months_to_read((OCT, D(2025, 3, 1)), TODAY) == (D(2025, 3, 1), *[D(2026, m, 1) for m in range(5, 11)])


def test_when_every_month_is_counted_then_every_month_is_read():
    assert months_to_read((), TODAY) == ()


def rows(*months: tuple[dt.date, str, int]) -> list[MonthTotal]:
    return [MonthTotal(month, Decimal(total), count) for month, total, count in months]


def test_when_summarized_then_the_figures_are_only_the_tagged_months_and_the_average_is_per_row():
    summary = summarize(rows((DEC, "-30.00", 2), (NOV, "-10.00", 1), (OCT, "-99.00", 9)), [], (DEC, NOV), TODAY)

    assert (summary.total, summary.count, summary.average) == (Decimal("-40.00"), 3, Decimal("-13.33"))


def test_when_every_month_is_counted_then_every_month_adds_up():
    summary = summarize(rows((DEC, "-30.00", 2), (D(2025, 1, 1), "-10.00", 1)), [], (), TODAY)

    assert (summary.total, summary.count) == (Decimal("-40.00"), 3)


def test_when_a_bar_month_had_no_rows_then_it_shows_as_nothing_rather_than_missing():
    summary = summarize(rows((DEC, "-30.00", 2)), [], (DEC,), TODAY)

    assert [(bar.month, bar.total, bar.count) for bar in summary.months] == [
        *[(D(2026, m, 1), Decimal("0.00"), 0) for m in range(7, 12)],
        (DEC, Decimal("-30.00"), 2),
    ]


def test_when_nothing_was_filed_then_the_average_is_nothing_too():
    summary = summarize([], [], (DEC,), TODAY)

    assert (summary.total, summary.count, summary.average) == (Decimal("0.00"), 0, Decimal("0.00"))


def test_when_summarized_then_the_latest_month_is_compared_with_the_one_before():
    summary = summarize(rows((DEC, "-30.00", 2), (NOV, "-10.00", 1)), [], (NOV, DEC), TODAY)

    assert summary.change == Change(month=DEC, amount=Decimal("-30.00"), previous_month=NOV, previous_amount=Decimal("-10.00"))


def test_when_the_month_before_had_nothing_then_it_is_compared_with_nothing():
    summary = summarize(rows((DEC, "-30.00", 2)), [], (DEC,), TODAY)

    assert summary.change == Change(month=DEC, amount=Decimal("-30.00"), previous_month=NOV, previous_amount=Decimal("0.00"))


def test_when_summarized_then_the_merchants_are_kept_as_the_store_ranked_them():
    merchants = [MerchantTotal("Uber", Decimal("-20.00"), 2), MerchantTotal("Lyft", Decimal("-5.00"), 1)]

    assert summarize([], merchants, (DEC,), TODAY).merchants == merchants


def test_when_one_month_is_split_into_weeks_then_each_week_adds_up_its_days_and_empty_weeks_show_as_nothing():
    by_day = [DayTotal(D(2026, 12, 3), Decimal("-12.00"), 1), DayTotal(D(2026, 12, 6), Decimal("-4.00"), 1), DayTotal(D(2026, 12, 9), Decimal("-30.00"), 2)]

    assert [(bar.week.start.day, bar.week.end.day, bar.total, bar.count) for bar in week_bars(DEC, by_day)] == [
        (1, 6, Decimal("-16.00"), 2),
        (7, 13, Decimal("-30.00"), 2),
        (14, 20, Decimal("0.00"), 0),
        (21, 27, Decimal("0.00"), 0),
        (28, 31, Decimal("0.00"), 0),
    ]
