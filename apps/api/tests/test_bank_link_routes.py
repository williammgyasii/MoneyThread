import base64
import os
import uuid

import pytest
from fastapi.testclient import TestClient

from moneythread.adapters.plaid_client import PlaidError, RecurringStreams, SyncPage
from moneythread.adapters.token_cipher import TokenCipher
from moneythread.app import create_app
from moneythread.routes.deps import get_cipher, get_current_user, get_database, get_plaid
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_credit_card, plaid_stream, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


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
            inflow=[plaid_stream(f"pay-{suffix}", account_id=account_id, amount=-2500, frequency="BIWEEKLY", description="PAYROLL", merchant_name=None)],
            outflow=[plaid_stream(f"netflix-{suffix}", account_id=account_id, amount=15.49)],
        ),
    )
    cipher = TokenCipher.from_base64(base64.b64encode(os.urandom(32)).decode())
    app = create_app()
    app.dependency_overrides[get_database] = lambda: database
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_plaid] = lambda: plaid
    app.dependency_overrides[get_cipher] = lambda: cipher
    return TestClient(app), plaid


def link_first_platypus(client: TestClient):
    return client.post(
        "/api/bank-links",
        json={"public_token": "public-sandbox-1", "institution_id": "ins_109508", "institution_name": "First Platypus Bank"},
    )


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


async def test_when_nothing_is_linked_then_there_are_no_bills_or_streams(api):
    client, _ = api

    assert client.get("/api/liabilities").json() == {"liabilities": []}
    assert client.get("/api/recurring").json() == {"streams": [], "monthly_in": "0.00", "monthly_out": "0.00"}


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
