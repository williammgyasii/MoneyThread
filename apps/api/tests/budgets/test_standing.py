import datetime as dt
from decimal import Decimal
from fractions import Fraction

import pytest

from moneythread.budgets.standing import month_elapsed, prefill, standing

DEC = dt.date(2026, 12, 1)
NOV = dt.date(2026, 11, 1)
TEN_OF_31 = Fraction(10, 31)


def expense(actual: str, amount: str, elapsed: Fraction | None = TEN_OF_31) -> str:
    return standing("expense", Decimal(actual), Decimal(amount), elapsed=elapsed)


def test_on_dec_10_ten_of_31_days_are_gone():
    assert month_elapsed(DEC, dt.date(2026, 12, 10)) == TEN_OF_31


def test_on_the_last_day_the_whole_month_is_gone_but_it_hasnt_ended():
    assert month_elapsed(DEC, dt.date(2026, 12, 31)) == 1


def test_a_month_that_has_ended_has_no_pace():
    assert month_elapsed(NOV, dt.date(2026, 12, 10)) is None


def test_spending_ahead_of_the_month_is_ahead():
    assert expense("186.10", "300") == "ahead"


def test_spending_behind_the_month_is_on_track():
    assert expense("90", "400") == "on_track"


def test_spending_exactly_the_budget_is_not_over():
    assert expense("300", "300", Fraction(1)) == "on_track"


def test_a_cent_past_the_budget_is_over():
    assert expense("300.01", "300") == "over"


def test_a_month_that_has_ended_is_never_ahead():
    assert expense("250", "300", None) == "on_track"


def test_a_month_that_has_ended_is_still_over():
    assert expense("310", "300", None) == "over"


@pytest.mark.parametrize(("actual", "expected"), [("2400", "short"), ("4800", "reached"), ("5100", "reached")])
def test_income_is_short_until_the_expected_amount_is_in(actual, expected):
    assert standing("income", Decimal(actual), Decimal("4800"), elapsed=TEN_OF_31) == expected


def test_december_so_far_beats_novembers_and_rounds_up_to_whole_dollars():
    assert prefill(Decimal("41.10"), Decimal("148.20")) == Decimal("149")


def test_last_month_wins_when_it_was_bigger():
    assert prefill(Decimal("212.00"), Decimal("80.15")) == Decimal("212")


def test_nothing_in_either_month_suggests_nothing():
    assert prefill(Decimal("0"), Decimal("0")) is None


def test_refunds_that_outran_the_spending_suggest_nothing():
    assert prefill(Decimal("-15.00"), Decimal("0")) is None
