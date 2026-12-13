import datetime as dt
from decimal import Decimal

from moneythread.transactions.models import DayMoney
from moneythread.transactions.weekly import week_totals

D = dt.date


def test_when_a_months_days_are_added_up_by_week_then_money_in_and_out_stay_apart_and_quiet_weeks_are_zero():
    by_day = [
        DayMoney(D(2026, 12, 2), money_in=Decimal("0.00"), money_out=Decimal("-15.49"), count=1),
        DayMoney(D(2026, 12, 5), money_in=Decimal("1240.00"), money_out=Decimal("0.00"), count=1),
        DayMoney(D(2026, 12, 12), money_in=Decimal("1240.00"), money_out=Decimal("-200.00"), count=2),
    ]

    totals = week_totals(D(2026, 12, 1), by_day)

    assert [(t.week.start.day, t.week.end.day, t.money_in, t.money_out, t.count) for t in totals] == [
        (1, 6, Decimal("1240.00"), Decimal("-15.49"), 2),
        (7, 13, Decimal("1240.00"), Decimal("-200.00"), 2),
        (14, 20, Decimal("0.00"), Decimal("0.00"), 0),
        (21, 27, Decimal("0.00"), Decimal("0.00"), 0),
        (28, 31, Decimal("0.00"), Decimal("0.00"), 0),
    ]
