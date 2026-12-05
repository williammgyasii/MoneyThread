import base64
import datetime as dt
from decimal import Decimal
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from moneythread.adapters.plaid_client import PlaidError, RecurringStreams, SyncPage
from moneythread.adapters.token_cipher import TokenCipher
from moneythread.app import create_app
from moneythread.routes.deps import get_cipher, get_current_user, get_database, get_plaid, get_settings
from tests.test_bank_links_locked import settings as settings_with_lock
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_credit_card, plaid_stream, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

unlocked_settings = settings_with_lock(bank_links_locked=False)
locked_settings = settings_with_lock(bank_links_locked=True)


def in_days(days: int) -> str:
    return (dt.date.today() + dt.timedelta(days=days)).isoformat()


@pytest.fixture
def exchange_error():
    return None


@pytest.fixture
async def api(database, new_user, exchange_error):
    user = await new_user()
    suffix = uuid.uuid4().hex[:8]
    account_id = f"acct-{suffix}"
    accounts = [plaid_account(account_id), plaid_account(f"{account_id}-cc", type="credit", subtype="credit card", current=410, available=None)]
    plaid = FakePlaid(
        item_id=f"item-{suffix}",
        exchange_error=exchange_error,
        sync_pages=[
            SyncPage(
                added=[
                    plaid_transaction(f"t1-{suffix}", account_id=account_id, amount=12.5, date="2026-11-30"),
                    plaid_transaction(f"t2-{suffix}", account_id=account_id, amount=-2500, name="Payroll", date="2026-11-29"),
                ],
                modified=[],
                removed_ids=[],
                accounts=accounts,
                next_cursor="c1",
                has_more=False,
                update_status="HISTORICAL_UPDATE_COMPLETE",
            )
        ],
        balances=accounts,
        liabilities={"credit": [plaid_credit_card(f"{account_id}-cc")]},
        recurring=RecurringStreams(
            inflow=[
                plaid_stream(
                    f"pay-{suffix}", account_id=account_id, amount=-2500, frequency="BIWEEKLY", description="PAYROLL",
                    merchant_name=None, predicted_next_date=in_days(30),
                )
            ],
            outflow=[plaid_stream(f"netflix-{suffix}", account_id=account_id, amount=15.49, predicted_next_date=in_days(3))],
        ),
    )
    cipher = TokenCipher.from_base64(base64.b64encode(os.urandom(32)).decode())
    app = create_app()
    app.dependency_overrides[get_database] = lambda: database
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_plaid] = lambda: plaid
    app.dependency_overrides[get_cipher] = lambda: cipher
    app.dependency_overrides[get_settings] = lambda: unlocked_settings
    return TestClient(app), plaid


def link_first_platypus(client: TestClient):
    return client.post(
        "/api/bank-links",
        json={"public_token": "public-sandbox-1", "institution_id": "ins_109508", "institution_name": "First Platypus Bank"},
    )


async def test_when_bank_links_are_locked_then_refresh_still_syncs_the_banks_already_linked(api):
    client, plaid = api
    link_first_platypus(client)
    account_id = (await plaid.get_balances("access-for-public-sandbox-1"))[0]["account_id"]
    plaid.queue_sync_page(
        SyncPage(
            added=[plaid_transaction("t-after-copy", account_id=account_id, amount=4.2, date="2026-12-01")],
            modified=[], removed_ids=[], accounts=[], next_cursor="c2", has_more=False,
            update_status="HISTORICAL_UPDATE_COMPLETE",
        )
    )
    client.app.dependency_overrides[get_settings] = lambda: locked_settings

    response = client.post("/api/bank-links/sync")

    assert response.status_code == 200
    assert response.json()["upserted"] == 1
    assert plaid.sync_cursors[-1] == "c1"


async def test_when_a_link_token_is_asked_for_then_one_comes_back(api):
    client, _ = api

    response = client.post("/api/link-token")

    assert response.status_code == 200
    assert response.json()["link_token"].startswith("link-sandbox-for-")


async def test_when_a_bank_is_linked_then_it_answers_201_with_what_was_synced(api):
    client, _ = api

    response = link_first_platypus(client)

    assert response.status_code == 201
    body = response.json()
    assert body["bank_link"]["institution_name"] == "First Platypus Bank"
    assert body["sync"] == {"accounts": 2, "upserted": 2, "removed": 0}


