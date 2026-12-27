import dataclasses
import datetime as dt
from decimal import Decimal
from uuid import uuid4

from moneythread.transactions.models import TransactionView, TransferSide
from moneythread.transactions.routes import transaction_row_json


def test_when_a_row_has_another_side_then_it_says_which_row_and_which_account():
    savings = TransferSide(id=uuid4(), account_id=uuid4(), account_name="SoFi Savings", account_mask="8238", date=dt.date(2026, 11, 6))
    row = TransactionView(
        id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
        institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 11, 5),
        authorized_date=None, name="TO SAVINGS", merchant_name=None, shown_name="TO SAVINGS", amount=Decimal("-200.00"), iso_currency_code="USD",
        category="TRANSFER_OUT", category_detailed="TRANSFER_OUT_SAVINGS", pending=False, logo_url=None,
        payment_channel="other", balance_after=Decimal("10.00"), first_seen_at=None, datetime=None,
        authorized_datetime=None, filed=None, category_set_by=None, rule_clash=None, counterpart=savings,
    )

    assert transaction_row_json(row)["counterpart"] == {
        "id": str(savings.id),
        "account": {"id": str(savings.account_id), "name": "SoFi Savings", "mask": "8238"},
    }


def test_a_row_says_the_name_to_show_beside_what_the_bank_sent():
    row = TransactionView(
        id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
        institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 11, 5),
        authorized_date=None, name="PAYROLL ACME", merchant_name=None, shown_name="PAYROLL ACME", amount=Decimal("2500.00"),
        iso_currency_code="USD", category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="other",
        balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=None, category_set_by=None, rule_clash=None,
    )

    json = transaction_row_json(row)

    assert (json["shown_name"], json["name"], json["merchant_name"]) == ("PAYROLL ACME", "PAYROLL ACME", None)


def test_when_a_row_was_stored_before_first_seen_was_kept_then_it_says_null_and_otherwise_the_moment():
    seen = dt.datetime(2026, 12, 5, 14, 3, tzinfo=dt.UTC)
    row = TransactionView(
        id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
        institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 11, 5),
        authorized_date=None, name="UBER", merchant_name="Uber", shown_name="Uber", amount=Decimal("-26.94"), iso_currency_code="USD",
        category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="online",
        balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=None, category_set_by=None, rule_clash=None,
    )

    assert transaction_row_json(row)["first_seen_at"] is None
    assert transaction_row_json(dataclasses.replace(row, first_seen_at=seen))["first_seen_at"] == "2026-12-05T14:03:00+00:00"


def test_when_the_bank_gave_a_time_then_the_row_says_it_and_otherwise_null():
    paid = dt.datetime(2026, 12, 5, 14, 12, tzinfo=dt.UTC)
    row = TransactionView(
        id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
        institution_name="Chase", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 12, 5),
        authorized_date=None, name="BLUE BOTTLE", merchant_name="Blue Bottle", shown_name="Blue Bottle", amount=Decimal("-6.50"),
        iso_currency_code="USD", category=None, category_detailed=None, pending=False, logo_url=None,
        payment_channel="in store", balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=None, category_set_by=None, rule_clash=None,
    )

    assert transaction_row_json(row)["time"] is None
    assert transaction_row_json(dataclasses.replace(row, authorized_datetime=paid))["time"] == "2026-12-05T14:12:00+00:00"
