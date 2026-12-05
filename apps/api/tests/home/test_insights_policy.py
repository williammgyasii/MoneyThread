import datetime as dt
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.home.calendar import calendar_days, occurrences
from moneythread.home.cash_flow import fill_months, months_back
from moneythread.home.models import CalendarItem, CategoryAmount, MonthFlow
from moneythread.home.spending import top_categories
from moneythread.planning.models import LiabilityView, RecurringStreamView
from moneythread.transactions.transfers import is_own_transfer

D = dt.date
DECEMBER = D(2026, 12, 1)


def test_when_six_months_are_asked_for_then_they_end_with_this_month_oldest_first():
    assert months_back(D(2026, 12, 3), 6) == [D(2026, m, 1) for m in range(7, 13)]


def test_when_the_months_cross_new_year_then_they_run_on_from_last_year():
    assert months_back(D(2026, 2, 10), 3) == [D(2025, 12, 1), D(2026, 1, 1), D(2026, 2, 1)]


def test_when_a_month_had_no_transactions_then_it_is_still_there_with_nothing_in_or_out():
    months = [D(2026, 10, 1), D(2026, 11, 1), D(2026, 12, 1)]
    totals = {D(2026, 11, 1): (Decimal("2500.00"), Decimal("-830.25"))}

    assert fill_months(months, totals) == [
        MonthFlow(D(2026, 10, 1), Decimal("0.00"), Decimal("0.00")),
        MonthFlow(D(2026, 11, 1), Decimal("2500.00"), Decimal("-830.25")),
        MonthFlow(D(2026, 12, 1), Decimal("0.00"), Decimal("0.00")),
    ]


def test_when_there_are_more_than_five_categories_then_the_biggest_five_lead_and_the_rest_are_other():
    rows = [
        ("TRAVEL", Decimal("-350.00")),
        ("FOOD_AND_DRINK", Decimal("-450.00")),
        ("ENTERTAINMENT", Decimal("-100.00")),
        ("TRANSPORTATION", Decimal("-50.00")),
        ("SHOPPING", Decimal("-300.00")),
        ("MEDICAL", Decimal("-150.00")),
        (None, Decimal("-20.00")),
    ]

    total, categories = top_categories(rows)

    assert total == Decimal("-1420.00")
    assert categories == [
        CategoryAmount("FOOD_AND_DRINK", Decimal("-450.00")),
        CategoryAmount("TRAVEL", Decimal("-350.00")),
        CategoryAmount("SHOPPING", Decimal("-300.00")),
        CategoryAmount("MEDICAL", Decimal("-150.00")),
        CategoryAmount("ENTERTAINMENT", Decimal("-100.00")),
        CategoryAmount("OTHER", Decimal("-70.00")),
    ]


def test_when_there_are_five_categories_or_fewer_then_there_is_no_other():
    total, categories = top_categories([("TRAVEL", Decimal("-10.00")), (None, Decimal("-5.00"))])

    assert total == Decimal("-15.00")
    assert categories == [CategoryAmount("TRAVEL", Decimal("-10.00")), CategoryAmount("OTHER", Decimal("-5.00"))]


def test_when_nothing_was_spent_then_the_total_is_zero_and_there_are_no_categories():
    assert top_categories([]) == (Decimal("0.00"), [])


@pytest.mark.parametrize(
    ("predicted", "frequency", "days"),
    [
        (D(2026, 12, 1), "WEEKLY", [1, 8, 15, 22, 29]),
        (D(2026, 11, 20), "WEEKLY", [4, 11, 18, 25]),
        (D(2026, 12, 3), "BIWEEKLY", [3, 17, 31]),
        (D(2026, 12, 1), "SEMI_MONTHLY", [1, 16]),
        (D(2026, 11, 20), "SEMI_MONTHLY", [5, 20]),
        (D(2026, 12, 15), "MONTHLY", [15]),
        (D(2026, 11, 15), "MONTHLY", [15]),
        (D(2026, 12, 9), "ANNUALLY", [9]),
        (D(2026, 12, 9), "UNKNOWN", [9]),
    ],
)
def test_when_a_stream_repeats_then_it_is_on_each_day_it_falls_in_the_month(predicted, frequency, days):
    assert occurrences(predicted, frequency, DECEMBER) == [D(2026, 12, d) for d in days]


def test_when_a_monthly_stream_falls_on_the_31st_then_a_shorter_month_has_it_on_its_last_day():
    assert occurrences(D(2027, 1, 31), "MONTHLY", D(2027, 2, 1)) == [D(2027, 2, 28)]