async def test_when_accounts_are_listed_then_balances_are_exact_strings_and_debt_is_negative(api):
    client, _ = api
    link_first_platypus(client)

    accounts = client.get("/api/ledger").json()["accounts"]

    balances = {account["type"]: account["current_balance"] for account in accounts}
    assert balances == {"depository": "110.00", "credit": "-410.00"}


async def test_when_transactions_are_listed_then_they_are_newest_first_with_signed_amounts(api):
    client, _ = api
    link_first_platypus(client)

    transactions = client.get("/api/ledger").json()["transactions"]

    assert [(t["date"], t["name"], t["amount"]) for t in transactions] == [
        ("2026-11-30", "Uber 063015 SF**POOL**", "-12.50"),
        ("2026-11-29", "Payroll", "2500.00"),
    ]


async def test_when_the_ledger_is_loaded_then_it_has_the_bank_its_accounts_and_transactions(api):
    client, _ = api
    link_first_platypus(client)

    loaded = client.get("/api/ledger").json()

    assert [b["institution_name"] for b in loaded["bank_links"]] == ["First Platypus Bank"]
    assert loaded["bank_links"][0]["last_synced_at"] is not None
    assert (len(loaded["accounts"]), len(loaded["transactions"])) == (2, 2)


async def test_when_balances_were_asked_of_the_bank_live_then_accounts_say_when(api):
    client, _ = api
    link_first_platypus(client)

    accounts = client.get("/api/ledger").json()["accounts"]

    assert all(account["balance_as_of"] is not None for account in accounts)


async def test_when_bills_are_listed_then_each_has_its_minimum_due_date_and_rate_as_exact_strings(api):
    client, _ = api
    link_first_platypus(client)

    [bill] = client.get("/api/liabilities").json()["liabilities"]

    assert bill["kind"] == "credit" and bill["institution_name"] == "First Platypus Bank"
    assert (bill["minimum_payment"], bill["last_statement_balance"]) == ("35.00", "640.50")
    assert (bill["next_payment_due_date"], bill["interest_rate_percent"], bill["is_overdue"]) == ("2026-12-04", "29.99", False)
    assert bill["account_id"] and bill["account_name"] == "Plaid Checking" and bill["mask"] == "0000"


async def test_when_recurring_money_is_listed_then_it_has_each_stream_and_the_monthly_totals(api):
    client, _ = api
    link_first_platypus(client)

    recurring = client.get("/api/recurring").json()

    assert [
        (s["direction"], s["description"], s["average_amount"], s["monthly_amount"], s["is_transfer"]) for s in recurring["streams"]
    ] == [
        ("inflow", "PAYROLL", "2500.00", "5416.67", False),
        ("outflow", "NETFLIX.COM", "-15.49", "-15.49", False),
    ]
    assert (recurring["monthly_in"], recurring["monthly_out"]) == ("5416.67", "-15.49")


async def test_when_the_dashboard_is_loaded_then_it_has_net_worth_and_its_buckets(api):
    client, _ = api
    link_first_platypus(client)

    dashboard = client.get("/api/dashboard").json()

    assert {key: dashboard[key] for key in ("net_worth", "cash", "investments", "credit_owed", "loans_owed")} == {
        "net_worth": "-300.00",
        "cash": "110.00",
        "investments": "0.00",
        "credit_owed": "-410.00",
        "loans_owed": "0.00",
    }
    assert dashboard["as_of"] is not None


async def test_when_cash_flow_is_loaded_then_it_has_six_months_of_money_in_and_out(api):
    client, _ = api
    link_first_platypus(client)

    months = client.get("/api/cash-flow", params={"today": "2026-12-03"}).json()["months"]

    assert [m["month"] for m in months] == ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    assert months[4] == {"month": "2026-11", "money_in": "2500.00", "money_out": "-12.50"}


async def test_when_spending_is_loaded_then_it_has_the_months_total_and_categories(api):
    client, _ = api
    link_first_platypus(client)

    spending = client.get("/api/spending", params={"today": "2026-11-30"}).json()

    assert spending == {
        "month": "2026-11",
        "total": "-12.50",
        "categories": [{"category": "TRANSPORTATION", "amount": "-12.50"}],
    }


