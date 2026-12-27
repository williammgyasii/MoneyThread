import dataclasses
import datetime as dt
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.planning.marks import counted, to_stream
from moneythread.planning.models import Mark, Payment

D = dt.date


def a_mark(frequency: str = "MONTHLY", started_on: dt.date = D(2026, 12, 25), amount: str = "-49.00", **overrides) -> Mark:
    fields = {
        "id": uuid4(), "direction": "outflow", "frequency": frequency, "started_on": started_on, "started_amount": Decimal(amount),
        "purpose": None, "stopped": False, "cancelled": False, **overrides,
    }
    return Mark(**fields)


def paid(day: dt.date, amount: str = "-49.00", **overrides) -> Payment:
    fields = {
        "id": uuid4(), "date": day, "amount": Decimal(amount), "account_name": "Plaid Checking", "description": "LEARNHUB.ORG",
        "merchant_name": "Learnhub", "shown_name": "Learnhub", "iso_currency_code": "USD", "category": "GENERAL_SERVICES",
        "category_detailed": "GENERAL_SERVICES_EDUCATION", "category_id": None, **overrides,
    }
    return Payment(**fields)


def days(payments: list[Payment]) -> list[dt.date]:
    return [payment.date for payment in payments]


def test_when_a_first_payment_is_marked_monthly_then_it_is_recurring_with_its_amount_and_next_date():
    stream = to_stream(a_mark(purpose="For my sister"), [paid(D(2026, 12, 25))])

    assert stream is not None
    assert (stream.shown_name, stream.frequency, stream.average_amount) == ("Learnhub", "MONTHLY", Decimal("-49.00"))
    assert (stream.last_date, stream.predicted_next_date) == (D(2026, 12, 25), D(2027, 1, 25))
    assert (stream.yours, stream.purpose, stream.answer) == (True, "For my sister", None)


@pytest.mark.parametrize(
    ("frequency", "next_date"),
    [
        ("WEEKLY", D(2027, 1, 1)),
        ("BIWEEKLY", D(2027, 1, 8)),
        ("SEMI_MONTHLY", D(2027, 1, 10)),
        ("MONTHLY", D(2027, 1, 25)),
        ("ANNUALLY", D(2027, 12, 25)),
    ],
)
def test_the_next_date_is_one_step_after_the_last_payment(frequency, next_date):
    stream = to_stream(a_mark(frequency), [paid(D(2026, 12, 25))])

    assert stream is not None and stream.predicted_next_date == next_date


def test_when_the_next_payment_has_another_amount_then_it_counts_and_the_amount_shown_is_the_average():
    payments = [paid(D(2026, 12, 25), "-12.00"), paid(D(2027, 1, 27), "-15.00")]

    stream = to_stream(a_mark(amount="-12.00"), payments)

    assert stream is not None
    assert (stream.average_amount, stream.last_date, stream.predicted_next_date) == (Decimal("-13.50"), D(2027, 1, 27), D(2027, 2, 27))


def test_when_an_extra_purchase_comes_mid_month_then_it_is_not_counted_and_the_next_date_stays():
    payments = [paid(D(2026, 12, 25)), paid(D(2027, 1, 6), "-20.00")]

    assert days(counted(a_mark(), payments)) == [D(2026, 12, 25)]


def test_when_two_charges_are_near_one_due_date_then_the_closest_counts():
    payments = [paid(D(2026, 12, 25)), paid(D(2027, 1, 20), "-20.00"), paid(D(2027, 1, 26))]

    assert days(counted(a_mark(), payments)) == [D(2026, 12, 25), D(2027, 1, 26)]


def test_when_two_charges_come_on_the_same_day_then_the_one_like_the_last_payment_counts():
    first = paid(D(2026, 12, 25))
    same_day = [paid(D(2027, 1, 25), "-200.00"), paid(D(2027, 1, 25), "-49.00")]

    assert [p.amount for p in counted(a_mark(), [first, *same_day])] == [Decimal("-49.00"), Decimal("-49.00")]


def test_when_a_month_is_missed_then_a_payment_near_a_later_due_date_still_counts():
    payments = [paid(D(2026, 12, 25)), paid(D(2027, 2, 24))]

    assert days(counted(a_mark(), payments)) == [D(2026, 12, 25), D(2027, 2, 24)]


def test_when_the_day_drifts_a_little_each_month_then_it_is_followed():
    drifting = [D(2026, 12, 25), D(2027, 1, 29), D(2027, 3, 4), D(2027, 4, 8)]

    assert days(counted(a_mark(), [paid(day) for day in drifting])) == drifting


def test_when_the_marked_row_shares_its_day_with_another_charge_then_the_marked_amount_is_the_first_payment():
    payments = [paid(D(2026, 12, 25), "-9.00"), paid(D(2026, 12, 25), "-49.00")]

    assert [p.amount for p in counted(a_mark(), payments)] == [Decimal("-49.00")]


def test_when_the_marked_row_is_gone_then_the_nearest_later_payment_takes_its_place():
    assert days(counted(a_mark(), [paid(D(2027, 1, 25))])) == [D(2027, 1, 25)]


def test_when_no_payment_is_left_then_there_is_nothing_to_show():
    assert to_stream(a_mark(), []) is None


def test_the_account_and_category_are_the_last_payments():
    category = uuid4()
    moved = dataclasses.replace(paid(D(2027, 1, 25)), account_name="Quicksilver", category_id=category)

    stream = to_stream(a_mark(), [paid(D(2026, 12, 25)), moved])

    assert stream is not None and (stream.account_name, stream.category_id) == ("Quicksilver", category)


def test_when_he_stopped_it_then_it_reads_as_answered_no():
    stream = to_stream(a_mark(stopped=True, cancelled=True), [paid(D(2026, 12, 25))])

    assert stream is not None and (stream.answer, stream.cancelled) == (False, True)
