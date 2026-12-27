import dataclasses
import datetime as dt
from decimal import Decimal
import uuid
from uuid import uuid4

import pytest

from moneythread.home.calendar import calendar_days, occurrences
from moneythread.home.cash_flow import fill_months
from moneythread.home.models import CalendarItem, CategoryAmount, MonthFlow
from moneythread.home.spending import top_categories
from moneythread.planning.models import LiabilityView, RecurringStreamView
from moneythread.transactions.transfers import is_own_transfer

D = dt.date
DECEMBER = D(2026, 12, 1)


def test_when_a_month_had_no_transactions_then_it_is_still_there_with_nothing_in_or_out():
    months = [D(2026, 10, 1), D(2026, 11, 1), D(2026, 12, 1)]
    totals = {D(2026, 11, 1): (Decimal("2500.00"), Decimal("-830.25"))}

    assert fill_months(months, totals) == [
        MonthFlow(D(2026, 10, 1), Decimal("0.00"), Decimal("0.00")),
        MonthFlow(D(2026, 11, 1), Decimal("2500.00"), Decimal("-830.25")),
        MonthFlow(D(2026, 12, 1), Decimal("0.00"), Decimal("0.00")),
    ]


TRAVEL, EATING_OUT, ENTERTAINMENT, TRANSPORT, SHOPPING, HEALTH = (uuid4() for _ in range(6))


def test_when_there_are_more_than_five_categories_then_the_biggest_five_lead_and_the_rest_have_no_category():
    rows = [
        (TRAVEL, Decimal("-350.00")),
        (EATING_OUT, Decimal("-450.00")),
        (ENTERTAINMENT, Decimal("-100.00")),
        (TRANSPORT, Decimal("-50.00")),
        (SHOPPING, Decimal("-300.00")),
        (HEALTH, Decimal("-150.00")),
    ]

    total, categories = top_categories(rows)

    assert total == Decimal("-1400.00")
    assert categories == [
        CategoryAmount(EATING_OUT, Decimal("-450.00")),
        CategoryAmount(TRAVEL, Decimal("-350.00")),
        CategoryAmount(SHOPPING, Decimal("-300.00")),
        CategoryAmount(HEALTH, Decimal("-150.00")),
        CategoryAmount(ENTERTAINMENT, Decimal("-100.00")),
        CategoryAmount(None, Decimal("-50.00")),
    ]


def test_when_there_are_five_categories_or_fewer_then_there_is_no_rest():
    total, categories = top_categories([(TRAVEL, Decimal("-10.00")), (TRANSPORT, Decimal("-5.00"))])

    assert total == Decimal("-15.00")
    assert categories == [CategoryAmount(TRAVEL, Decimal("-10.00")), CategoryAmount(TRANSPORT, Decimal("-5.00"))]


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


def stream(name: str, predicted: dt.date | None, amount: str, frequency: str = "MONTHLY") -> RecurringStreamView:
    return RecurringStreamView(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, name),
        account_name="Plaid Checking",
        direction="outflow" if Decimal(amount) < 0 else "inflow",
        description=name.upper(),
        merchant_name=name,
        shown_name=name,
        frequency=frequency,
        average_amount=Decimal(amount),
        monthly_amount=Decimal(amount),
        iso_currency_code="USD",
        last_date=D(2026, 11, 15),
        predicted_next_date=predicted,
        category=None,
        category_detailed=None,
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
        today=D(2026, 12, 1),
    )

    assert [(day.date, day.items) for day in days] == [
        (D(2026, 12, 4), [CalendarItem("recurring", "Payroll", Decimal("2500.00"), stream_id=uuid.uuid5(uuid.NAMESPACE_DNS, "Payroll"), state="upcoming")]),
        (
            D(2026, 12, 15),
            [
                CalendarItem("bill", "Plaid Credit Card", Decimal("-35.00")),
                CalendarItem("recurring", "Netflix", Decimal("-15.49"), stream_id=uuid.uuid5(uuid.NAMESPACE_DNS, "Netflix"), state="upcoming"),
            ],
        ),
    ]


def test_a_stream_on_the_calendar_is_called_by_its_name_to_show():
    payroll = dataclasses.replace(stream("Payroll", D(2026, 12, 4), "2500.00"), merchant_name=None, shown_name="NORTH HARBOR HEA")

    [day] = calendar_days([payroll], [], DECEMBER, {}, today=D(2026, 12, 1))

    assert [item.name for item in day.items] == ["NORTH HARBOR HEA"]


