import datetime as dt
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from moneythread.accounts.models import AccountView
from moneythread.home.models import NetWorthPoint
from moneythread.home.net_worth_history import change_between, range_start, rebuild_days

D = dt.date
TODAY = D(2026, 12, 4)


def account(type: str, balance: str | None) -> AccountView:
    return AccountView(
        id=uuid4(),
        bank_link_id=uuid4(),
        institution_name="First Platypus Bank",
        name=f"Plaid {type}",
        mask=None,
        type=type,
        subtype=None,
        current_balance=None if balance is None else Decimal(balance),
        available_balance=None,
        iso_currency_code="USD",
        balance_as_of=None,
    )


def values(points: list[NetWorthPoint]) -> list[tuple[dt.date, str, bool]]:
    return [(p.date, f"{p.net_worth:.2f}", p.estimated) for p in points]


def test_when_there_is_no_history_then_cash_walks_back_through_its_transactions():
    checking = account("depository", "100.00")
    daily: dict[UUID, dict[dt.date, Decimal]] = {
        checking.id: {D(2026, 12, 4): Decimal("-20.00"), D(2026, 12, 3): Decimal("50.00")}
    }

    points = rebuild_days([checking], daily, {}, D(2026, 12, 2), TODAY)

    assert values(points) == [
        (D(2026, 12, 2), "70.00", True),
        (D(2026, 12, 3), "120.00", True),
        (D(2026, 12, 4), "100.00", False),
    ]


def test_when_a_card_was_spent_on_then_walking_back_it_owed_less():
    card = account("credit", "-410.00")
    daily = {card.id: {D(2026, 12, 4): Decimal("-60.00")}}

    points = rebuild_days([card], daily, {}, D(2026, 12, 3), TODAY)

    assert values(points) == [(D(2026, 12, 3), "-350.00", True), (D(2026, 12, 4), "-410.00", False)]


def test_when_a_balance_was_kept_on_a_day_then_that_day_is_real_and_walking_back_starts_from_it():
    checking = account("depository", "100.00")
    daily = {checking.id: {D(2026, 12, 2): Decimal("10.00"), D(2026, 12, 4): Decimal("-5.00")}}
    kept = {checking.id: {D(2026, 12, 2): Decimal("80.00")}}

    points = rebuild_days([checking], daily, kept, D(2026, 12, 1), TODAY)

    assert values(points) == [
        (D(2026, 12, 1), "70.00", True),
        (D(2026, 12, 2), "80.00", False),
        (D(2026, 12, 3), "105.00", True),
        (D(2026, 12, 4), "100.00", False),
    ]


@pytest.mark.parametrize("type", ["investment", "loan", "other"])
def test_when_an_account_moves_without_transactions_then_its_unknown_days_hold_its_nearest_known_balance(type):
    holding = account(type, "5000.00")
    kept = {holding.id: {D(2026, 12, 2): Decimal("4800.00")}}
    daily = {holding.id: {D(2026, 12, 3): Decimal("999.00")}}

    points = rebuild_days([holding], daily, kept, D(2026, 12, 1), TODAY)

    assert values(points) == [
        (D(2026, 12, 1), "4800.00", True),
        (D(2026, 12, 2), "4800.00", False),
        (D(2026, 12, 3), "5000.00", True),
        (D(2026, 12, 4), "5000.00", False),
    ]


def test_when_accounts_are_added_up_then_a_day_is_estimated_if_any_account_on_it_is():
    checking, card = account("depository", "100.00"), account("credit", "-40.00")
    kept = {checking.id: {D(2026, 12, 3): Decimal("100.00")}}

    points = rebuild_days([checking, card], {}, kept, D(2026, 12, 3), TODAY)

    assert values(points) == [(D(2026, 12, 3), "60.00", True), (D(2026, 12, 4), "60.00", False)]


def test_when_the_bank_gave_no_balance_then_the_account_is_left_out_as_it_is_on_the_dashboard():
    points = rebuild_days([account("depository", None), account("depository", "1.00")], {}, {}, TODAY, TODAY)

    assert values(points) == [(TODAY, "1.00", False)]


def test_when_nothing_is_linked_then_every_day_is_zero_and_real():
    assert values(rebuild_days([], {}, {}, D(2026, 12, 3), TODAY)) == [
        (D(2026, 12, 3), "0.00", False),
        (D(2026, 12, 4), "0.00", False),
    ]


@pytest.mark.parametrize(
    ("range_name", "start"),
    [
        ("1W", D(2026, 11, 27)),
        ("1M", D(2026, 11, 4)),
        ("3M", D(2026, 9, 4)),
        ("YTD", D(2026, 1, 1)),
        ("ALL", D(2024, 12, 4)),
    ],
)
def test_each_range_starts_where_its_button_says(range_name, start):
    assert range_start(range_name, TODAY) == start


def test_when_a_month_back_has_no_such_day_then_the_range_starts_on_that_months_last_day():
    assert range_start("1M", D(2026, 3, 31)) == D(2026, 2, 28)


def test_the_change_is_last_minus_first_with_its_percent_of_the_first():
    points = [NetWorthPoint(D(2026, 12, 1), Decimal("200.00"), True), NetWorthPoint(TODAY, Decimal("211.00"), False)]

    assert change_between(points) == (Decimal("11.00"), Decimal("5.5"))


def test_when_net_worth_started_below_zero_then_getting_less_negative_is_a_positive_percent():
    points = [NetWorthPoint(D(2026, 12, 1), Decimal("-400.00"), True), NetWorthPoint(TODAY, Decimal("-300.00"), False)]

    assert change_between(points) == (Decimal("100.00"), Decimal("25.0"))


def test_when_net_worth_started_at_zero_then_there_is_no_percent():
    points = [NetWorthPoint(D(2026, 12, 1), Decimal("0.00"), False), NetWorthPoint(TODAY, Decimal("50.00"), False)]

    assert change_between(points) == (Decimal("50.00"), None)


def test_when_each_account_is_asked_for_then_each_gets_its_own_days_and_the_loan_holds_its_kept_balance():
    from moneythread.home.net_worth_history import account_histories

    card = account("credit", "-1680.00")
    loan = account("loan", "-3700.00")
    no_balance = account("depository", None)
    moved = {card.id: {D(2026, 12, 4): Decimal("120.00")}}
    kept = {loan.id: {D(2026, 12, 2): Decimal("-3766.00")}}

    histories = account_histories([card, loan, no_balance], moved, kept, D(2026, 12, 2), TODAY)

    by_id = {h.account_id: [(p.date, f"{p.balance:.2f}", p.estimated) for p in h.points] for h in histories}
    assert by_id == {
        card.id: [(D(2026, 12, 2), "-1800.00", True), (D(2026, 12, 3), "-1800.00", True), (TODAY, "-1680.00", False)],
        loan.id: [(D(2026, 12, 2), "-3766.00", False), (D(2026, 12, 3), "-3700.00", True), (TODAY, "-3700.00", False)],
    }
