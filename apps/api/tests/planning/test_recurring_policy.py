from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from moneythread.banks.plaid_client import RecurringStreams
from moneythread.planning.models import RecurringStreamView
from moneythread.planning.recurring import hidden_of, monthly_amount, monthly_totals, to_recurring_stream_records, with_policy
from moneythread.transactions.transfers import is_own_transfer
from tests.plaid_fakes import plaid_stream as fake_stream


def plaid_stream(stream_id: str, **overrides):
    return fake_stream(stream_id, **{"last_amount": {"amount": 17.99, "iso_currency_code": "USD"}, **overrides})


def test_when_money_goes_out_on_a_schedule_then_it_is_an_outflow_stored_negative():
    [record] = to_recurring_stream_records(RecurringStreams(inflow=[], outflow=[plaid_stream("s1")]))

    assert (record.plaid_stream_id, record.plaid_account_id, record.direction) == ("s1", "a1", "outflow")
    assert (record.average_amount, record.last_amount) == (Decimal("-15.49"), Decimal("-17.99"))


def test_when_money_comes_in_on_a_schedule_then_it_is_an_inflow_stored_positive():
    payroll = plaid_stream("s2", description="PAYROLL", merchant_name=None, frequency="BIWEEKLY",
                           average_amount={"amount": -2500}, last_amount={"amount": -2512.4})

    [record] = to_recurring_stream_records(RecurringStreams(inflow=[payroll], outflow=[]))

    assert record.direction == "inflow"
    assert (record.average_amount, record.last_amount) == (Decimal("2500.00"), Decimal("2512.40"))
    assert record.iso_currency_code is None


def test_when_a_stream_is_mapped_then_its_schedule_and_category_come_from_plaid():
    [record] = to_recurring_stream_records(RecurringStreams(inflow=[], outflow=[plaid_stream("s1")]))

    assert (record.description, record.merchant_name, record.frequency) == ("NETFLIX.COM", "Netflix", "MONTHLY")
    assert (record.first_date, record.last_date) == (date(2026, 1, 15), date(2026, 11, 15))
    assert record.predicted_next_date == date(2026, 12, 15)
    assert (record.is_active, record.status, record.category) == (True, "MATURE", "ENTERTAINMENT")
    assert record.category_detailed == "ENTERTAINMENT_TV_AND_MOVIES"
    assert record.iso_currency_code == "USD"


@pytest.mark.parametrize(
    "category_detailed",
    [
        "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT",
        "TRANSFER_IN_ACCOUNT_TRANSFER",
        "TRANSFER_OUT_ACCOUNT_TRANSFER",
        "TRANSFER_IN_SAVINGS",
        "TRANSFER_OUT_SAVINGS",
        "TRANSFER_IN_INVESTMENT_AND_RETIREMENT_FUNDS",
        "TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS",
    ],
)
def test_when_money_only_moves_between_your_own_accounts_then_it_is_a_transfer(category_detailed):
    assert is_own_transfer(category_detailed) is True


@pytest.mark.parametrize(
    "category_detailed",
    [
        "TRANSFER_OUT_TRANSFER_OUT_FROM_APPS",
        "TRANSFER_IN_TRANSFER_IN_FROM_APPS",
        "TRANSFER_OUT_WIRE",
        "TRANSFER_OUT_CRYPTO",
        "TRANSFER_OUT_WITHDRAWAL",
        "LOAN_PAYMENTS_MORTGAGE_PAYMENT",
        "LOAN_PAYMENTS_CAR_PAYMENT",
        "ENTERTAINMENT_TV_AND_MOVIES",
        None,
    ],
)
def test_when_money_leaves_you_or_plaid_cant_say_then_it_is_not_a_transfer(category_detailed):
    assert is_own_transfer(category_detailed) is False


def test_when_a_stream_is_mapped_then_it_keeps_the_ids_of_the_payments_plaid_counted_in_it():
    [record] = to_recurring_stream_records(RecurringStreams(inflow=[], outflow=[fake_stream("s1", transaction_ids=["t1", "t2"])]))

    assert record.transaction_ids == ("t1", "t2")


