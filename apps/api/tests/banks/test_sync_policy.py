import datetime as dt
from datetime import date
from decimal import Decimal

import pytest

from moneythread.banks.plaid_client import PlaidError, SyncPage
from moneythread.banks.syncing import collect_changes, to_account_record, to_transaction_record
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction

pytestmark = pytest.mark.anyio


def page(added=(), modified=(), removed_ids=(), accounts=(), cursor="c1", has_more=False, status="HISTORICAL_UPDATE_COMPLETE"):
    return SyncPage(list(added), list(modified), list(removed_ids), list(accounts), cursor, has_more, status)


def test_when_plaid_reports_money_out_then_it_is_stored_negative():
    record = to_transaction_record(plaid_transaction("t1", amount=5.4))

    assert record.amount == Decimal("-5.40")


def test_when_plaid_reports_money_in_then_it_is_stored_positive():
    record = to_transaction_record(plaid_transaction("t1", amount=-2500))

    assert record.amount == Decimal("2500.00")


def test_when_amounts_have_float_noise_then_they_are_exact_cents():
    record = to_transaction_record(plaid_transaction("t1", amount=0.1 + 0.2))

    assert record.amount == Decimal("-0.30")


def test_when_a_transaction_is_mapped_then_dates_and_category_come_from_plaid():
    record = to_transaction_record(plaid_transaction("t1", date="2026-11-30", authorized_date="2026-11-28"))

    assert (record.date, record.authorized_date) == (date(2026, 11, 30), date(2026, 11, 28))
    assert (record.category, record.category_detailed) == ("TRANSPORTATION", "TRANSPORTATION_TAXIS_AND_RIDE_SHARES")


def test_when_plaid_sends_a_blank_merchant_name_then_the_transaction_has_none():
    record = to_transaction_record(plaid_transaction("t1", merchant_name=""))

    assert record.merchant_name is None


def test_when_a_transaction_has_no_category_then_it_is_left_empty():
    record = to_transaction_record(plaid_transaction("t1", personal_finance_category=None))

    assert (record.category, record.category_detailed) == (None, None)


def test_when_plaid_sends_a_transactions_details_then_they_are_kept():
    record = to_transaction_record(
        plaid_transaction(
            "t1",
            datetime="2026-11-30T18:04:00Z",
            authorized_datetime="2026-11-29T17:55:00Z",
            payment_channel="in store",
            logo_url="https://plaid-merchant-logos.plaid.com/uber_1060.png",
            website="uber.com",
            merchant_entity_id="eyoMKkdmj",
            original_description="UBER *TRIP 063015",
            personal_finance_category={
                "primary": "TRANSPORTATION",
                "detailed": "TRANSPORTATION_TAXIS_AND_RIDE_SHARES",
                "confidence_level": "VERY_HIGH",
            },
        )
    )

    assert record.datetime == dt.datetime(2026, 11, 30, 18, 4, tzinfo=dt.UTC)
    assert record.authorized_datetime == dt.datetime(2026, 11, 29, 17, 55, tzinfo=dt.UTC)
    assert (record.payment_channel, record.website, record.merchant_entity_id) == ("in store", "uber.com", "eyoMKkdmj")
    assert record.logo_url == "https://plaid-merchant-logos.plaid.com/uber_1060.png"
    assert (record.original_description, record.category_confidence) == ("UBER *TRIP 063015", "VERY_HIGH")


def test_when_plaid_sends_a_place_and_payment_details_then_only_the_filled_parts_are_kept():
    record = to_transaction_record(
        plaid_transaction(
            "t1",
            location={"address": "1 Market St", "city": "San Francisco", "region": "CA", "postal_code": None,
                      "country": "US", "lat": None, "lon": None, "store_number": None},
            payment_meta={"reference_number": None, "ppd_id": None, "payee": "SoFi", "by_order_of": None,
                          "payer": None, "payment_method": "ACH", "payment_processor": None, "reason": None},
            counterparties=[{"name": "Uber", "type": "merchant", "entity_id": "eyoMKkdmj", "website": "uber.com",
                             "logo_url": None, "confidence_level": "VERY_HIGH", "phone_number": None}],
        )
    )

    assert record.location == {"address": "1 Market St", "city": "San Francisco", "region": "CA", "country": "US"}
    assert record.payment_meta == {"payee": "SoFi", "payment_method": "ACH"}
    assert record.counterparties == [
        {"name": "Uber", "type": "merchant", "entity_id": "eyoMKkdmj", "website": "uber.com", "confidence_level": "VERY_HIGH"}
    ]