def test_when_a_bill_has_no_due_date_or_is_due_another_month_then_it_is_not_on_the_calendar():
    bills = [bill("No date", None, "35.00"), bill("January", D(2027, 1, 4), "35.00")]

    assert calendar_days([], bills, DECEMBER, {}, today=D(2026, 12, 1)) == []


def test_when_a_bill_has_no_minimum_then_it_is_on_its_day_without_an_amount():
    [day] = calendar_days([], [bill("Plaid Credit Card", D(2026, 12, 4), None)], DECEMBER, {}, today=D(2026, 12, 1))

    assert day.items == [CalendarItem("bill", "Plaid Credit Card", None)]


def test_the_transfer_list_is_shared_by_recurring_money_and_transactions():
    assert is_own_transfer("TRANSFER_OUT_SAVINGS") is True
    assert is_own_transfer("FOOD_AND_DRINK_GROCERIES") is False


def test_when_money_was_spent_on_a_day_then_the_calendar_has_that_day_with_what_was_spent():
    spent = {D(2026, 12, 2): Decimal("-80.00"), D(2026, 12, 15): Decimal("-12.00")}

    days = calendar_days([stream("Netflix", D(2026, 12, 15), "-15.49")], [], DECEMBER, spent, today=D(2026, 12, 1))

    assert [(day.date, day.spent, len(day.items)) for day in days] == [
        (D(2026, 12, 2), Decimal("-80.00"), 0),
        (D(2026, 12, 15), Decimal("-12.00"), 1),
    ]


def test_when_nothing_was_spent_on_a_day_with_something_due_then_its_spent_is_empty():
    [day] = calendar_days([stream("Netflix", D(2026, 12, 15), "-15.49")], [], DECEMBER, {}, today=D(2026, 12, 1))

    assert day.spent is None


def states(days) -> list[tuple[dt.date, str | None, Decimal | None]]:
    return [(day.date, item.state, item.amount) for day in days for item in day.items]


def test_when_pay_already_came_this_month_then_it_is_paid_on_the_day_it_landed_and_the_rest_is_upcoming():
    pay = stream("North Harbor", D(2026, 12, 17), "495.00", "WEEKLY")
    first, second = uuid4(), uuid4()
    landed = {pay.id: [(D(2026, 12, 3), Decimal("495.00"), first), (D(2026, 12, 10), Decimal("502.10"), second)]}

    days = calendar_days([pay], [], DECEMBER, {}, today=D(2026, 12, 11), paid=landed)

    assert states(days) == [
        (D(2026, 12, 3), "paid", Decimal("495.00")),
        (D(2026, 12, 10), "paid", Decimal("502.10")),
        (D(2026, 12, 17), "upcoming", Decimal("495.00")),
        (D(2026, 12, 24), "upcoming", Decimal("495.00")),
        (D(2026, 12, 31), "upcoming", Decimal("495.00")),
    ]
    assert [item.transaction_id for day in days for item in day.items] == [first, second, None, None, None]


def test_when_pay_is_due_today_and_not_in_yet_then_it_is_still_upcoming():
    days = calendar_days([stream("North Harbor", D(2026, 12, 11), "260.00", "WEEKLY")], [], DECEMBER, {}, today=D(2026, 12, 11))

    assert states(days)[0] == (D(2026, 12, 11), "upcoming", Decimal("260.00"))


def test_when_its_day_passed_and_plaid_hasnt_shown_it_then_it_is_late_until_the_next_one_is_due():
    days = calendar_days([stream("North Harbor", D(2026, 12, 4), "260.00", "WEEKLY")], [], DECEMBER, {}, today=D(2026, 12, 12))

    assert states(days)[:2] == [(D(2026, 12, 11), "late", Decimal("260.00")), (D(2026, 12, 18), "upcoming", Decimal("260.00"))]


def test_when_a_bill_is_due_then_it_has_no_paid_or_upcoming_mark():
    [day] = calendar_days([], [bill("Plaid Credit Card", D(2026, 12, 4), "35.00")], DECEMBER, {}, today=D(2026, 12, 10))

    assert day.items[0].state is None