async def test_when_the_calendar_is_loaded_then_each_day_has_what_is_due(api):
    client, _ = api
    link_first_platypus(client)

    days = client.get("/api/calendar", params={"month": "2026-11", "today": "2026-12-04"}).json()["days"]

    assert {"date": "2026-11-30", "spent": "-12.50", "items": []} in days


async def test_when_net_worth_history_is_loaded_then_it_has_a_point_a_day_and_the_change(api):
    client, _ = api
    link_first_platypus(client)

    history = client.get("/api/net-worth/history", params={"range": "1W", "today": "2026-12-04"}).json()

    assert history["range"] == "1W"
    assert [p["date"] for p in history["points"]][::7] == ["2026-11-27", "2026-12-04"]
    assert history["points"][-1] == {"date": "2026-12-04", "net_worth": "-300.00", "estimated": False}
    assert history["points"][0]["estimated"] is True
    first = history["points"][0]["net_worth"]
    assert history["change"] == f"{Decimal('-300.00') - Decimal(first):.2f}"


@pytest.mark.parametrize("range_name", ["2W", "all", ""])
async def test_when_the_history_range_is_not_one_of_the_buttons_then_it_answers_422(api, range_name):
    client, _ = api

    assert client.get("/api/net-worth/history", params={"range": range_name}).status_code == 422


@pytest.mark.parametrize("month", ["december", "2026-13", "2026-1"])
async def test_when_the_calendar_month_is_not_a_month_then_it_answers_422(api, month):
    client, _ = api

    assert client.get("/api/calendar", params={"month": month}).status_code == 422


async def test_when_the_app_sends_a_date_that_is_not_a_date_then_cash_flow_answers_422(api):
    client, _ = api

    assert client.get("/api/cash-flow", params={"today": "tomorrow"}).status_code == 422


async def test_when_nothing_is_linked_then_there_are_no_bills_or_streams(api):
    client, _ = api

    assert client.get("/api/liabilities").json() == {"liabilities": []}
    assert client.get("/api/recurring").json() == {"streams": [], "monthly_in": "0.00", "monthly_out": "0.00"}
    assert client.get("/api/dashboard").json() == {
        "net_worth": "0.00",
        "cash": "0.00",
        "investments": "0.00",
        "credit_owed": "0.00",
        "loans_owed": "0.00",
        "as_of": None,
    }
    assert client.get("/api/spending").json()["categories"] == []
    assert client.get("/api/calendar", params={"month": "2026-12"}).json() == {"month": "2026-12", "days": []}
    history = client.get("/api/net-worth/history", params={"range": "1W", "today": "2026-12-04"}).json()
    assert {p["net_worth"] for p in history["points"]} == {"0.00"}
    assert (history["change"], history["change_percent"]) == ("0.00", None)


async def test_when_the_ledger_limit_is_out_of_range_then_it_answers_422(api):
    client, _ = api

    assert client.get("/api/ledger", params={"limit": 0}).status_code == 422
    assert client.get("/api/ledger", params={"limit": 501}).status_code == 422


async def test_when_the_link_request_is_missing_the_institution_then_it_answers_422(api):
    client, _ = api

    response = client.post("/api/bank-links", json={"public_token": "public-sandbox-1"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    "exchange_error", [PlaidError("INVALID_PUBLIC_TOKEN", "provided public token is in an invalid format")]
)
async def test_when_plaid_rejects_the_public_token_then_it_answers_502_with_plaids_code(api):
    client, _ = api

    response = link_first_platypus(client)

    assert response.status_code == 502
    assert response.json()["plaid_error"] == "INVALID_PUBLIC_TOKEN"


async def test_when_a_bank_is_unlinked_then_it_answers_204_and_then_404(api):
    client, _ = api
    bank_link_id = link_first_platypus(client).json()["bank_link"]["id"]

    assert client.delete(f"/api/bank-links/{bank_link_id}").status_code == 204
    assert client.delete(f"/api/bank-links/{bank_link_id}").status_code == 404
    assert client.get("/api/ledger").json() == {"bank_links": [], "accounts": [], "transactions": []}