def test_when_plaid_sends_a_blank_merchant_name_then_the_stream_has_none():
    [record] = to_recurring_stream_records(RecurringStreams(inflow=[], outflow=[plaid_stream("s1", merchant_name="")]))

    assert record.merchant_name is None


def test_when_plaid_cant_predict_the_next_date_or_category_then_they_stay_empty():
    stream = plaid_stream("s1", predicted_next_date=None, personal_finance_category=None)

    [record] = to_recurring_stream_records(RecurringStreams(inflow=[], outflow=[stream]))

    assert (record.predicted_next_date, record.category) == (None, None)


@pytest.mark.parametrize(
    ("frequency", "amount", "monthly"),
    [
        ("MONTHLY", "-15.49", "-15.49"),
        ("WEEKLY", "-10.00", "-43.33"),
        ("BIWEEKLY", "2500.00", "5416.67"),
        ("SEMI_MONTHLY", "1200.00", "2400.00"),
        ("ANNUALLY", "-139.00", "-11.58"),
    ],
)
def test_when_a_stream_repeats_then_its_monthly_amount_is_what_it_costs_per_month(frequency, amount, monthly):
    assert monthly_amount(frequency, Decimal(amount)) == Decimal(monthly)


def test_when_a_streams_frequency_is_unknown_then_it_has_no_monthly_amount():
    assert monthly_amount("UNKNOWN", Decimal("-20.00")) is None


def test_when_monthly_totals_are_added_up_then_money_in_and_out_are_kept_apart_and_unknowns_skipped():
    monthly_in, monthly_out = monthly_totals([Decimal("5416.67"), Decimal("-15.49"), None, Decimal("-11.58")])

    assert (monthly_in, monthly_out) == (Decimal("5416.67"), Decimal("-27.07"))


def test_when_there_are_no_streams_then_both_totals_are_zero():
    assert monthly_totals([]) == (Decimal("0.00"), Decimal("0.00"))


TRANSFERS = uuid4()
TRANSFER_CATEGORIES = frozenset({TRANSFERS})


def view(name: str, status: str, answer: bool | None, category_id: UUID | None = None) -> RecurringStreamView:
    return RecurringStreamView(
        id=uuid4(), account_name="Plaid Checking", direction="outflow", description=name.upper(), merchant_name=name, shown_name=name,
        frequency="WEEKLY", average_amount=Decimal("-40.00"), monthly_amount=None, iso_currency_code="USD",
        last_date=date(2026, 12, 6), predicted_next_date=date(2026, 12, 13), category=None, category_detailed=None,
        status=status, answer=answer, category_id=category_id,
    )


def test_when_plaid_has_only_just_spotted_a_stream_and_he_has_not_answered_then_it_is_asked_about():
    [spotted, proven] = with_policy([view("Royal Farms", "EARLY_DETECTION", None), view("Netflix", "MATURE", None)], TRANSFER_CATEGORIES)

    assert (spotted.ask, proven.ask) == (True, False)


def test_when_he_has_answered_then_it_is_kept_on_yes_and_left_out_on_no():
    kept = with_policy([view("Royal Farms", "EARLY_DETECTION", True), view("Gas", "EARLY_DETECTION", False), view("Netflix", "MATURE", False)], TRANSFER_CATEGORIES)

    assert [(s.merchant_name, s.ask) for s in kept] == [("Royal Farms", False)]


def test_when_a_stream_is_filed_in_a_transfer_category_then_it_is_not_recurring_money():
    kept = with_policy([view("Salary Vault", "MATURE", None, TRANSFERS), view("Netflix", "MATURE", None)], TRANSFER_CATEGORIES)

    assert [s.merchant_name for s in kept] == ["Netflix"]


def test_when_he_said_no_then_the_stream_is_hidden_where_he_can_bring_it_back_and_transfers_are_not():
    rows = [view("Sony", "MATURE", False), view("Vault", "MATURE", False, TRANSFERS), view("Netflix", "MATURE", None)]

    assert [s.merchant_name for s in hidden_of(rows, TRANSFER_CATEGORIES)] == ["Sony"]