@pytest.mark.parametrize(
    ("predicted", "frequency"),
    [(None, "MONTHLY"), (D(2027, 1, 5), "MONTHLY"), (D(2027, 3, 1), "ANNUALLY"), (D(2026, 11, 9), "UNKNOWN")],
)
def test_when_plaid_has_no_date_or_the_stream_is_not_due_this_month_then_it_is_not_on_the_calendar(predicted, frequency):
    assert occurrences(predicted, frequency, DECEMBER) == []


def stream(name: str, predicted: dt.date | None, amount: str, *, is_transfer: bool = False) -> RecurringStreamView:
    return RecurringStreamView(
        id=uuid4(),
        account_name="Plaid Checking",
        direction="outflow" if Decimal(amount) < 0 else "inflow",
        description=name.upper(),
        merchant_name=name,
        frequency="MONTHLY",
        average_amount=Decimal(amount),
        monthly_amount=Decimal(amount),
        iso_currency_code="USD",
        last_date=D(2026, 11, 15),
        predicted_next_date=predicted,
        category=None,
        category_detailed=None,
        is_transfer=is_transfer,
    )


def bill(name: str, due: dt.date | None, minimum: str | None) -> LiabilityView:
    return LiabilityView(
        account_id=uuid4(),
        account_name=name,
        mask="3333",
        institution_name="First Platypus Bank",
        kind="credit",
        minimum_payment=None if minimum is None else Decimal(minimum),
        next_payment_due_date=due,
        last_statement_balance=Decimal("640.50"),
        interest_rate_percent=None,
        is_overdue=False,
        iso_currency_code="USD",
    )


def test_when_streams_and_bills_are_due_then_each_day_lists_them_biggest_first_and_bills_are_money_out():
    days = calendar_days(
        [stream("Netflix", D(2026, 12, 15), "-15.49"), stream("Payroll", D(2026, 12, 4), "2500.00")],
        [bill("Plaid Credit Card", D(2026, 12, 15), "35.00")],
        DECEMBER,
        {},
    )

    assert [(day.date, day.items) for day in days] == [
        (D(2026, 12, 4), [CalendarItem("recurring", "Payroll", Decimal("2500.00"), False)]),
        (
            D(2026, 12, 15),
            [
                CalendarItem("bill", "Plaid Credit Card", Decimal("-35.00"), False),
                CalendarItem("recurring", "Netflix", Decimal("-15.49"), False),
            ],
        ),
    ]


def test_when_a_bill_has_no_due_date_or_is_due_another_month_then_it_is_not_on_the_calendar():
    bills = [bill("No date", None, "35.00"), bill("January", D(2027, 1, 4), "35.00")]

    assert calendar_days([], bills, DECEMBER, {}) == []


def test_when_a_bill_has_no_minimum_then_it_is_on_its_day_without_an_amount():
    [day] = calendar_days([], [bill("Plaid Credit Card", D(2026, 12, 4), None)], DECEMBER, {})

    assert day.items == [CalendarItem("bill", "Plaid Credit Card", None, False)]


def test_when_a_card_payment_recurs_then_the_calendar_marks_it_as_a_transfer():
    [day] = calendar_days([stream("Card payment", D(2026, 12, 9), "-640.50", is_transfer=True)], [], DECEMBER, {})

    assert day.items[0].is_transfer is True


def test_the_transfer_list_is_shared_by_recurring_money_and_transactions():
    assert is_own_transfer("TRANSFER_OUT_SAVINGS") is True
    assert is_own_transfer("FOOD_AND_DRINK_GROCERIES") is False


def test_when_money_was_spent_on_a_day_then_the_calendar_has_that_day_with_what_was_spent():
    spent = {D(2026, 12, 2): Decimal("-80.00"), D(2026, 12, 15): Decimal("-12.00")}

    days = calendar_days([stream("Netflix", D(2026, 12, 15), "-15.49")], [], DECEMBER, spent)

    assert [(day.date, day.spent, len(day.items)) for day in days] == [
        (D(2026, 12, 2), Decimal("-80.00"), 0),
        (D(2026, 12, 15), Decimal("-12.00"), 1),
    ]


def test_when_nothing_was_spent_on_a_day_with_something_due_then_its_spent_is_empty():
    [day] = calendar_days([stream("Netflix", D(2026, 12, 15), "-15.49")], [], DECEMBER, {})

    assert day.spent is None