def test_when_plaid_sends_empty_details_then_none_are_kept():
    location = {"address": None, "city": None, "region": None, "postal_code": None, "country": None}
    record = to_transaction_record(
        plaid_transaction("t1", location=location, payment_meta={"payee": None}, counterparties=[], payment_channel="other")
    )

    assert (record.location, record.payment_meta, record.counterparties) == (None, None, None)
    assert (record.datetime, record.logo_url, record.original_description, record.category_confidence) == (None, None, None, None)


def test_when_a_checking_account_is_mapped_then_its_balance_stays_positive():
    record = to_account_record(plaid_account("a1", type="depository", current=110, available=100))

    assert (record.current_balance, record.available_balance) == (Decimal("110.00"), Decimal("100.00"))


def test_when_a_credit_card_is_mapped_then_what_is_owed_is_negative():
    record = to_account_record(plaid_account("a1", type="credit", subtype="credit card", current=410, available=None))

    assert (record.current_balance, record.available_balance) == (Decimal("-410.00"), None)


def test_when_a_loan_is_mapped_then_what_is_owed_is_negative():
    record = to_account_record(plaid_account("a1", type="loan", subtype="student", current=65262, available=None))

    assert record.current_balance == Decimal("-65262.00")


async def test_when_plaid_has_several_pages_then_they_are_collected_into_one_set_of_changes():
    plaid = FakePlaid(
        sync_pages=[
            page(added=[plaid_transaction("t1")], accounts=[plaid_account("a1")], cursor="c1", has_more=True),
            page(added=[plaid_transaction("t2")], accounts=[plaid_account("a1")], cursor="c2"),
        ]
    )

    changes, _ = await collect_changes(plaid, "access-1", cursor=None)

    assert sorted(r.plaid_transaction_id for r in changes.upserts) == ["t1", "t2"]
    assert [a.plaid_account_id for a in changes.accounts] == ["a1"]
    assert changes.next_cursor == "c2"
    assert plaid.sync_cursors == [None, "c1"]


async def test_when_a_transaction_is_added_then_removed_in_the_same_sync_then_it_is_only_removed():
    plaid = FakePlaid(
        sync_pages=[
            page(added=[plaid_transaction("pending-1")], has_more=True),
            page(added=[plaid_transaction("posted-1")], removed_ids=["pending-1"]),
        ]
    )

    changes, _ = await collect_changes(plaid, "access-1", cursor="c0")

    assert [r.plaid_transaction_id for r in changes.upserts] == ["posted-1"]
    assert changes.removed_ids == ["pending-1"]


async def test_when_data_changes_mid_pagination_then_the_sync_restarts_from_the_original_cursor():
    plaid = FakePlaid(
        sync_pages=[
            page(added=[plaid_transaction("t1")], cursor="c1", has_more=True),
            PlaidError("TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION", "retry"),
            page(added=[plaid_transaction("t1"), plaid_transaction("t2")], cursor="c9"),
        ]
    )

    changes, _ = await collect_changes(plaid, "access-1", cursor="c0")

    assert plaid.sync_cursors == ["c0", "c1", "c0"]
    assert sorted(r.plaid_transaction_id for r in changes.upserts) == ["t1", "t2"]
    assert changes.next_cursor == "c9"


async def test_when_plaid_fails_another_way_then_the_error_reaches_the_caller():
    plaid = FakePlaid(sync_pages=[PlaidError("ITEM_LOGIN_REQUIRED", "the login details have changed")])

    with pytest.raises(PlaidError):
        await collect_changes(plaid, "access-1", cursor=None)
