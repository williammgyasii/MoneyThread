import base64
import datetime as dt
from decimal import Decimal
import os
import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread.app import create_app
from moneythread.banks.models import InstitutionBranding
from moneythread.banks.plaid_client import PlaidError, RecurringStreams, SyncPage
from moneythread.deps import get_cipher, get_current_user, get_database, get_plaid, get_settings
from moneythread.platform.token_cipher import TokenCipher
from tests.builders import settings as settings_with_lock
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
def institution():
    return None


@pytest.fixture
async def api(database, new_user, exchange_error, institution):
    user = await new_user()
    suffix = uuid.uuid4().hex[:8]
    account_id = f"acct-{suffix}"
    accounts = [plaid_account(account_id), plaid_account(f"{account_id}-cc", type="credit", subtype="credit card", current=410, available=None)]
    plaid = FakePlaid(
        item_id=f"item-{suffix}",
        exchange_error=exchange_error,
        institution=institution,
        sync_pages=[
            SyncPage(
                added=[
                    plaid_transaction(f"t1-{suffix}", account_id=account_id, amount=12.5, date="2026-11-30"),
                    plaid_transaction(
                        f"t2-{suffix}", account_id=account_id, amount=-2500, name="Payroll", date="2026-11-29",
                        personal_finance_category={"primary": "INCOME", "detailed": "INCOME_WAGES", "confidence_level": "VERY_HIGH"},
                    ),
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
            outflow=[
                plaid_stream(f"netflix-{suffix}", account_id=account_id, amount=15.49, predicted_next_date=in_days(3), transaction_ids=[f"t1-{suffix}"])
            ],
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


def category_id(client: TestClient, name: str) -> str:
    return category_named(client, name)["id"]


def category_named(client: TestClient, name: str) -> dict:
    for kind in client.get("/api/categories").json()["types"]:
        for category in kind["categories"]:
            if category["name"] == name:
                return {**category, "type": kind["type"]}
    raise AssertionError(f"no category named {name}")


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


async def test_when_a_bank_needs_its_login_again_then_refresh_answers_200_naming_it_and_the_ledger_says_so(api):
    client, plaid = api
    bank_link_id = link_first_platypus(client).json()["bank_link"]["id"]
    plaid.queue_sync_page(PlaidError("ITEM_LOGIN_REQUIRED", "the login details of this item have changed"))

    response = client.post("/api/bank-links/sync")

    assert response.status_code == 200
    assert response.json()["not_synced"] == [{"bank_link_id": bank_link_id, "institution_name": "First Platypus Bank", "needs_login": True}]
    assert [bank["needs_login"] for bank in client.get("/api/ledger").json()["bank_links"]] == [True]


async def test_when_every_bank_syncs_then_refresh_names_none(api):
    client, plaid = api
    link_first_platypus(client)
    plaid.queue_sync_page(
        SyncPage(added=[], modified=[], removed_ids=[], accounts=[], next_cursor="c2", has_more=False, update_status="HISTORICAL_UPDATE_COMPLETE")
    )

    response = client.post("/api/bank-links/sync")

    assert (response.status_code, response.json()["not_synced"]) == (200, [])
    assert [bank["needs_login"] for bank in client.get("/api/ledger").json()["bank_links"]] == [False]


async def test_when_he_reconnects_a_bank_then_an_update_mode_link_token_comes_back(api):
    client, _ = api
    bank_link_id = link_first_platypus(client).json()["bank_link"]["id"]

    response = client.post(f"/api/bank-links/{bank_link_id}/reconnect-token")

    assert (response.status_code, response.json()) == (200, {"link_token": "link-update-for-access-for-public-sandbox-1"})


async def test_when_he_reconnects_a_bank_that_is_not_his_then_it_is_not_found(api):
    client, _ = api

    response = client.post(f"/api/bank-links/{uuid.uuid4()}/reconnect-token")

    assert response.status_code == 404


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

    transactions = client.get("/api/transactions").json()["transactions"]

    assert [(t["date"], t["name"], t["amount"]) for t in transactions] == [
        ("2026-11-30", "Uber 063015 SF**POOL**", "-12.50"),
        ("2026-11-29", "Payroll", "2500.00"),
    ]


async def test_when_the_ledger_is_loaded_then_it_has_the_bank_and_its_accounts_but_no_transactions(api):
    client, _ = api
    link_first_platypus(client)

    loaded = client.get("/api/ledger").json()

    assert [b["institution_name"] for b in loaded["bank_links"]] == ["First Platypus Bank"]
    assert loaded["bank_links"][0]["last_synced_at"] is not None
    assert "plaid_checked_at" in loaded["bank_links"][0]
    assert (len(loaded["accounts"]), "transactions" in loaded) == (2, False)


PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n-logo").decode()


@pytest.mark.parametrize("institution", [InstitutionBranding(logo=PNG, primary_color="#1f8ad1", url="https://firstplatypus.com")])
async def test_when_a_banks_logo_is_known_then_the_ledger_says_where_it_is_with_its_colour_and_it_comes_back_as_a_png(api):
    client, _ = api
    link_first_platypus(client)

    [bank] = client.get("/api/ledger").json()["bank_links"]
    logo = client.get(bank["logo_url"])

    assert bank["logo_url"] == f"/api/bank-links/{bank['id']}/logo" and bank["primary_color"] == "#1f8ad1"
    assert (logo.status_code, logo.headers["content-type"], logo.content) == (200, "image/png", b"\x89PNG\r\n\x1a\n-logo")
    assert "max-age" in logo.headers["cache-control"]


async def test_when_a_bank_has_no_logo_then_the_ledger_says_none_and_asking_for_it_finds_nothing(api):
    client, _ = api
    link_first_platypus(client)

    [bank] = client.get("/api/ledger").json()["bank_links"]

    assert (bank["logo_url"], bank["primary_color"]) == (None, None)
    assert client.get(f"/api/bank-links/{bank['id']}/logo").status_code == 404


@pytest.mark.parametrize("institution", [InstitutionBranding(logo=PNG, primary_color="#1f8ad1", url=None)])
async def test_when_someone_else_asks_for_a_banks_logo_then_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    [bank] = client.get("/api/ledger").json()["bank_links"]
    stranger = await new_user()

    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.get(f"/api/bank-links/{bank['id']}/logo").status_code == 404


async def test_when_balances_were_asked_of_the_bank_live_then_accounts_say_when(api):
    client, _ = api
    link_first_platypus(client)

    accounts = client.get("/api/ledger").json()["accounts"]

    assert all(account["balance_as_of"] is not None for account in accounts)


async def test_when_he_presses_refresh_then_each_bank_is_asked_for_its_live_balance(api):
    client, plaid = api
    link_first_platypus(client)
    before = plaid.balance_calls

    sync_again(client, plaid)

    assert plaid.balance_calls == before + 1
    assert all(account["balance_as_of"] is not None for account in client.get("/api/ledger").json()["accounts"])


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
        (s["direction"], s["description"], s["average_amount"], s["monthly_amount"], s["ask"]) for s in recurring["streams"]
    ] == [
        ("inflow", "PAYROLL", "2500.00", "5416.67", False),
        ("outflow", "NETFLIX.COM", "-15.49", "-15.49", False),
    ]
    assert recurring["hidden"] == []
    assert (recurring["monthly_in"], recurring["monthly_out"]) == ("5416.67", "-15.49")


def with_a_new_stream(plaid) -> None:
    """Plaid has just spotted Royal Farms repeating, alongside the proven payroll and Netflix."""
    known = plaid._recurring
    spotted = plaid_stream(f"farms-{uuid.uuid4().hex[:8]}", account_id=known.outflow[0]["account_id"], amount=40, description="ROYAL FARMS",
                           merchant_name="Royal Farms", frequency="WEEKLY", status="EARLY_DETECTION")
    plaid._recurring = RecurringStreams(inflow=known.inflow, outflow=[*known.outflow, spotted])


def sync_again(client: TestClient, plaid) -> None:
    """A later sync, which replaces every stream row with Plaid's fresh copy."""
    plaid.queue_sync_page(
        SyncPage(added=[], modified=[], removed_ids=[], accounts=[], next_cursor="c2", has_more=False, update_status="HISTORICAL_UPDATE_COMPLETE")
    )
    assert client.post("/api/bank-links/sync").status_code == 200


def stream_named(client: TestClient, name: str) -> dict | None:
    return next((s for s in client.get("/api/recurring").json()["streams"] if s["merchant_name"] == name), None)


def listed_stream(client: TestClient, name: str) -> dict:
    """The stream by that name, which the test needs to be on the list."""
    stream = stream_named(client, name)
    assert stream is not None, f"{name} is not on the recurring list"
    return stream


async def test_when_plaid_has_only_just_spotted_a_stream_then_it_is_asked_about_and_a_proven_one_is_not(api):
    client, plaid = api
    with_a_new_stream(plaid)
    link_first_platypus(client)

    streams = {s["description"]: s["ask"] for s in client.get("/api/recurring").json()["streams"]}

    assert streams == {"PAYROLL": False, "NETFLIX.COM": False, "ROYAL FARMS": True}


async def test_when_he_says_yes_then_it_is_not_asked_again_even_after_the_next_sync(api):
    client, plaid = api
    with_a_new_stream(plaid)
    link_first_platypus(client)
    farms = listed_stream(client, "Royal Farms")

    assert client.put(f"/api/recurring/{farms['id']}/answer", json={"recurring": True}).status_code == 204
    sync_again(client, plaid)

    again = stream_named(client, "Royal Farms")
    assert again is not None and again["ask"] is False


async def test_when_he_says_no_then_it_leaves_the_list_and_the_monthly_totals(api):
    client, plaid = api
    with_a_new_stream(plaid)
    link_first_platypus(client)
    farms = listed_stream(client, "Royal Farms")

    client.put(f"/api/recurring/{farms['id']}/answer", json={"recurring": False})
    sync_again(client, plaid)

    recurring = client.get("/api/recurring").json()
    assert stream_named(client, "Royal Farms") is None
    assert recurring["monthly_out"] == "-15.49"
    assert [s["merchant_name"] for s in recurring["hidden"]] == ["Royal Farms"]


async def test_when_he_shows_a_hidden_stream_again_then_it_is_back_on_the_list_and_not_asked_about(api):
    client, plaid = api
    with_a_new_stream(plaid)
    link_first_platypus(client)
    farms = listed_stream(client, "Royal Farms")
    client.put(f"/api/recurring/{farms['id']}/answer", json={"recurring": False})

    client.put(f"/api/recurring/{farms['id']}/answer", json={"recurring": True})

    again = stream_named(client, "Royal Farms")
    assert again is not None and again["ask"] is False
    assert client.get("/api/recurring").json()["hidden"] == []


async def test_when_he_asks_for_a_streams_payments_then_only_the_rows_plaid_counted_in_it_come_back(api):
    client, _ = api
    link_first_platypus(client)
    netflix = stream_named(client, "Netflix")
    assert netflix is not None

    rows = client.get("/api/transactions", params={"stream": netflix["id"]}).json()["transactions"]

    assert [row["amount"] for row in rows] == ["-12.50"]


async def test_when_a_stream_isnt_his_then_asking_for_its_payments_finds_none(api, new_user):
    client, _ = api
    link_first_platypus(client)
    netflix = stream_named(client, "Netflix")
    assert netflix is not None
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.get("/api/transactions", params={"stream": netflix["id"]}).json()["transactions"] == []


async def test_when_he_says_netflix_is_cancelled_then_it_is_hidden_as_cancelled_until_he_shows_it_again(api):
    client, _ = api
    link_first_platypus(client)
    netflix = stream_named(client, "Netflix")
    assert netflix is not None

    client.put(f"/api/recurring/{netflix['id']}/answer", json={"recurring": False, "cancelled": True})

    [hidden] = client.get("/api/recurring").json()["hidden"]
    assert (hidden["merchant_name"], hidden["cancelled"]) == ("Netflix", True)
    client.put(f"/api/recurring/{netflix['id']}/answer", json={"recurring": True})
    shown = stream_named(client, "Netflix")
    assert shown is not None and shown["cancelled"] is False


async def test_when_plaid_calls_a_subscription_a_transfer_and_he_files_it_as_spending_then_it_is_recurring(api):
    client, plaid = api
    known = plaid._recurring
    babypips = plaid_stream(f"pips-{uuid.uuid4().hex[:8]}", account_id=known.outflow[0]["account_id"], amount=9.99, description="BABYPIPS",
                            merchant_name="Babypips", personal_finance_category={"primary": "TRANSFER_OUT", "detailed": "TRANSFER_OUT_ACCOUNT_TRANSFER"})
    plaid._recurring = RecurringStreams(inflow=known.inflow, outflow=[*known.outflow, babypips])
    link_first_platypus(client)
    assert stream_named(client, "Babypips") is None

    client.post("/api/category-rules", json={"field": "merchant", "match": "is", "value": "babypips", "category_id": category_id(client, "Entertainment")})

    assert stream_named(client, "Babypips") is not None


async def test_when_a_stream_is_listed_then_it_is_in_the_category_its_rows_would_be_filed_in_rules_first(api):
    client, _ = api
    link_first_platypus(client)
    assert listed_stream(client, "Netflix")["category_id"] == category_id(client, "Entertainment")

    client.post("/api/category-rules", json={"field": "merchant", "match": "is", "value": "netflix", "category_id": category_id(client, "Church")})

    assert listed_stream(client, "Netflix")["category_id"] == category_id(client, "Church")


async def test_when_the_stream_is_not_his_then_the_answer_is_refused(api):
    client, _ = api
    link_first_platypus(client)

    assert client.put(f"/api/recurring/{uuid.uuid4()}/answer", json={"recurring": False}).status_code == 404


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
        "categories": [{"id": category_named(client, "Transport")["id"], "amount": "-12.50"}],
    }


async def test_when_the_calendar_is_loaded_then_each_day_has_what_was_spent_and_the_payments_made(api):
    client, _ = api
    link_first_platypus(client)

    days = client.get("/api/calendar", params={"month": "2026-11", "today": "2026-12-04"}).json()["days"]

    [day] = [day for day in days if day["date"] == "2026-11-30"]
    uber = next(row for row in client.get("/api/transactions").json()["transactions"] if row["amount"] == "-12.50")
    assert (day["spent"], [(i["name"], i["amount"], i["state"], i["transaction_id"]) for i in day["items"]]) == (
        "-12.50", [("Netflix", "-12.50", "paid", uber["id"])],
    )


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


async def test_when_transactions_are_paged_then_each_page_says_where_it_came_from_and_where_to_go_next(api):
    client, _ = api
    link_first_platypus(client)

    first = client.get("/api/transactions", params={"page_size": 1}).json()
    second = client.get("/api/transactions", params={"page_size": 1, "cursor": first["next_cursor"]}).json()

    assert first["total"] == 2 and isinstance(first["next_cursor"], str)
    (row,) = first["transactions"]
    assert {key: row[key] for key in row if key not in ("id", "account", "bank", "first_seen_at", "category")} == {
        "date": "2026-11-30",
        "authorized_date": None,
        "name": "Uber 063015 SF**POOL**",
        "merchant_name": "Uber",
        "shown_name": "Uber",
        "amount": "-12.50",
        "iso_currency_code": "USD",
        "plaid_category": "TRANSPORTATION",
        "plaid_category_detailed": "TRANSPORTATION_TAXIS_AND_RIDE_SHARES",
        "category_set_by": "plaid",
        "rule_clash": [],
        "note": None,
        "deleted": False,
        "pending": False,
        "logo_url": None,
        "payment_channel": None,
        "balance_after": "110.00",
        "time": None,
        "counterpart": None,
    }
    assert {key: value for key, value in row["category"].items() if key != "id"} == {
        "name": "Transport",
        "type": "expense",
        "color": row["category"]["color"],
        "icon": "car",
    }
    assert dt.datetime.fromisoformat(row["first_seen_at"]).tzinfo is not None
    assert set(row["account"]) == {"id", "name", "mask"}
    assert {key: row["bank"][key] for key in ("name", "logo_url", "primary_color")} == {
        "name": "First Platypus Bank",
        "logo_url": None,
        "primary_color": None,
    }
    assert [r["name"] for r in second["transactions"]] == ["Payroll"] and second["next_cursor"] is None


async def test_when_transactions_are_sorted_and_searched_then_the_answer_follows(api):
    client, _ = api
    link_first_platypus(client)

    by_amount = client.get("/api/transactions", params={"sort": "amount", "dir": "asc"}).json()
    searched = client.get("/api/transactions", params={"q": "PAYROLL"}).json()

    assert [r["name"] for r in by_amount["transactions"]] == ["Uber 063015 SF**POOL**", "Payroll"]
    assert [r["name"] for r in searched["transactions"]] == ["Payroll"] and searched["total"] == 1


@pytest.mark.parametrize(
    "params",
    [
        {"sort": "account_id"},
        {"dir": "sideways"},
        {"page_size": 0},
        {"page_size": 201},
        {"cursor": "not-a-cursor"},
        {"direction": "sideways"},
        {"pending": "maybe"},
        {"month": "2026-13"},
        {"month": "Nov"},
        {"account": "not-an-id"},
        {"category": "TRANSPORTATION"},
        {"transfers": "show-twice"},
    ],
)
async def test_when_the_transactions_ask_is_not_one_we_answer_then_it_is_422(api, params):
    client, _ = api

    assert client.get("/api/transactions", params=params).status_code == 422


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"direction": "in"}, ["Payroll"]),
        ({"direction": "out"}, ["Uber 063015 SF**POOL**"]),
        ({"pending": "false"}, ["Uber 063015 SF**POOL**", "Payroll"]),
        ({"month": "2026-12"}, []),
        ({"month": ["2026-10", "2026-11"]}, ["Uber 063015 SF**POOL**", "Payroll"]),
        ({"transfers": "hide"}, ["Uber 063015 SF**POOL**", "Payroll"]),
    ],
)
async def test_when_filters_are_sent_then_only_matching_rows_come_back(api, params, expected):
    client, _ = api
    link_first_platypus(client)

    answered = client.get("/api/transactions", params=params).json()

    assert [r["name"] for r in answered["transactions"]] == expected and answered["total"] == len(expected)


async def test_when_filtered_to_an_account_then_its_rows_come_back(api):
    client, _ = api
    link_first_platypus(client)
    [first, *_] = client.get("/api/transactions").json()["transactions"]

    answered = client.get("/api/transactions", params={"account": [first["account"]["id"]]}).json()

    assert {r["account"]["id"] for r in answered["transactions"]} == {first["account"]["id"]}


async def test_when_the_filter_choices_are_asked_for_then_they_list_the_accounts_and_categories_by_count(api):
    client, _ = api
    link_first_platypus(client)

    facets = client.get("/api/transactions/facets").json()

    assert {a["name"] for a in facets["accounts"]} >= {"Plaid Checking"}
    assert set(facets["accounts"][0]) == {"id", "name", "mask", "bank"}
    transport, paycheck = category_id(client, "Transport"), category_id(client, "Paycheck")
    assert sorted(facets["categories"], key=lambda c: c["id"]) == sorted(
        [{"id": transport, "count": 1}, {"id": paycheck, "count": 1}], key=lambda c: c["id"]
    )


async def test_when_the_filter_choices_are_asked_for_months_then_the_counts_are_only_theirs(api):
    client, _ = api
    link_first_platypus(client)

    november = client.get("/api/transactions/facets", params={"month": "2026-11"}).json()
    october = client.get("/api/transactions/facets", params={"month": "2026-10"}).json()

    assert sum(c["count"] for c in november["categories"]) == 2
    assert october["categories"] == [] and october["accounts"] == november["accounts"]
    assert client.get("/api/transactions/facets", params={"month": "2026-13"}).status_code == 422


async def test_when_one_transaction_is_asked_for_then_it_has_its_row_and_its_details(api):
    client, _ = api
    link_first_platypus(client)
    [row, *_] = client.get("/api/transactions").json()["transactions"]

    detail = client.get(f"/api/transactions/{row['id']}").json()

    assert {key: detail[key] for key in row if key != "account"} == {key: row[key] for key in row if key != "account"}
    assert row["account"].items() <= detail["account"].items()
    assert {"balance_before", "datetime", "authorized_datetime", "website", "original_description", "category_confidence",
            "location", "payment_meta", "counterparties", "changed_at"} <= set(detail)
    assert (detail["account"]["type"], detail["account"]["subtype"]) == ("depository", "checking")
    assert detail["balance_before"] == "122.50"


async def test_when_a_transaction_is_not_the_readers_then_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    [row, *_] = client.get("/api/transactions").json()["transactions"]
    stranger = await new_user()

    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.get(f"/api/transactions/{row['id']}").status_code == 404
    assert client.get("/api/transactions/00000000-0000-0000-0000-000000000000").status_code == 404


async def test_when_a_cursor_from_another_sort_is_sent_then_it_is_422(api):
    client, _ = api
    link_first_platypus(client)
    by_amount = client.get("/api/transactions", params={"sort": "amount", "page_size": 1}).json()

    response = client.get("/api/transactions", params={"sort": "date", "cursor": by_amount["next_cursor"]})

    assert response.status_code == 422


async def test_when_nothing_is_linked_then_there_are_no_bills_or_streams(api):
    client, _ = api

    assert client.get("/api/liabilities").json() == {"liabilities": []}
    assert client.get("/api/recurring").json() == {"streams": [], "hidden": [], "monthly_in": "0.00", "monthly_out": "0.00"}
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
    assert client.get("/api/ledger").json() == {"bank_links": [], "accounts": []}


async def test_when_a_new_reader_asks_for_their_categories_then_the_short_list_comes_back_by_type(api):
    client, _ = api

    answered = client.get("/api/categories").json()

    assert [kind["type"] for kind in answered["types"]] == ["income", "expense", "transfer"]
    assert [c["name"] for c in answered["types"][0]["categories"]] == ["Paycheck", "Other income"]
    assert [c["name"] for c in answered["types"][2]["categories"]] == ["Between my accounts", "Credit card payments"]
    assert len(answered["types"][1]["categories"]) == 16
    assert set(answered["types"][1]["categories"][0]) == {"id", "name", "color", "icon", "archived"}


async def test_when_filtered_to_categories_then_only_their_rows_come_back(api):
    client, _ = api
    link_first_platypus(client)
    transport, paycheck, eating_out = (category_id(client, name) for name in ("Transport", "Paycheck", "Eating out"))

    both = client.get("/api/transactions", params={"category": [transport, paycheck]}).json()
    none = client.get("/api/transactions", params={"category": eating_out}).json()

    assert [r["name"] for r in both["transactions"]] == ["Uber 063015 SF**POOL**", "Payroll"]
    assert none["transactions"] == [] and none["total"] == 0


async def test_when_a_row_is_picked_into_a_transfer_category_then_hiding_own_transfers_hides_it(api):
    client, _ = api
    link_first_platypus(client)
    [uber, _payroll] = client.get("/api/transactions").json()["transactions"]

    picked = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": category_id(client, "Between my accounts")})
    hidden = client.get("/api/transactions", params={"transfers": "hide"}).json()

    assert picked.status_code == 200
    assert (picked.json()["category"]["name"], picked.json()["category_set_by"]) == ("Between my accounts", "you")
    assert [r["name"] for r in hidden["transactions"]] == ["Payroll"]


async def test_when_a_pick_is_handed_back_then_the_row_is_filed_by_plaid_again(api):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    client.patch(f"/api/transactions/{uber['id']}", json={"category_id": category_id(client, "Between my accounts")})

    handed_back = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": None})

    assert handed_back.status_code == 200
    assert (handed_back.json()["category"]["name"], handed_back.json()["category_set_by"]) == ("Transport", "plaid")


async def test_when_a_row_is_another_readers_then_picking_for_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    answered = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": category_id(client, "Between my accounts")})

    assert answered.status_code == 404


async def test_when_a_category_is_another_readers_then_picking_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    owner = client.app.dependency_overrides[get_current_user]  # type: ignore[attr-defined]
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]
    strangers_transfers = category_id(client, "Between my accounts")
    client.app.dependency_overrides[get_current_user] = owner  # type: ignore[attr-defined]

    answered = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": strangers_transfers})

    assert answered.status_code == 404
    assert client.get(f"/api/transactions/{uber['id']}").json()["category_set_by"] == "plaid"


def names_of(client: TestClient, type: str) -> list[str]:
    return [c["name"] for kind in client.get("/api/categories").json()["types"] if kind["type"] == type for c in kind["categories"]]


async def test_when_a_category_is_added_then_it_comes_last_in_its_type(api):
    client, _ = api

    added = client.post("/api/categories", json={"type": "income", "name": "Second job"})

    assert added.status_code == 201
    assert names_of(client, "income") == ["Paycheck", "Other income", "Second job"]
    assert {key: category_named(client, "Second job")[key] for key in ("color", "icon")} == {"color": "#a8a29e", "icon": "circle"}


async def test_when_a_name_is_already_used_then_it_is_409(api):
    client, _ = api

    same_type = client.post("/api/categories", json={"type": "expense", "name": "transport "})
    other_type = client.post("/api/categories", json={"type": "income", "name": "Transport"})
    renamed = client.patch(f"/api/categories/{category_id(client, 'Travel')}", json={"name": "Groceries"})

    assert (same_type.status_code, other_type.status_code, renamed.status_code) == (409, 409, 409)


async def test_when_a_category_is_renamed_recoloured_and_put_first_then_the_list_follows(api):
    client, _ = api
    travel = category_id(client, "Travel")

    changed = client.patch(f"/api/categories/{travel}", json={"name": "Trips", "color": "#123456", "icon": "plane", "position": 0})

    assert changed.status_code == 200
    assert names_of(client, "expense")[:2] == ["Trips", "Rent"]
    assert category_named(client, "Trips")["color"] == "#123456"


async def test_when_a_category_moves_to_another_type_then_it_comes_last_there(api):
    client, _ = api

    moved = client.patch(f"/api/categories/{category_id(client, 'Debt payments')}", json={"type": "transfer"})

    assert moved.status_code == 200
    assert names_of(client, "transfer") == ["Between my accounts", "Credit card payments", "Debt payments"]
    assert "Debt payments" not in names_of(client, "expense")


async def test_when_a_category_is_archived_then_its_rows_keep_it_but_it_cannot_be_picked(api):
    client, _ = api
    link_first_platypus(client)
    transport = category_id(client, "Transport")
    [uber, *_] = client.get("/api/transactions").json()["transactions"]

    archived = client.patch(f"/api/categories/{transport}", json={"archived": True})
    picked = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": transport})

    assert archived.status_code == 200
    assert category_named(client, "Transport")["archived"] is True
    assert client.get(f"/api/transactions/{uber['id']}").json()["category"]["id"] == transport
    assert picked.status_code == 422
    assert client.patch(f"/api/categories/{transport}", json={"archived": False}).status_code == 200


async def test_when_a_row_handed_back_to_plaid_points_at_an_archived_category_then_it_goes_to_other(api):
    client, _ = api
    link_first_platypus(client)
    transport = category_id(client, "Transport")
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    client.patch(f"/api/transactions/{uber['id']}", json={"category_id": category_id(client, "Between my accounts")})
    client.patch(f"/api/categories/{transport}", json={"archived": True})

    handed_back = client.patch(f"/api/transactions/{uber['id']}", json={"category_id": None})

    assert (handed_back.json()["category"]["name"], handed_back.json()["category_set_by"]) == ("Other", "plaid")


async def test_when_other_is_archived_then_it_is_409_and_stays_open(api):
    client, _ = api

    answered = client.patch(f"/api/categories/{category_id(client, 'Other')}", json={"archived": True})

    assert answered.status_code == 409
    assert category_named(client, "Other")["archived"] is False


async def test_when_a_category_is_another_readers_then_changing_it_is_not_found(api, new_user):
    client, _ = api
    transport = category_id(client, "Transport")
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.patch(f"/api/categories/{transport}", json={"name": "Mine now"}).status_code == 404
    assert client.delete(f"/api/categories/{transport}").status_code == 404


@pytest.mark.parametrize(
    "body",
    [{"type": "savings", "name": "X"}, {"type": "expense", "name": "  "}, {"type": "expense", "name": "X", "color": "red"}],
)
async def test_when_a_category_is_not_one_we_take_then_it_is_422(api, body):
    client, _ = api

    assert client.post("/api/categories", json=body).status_code == 422


async def test_when_an_unused_category_is_deleted_then_it_is_gone(api):
    client, _ = api
    category = client.post("/api/categories", json={"type": "income", "name": "Second job"}).json()

    deleted = client.delete(f"/api/categories/{category['id']}")

    assert deleted.status_code == 204
    assert "Second job" not in names_of(client, "income")


async def test_when_a_category_is_in_use_then_it_cannot_be_deleted(api, new_user):
    client, _ = api
    link_first_platypus(client)
    picked = client.post("/api/categories", json={"type": "expense", "name": "Picked"}).json()
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    client.patch(f"/api/transactions/{uber['id']}", json={"category_id": picked["id"]})

    on_a_row = client.delete(f"/api/categories/{picked['id']}")
    plaid_codes = client.delete(f"/api/categories/{category_id(client, 'Groceries')}")
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]
    not_theirs = client.delete(f"/api/categories/{picked['id']}")

    assert (on_a_row.status_code, plaid_codes.status_code, not_theirs.status_code) == (409, 409, 404)


async def spent_in_november_and_december(client: TestClient, plaid) -> None:
    """Rows with Plaid's codes, on top of First Platypus's two: Plaid sends money out as positive. The row outside
    both months is a January one."""
    link_first_platypus(client)
    account_id = (await plaid.get_balances("access-for-public-sandbox-1"))[0]["account_id"]
    food = lambda detailed: {"primary": "FOOD_AND_DRINK", "detailed": detailed}  # noqa: E731
    rows = [
        ("t-groceries", 30, "2026-12-02", food("FOOD_AND_DRINK_GROCERIES"), False),
        ("t-lunch", 12, "2026-12-03", food("FOOD_AND_DRINK_RESTAURANT"), False),
        ("t-dinner", 8, "2026-11-25", food("FOOD_AND_DRINK_RESTAURANT"), False),
        ("t-pending", 99, "2026-12-04", food("FOOD_AND_DRINK_RESTAURANT"), True),
        ("t-january", 50, "2027-01-05", food("FOOD_AND_DRINK_RESTAURANT"), False),
        ("t-savings", 200, "2026-12-01", {"primary": "TRANSFER_OUT", "detailed": "TRANSFER_OUT_SAVINGS"}, False),
    ]
    plaid.queue_sync_page(
        SyncPage(
            added=[
                plaid_transaction(f"{row_id}-{account_id}", account_id=account_id, amount=amount, date=date, name=row_id, merchant_name=None,
                                  personal_finance_category=code, pending=pending)
                for row_id, amount, date, code, pending in rows
            ],
            modified=[], removed_ids=[], accounts=[], next_cursor="c2", has_more=False, update_status="HISTORICAL_UPDATE_COMPLETE",
        )
    )
    assert client.post("/api/bank-links/sync").status_code == 200


def totals_of(answer: dict, type: str) -> dict:
    return next(kind for kind in answer["types"] if kind["type"] == type)


async def test_when_home_and_categories_add_up_december_then_they_show_the_same_spending(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    home = client.get("/api/spending", params={"today": "2026-12-05"}).json()
    categories = client.get("/api/categories/totals", params={"month": "2026-12"}).json()

    expenses = totals_of(categories, "expense")
    assert home["total"] == expenses["total"] == "-42.00"
    assert home["categories"] == [{"id": c["id"], "amount": c["total"]} for c in expenses["categories"]]


async def test_when_totals_are_asked_for_two_months_then_each_category_sums_its_settled_rows_in_them_biggest_first(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    answer = client.get("/api/categories/totals", params={"month": ["2026-12", "2026-11"]})

    assert answer.status_code == 200
    expenses = totals_of(answer.json(), "expense")
    by_id = {c["id"]: c for c in expenses["categories"]}
    groceries, eating_out = category_id(client, "Groceries"), category_id(client, "Eating out")
    assert by_id[groceries] == {"id": groceries, "total": "-30.00", "count": 1}
    assert by_id[eating_out] == {"id": eating_out, "total": "-20.00", "count": 2}
    order = [c["id"] for c in expenses["categories"]]
    assert order.index(groceries) < order.index(eating_out)
    assert [abs(Decimal(c["total"])) for c in expenses["categories"]] == sorted((abs(Decimal(c["total"])) for c in expenses["categories"]), reverse=True)
    assert Decimal(expenses["total"]) == sum(Decimal(c["total"]) for c in expenses["categories"])


def bar(month: str, total: str = "0.00", count: int = 0) -> dict:
    return {"month": month, "total": total, "count": count}


def week_bar(start: str, end: str, total: str = "0.00", count: int = 0) -> dict:
    return {"start": start, "end": end, "total": total, "count": count}


async def test_when_a_category_is_summed_up_for_december_then_its_figures_bars_merchants_and_change_come_from_settled_rows(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)
    eating_out = category_id(client, "Eating out")

    answer = client.get(f"/api/categories/{eating_out}/summary", params={"month": "2026-12", "today": "2026-12-05"})

    assert answer.status_code == 200
    assert answer.json() == {
        "total": "-12.00",
        "count": 1,
        "average": "-12.00",
        "months": [bar("2026-07"), bar("2026-08"), bar("2026-09"), bar("2026-10"), bar("2026-11", "-8.00", 1), bar("2026-12", "-12.00", 1)],
        "merchants": [{"name": "t-lunch", "total": "-12.00", "count": 1}],
        "weeks": [
            week_bar("2026-12-01", "2026-12-06", "-12.00", 1),
            week_bar("2026-12-07", "2026-12-13"),
            week_bar("2026-12-14", "2026-12-20"),
            week_bar("2026-12-21", "2026-12-27"),
            week_bar("2026-12-28", "2026-12-31"),
        ],
        "change": {"month": "2026-12", "amount": "-12.00", "previous_month": "2026-11", "previous_amount": "-8.00"},
    }


async def test_when_a_category_is_summed_up_over_every_month_then_all_its_settled_rows_count_and_the_bars_end_this_month(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)
    eating_out = category_id(client, "Eating out")

    summary = client.get(f"/api/categories/{eating_out}/summary", params={"today": "2026-12-05"}).json()

    assert (summary["total"], summary["count"], summary["average"]) == ("-70.00", 3, "-23.33")
    assert summary["months"][-1]["month"] == "2026-12"
    assert summary["change"]["month"] == "2026-12"


async def test_when_the_category_is_another_readers_or_none_then_its_summary_is_not_found(api, new_user):
    client, _ = api
    transport = category_id(client, "Transport")
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.get(f"/api/categories/{transport}/summary").status_code == 404
    assert client.get("/api/categories/00000000-0000-0000-0000-000000000000/summary").status_code == 404


@pytest.mark.parametrize("params", [{"month": "2026-13"}, {"month": "Dec"}])
async def test_when_a_summary_month_is_not_a_month_then_it_is_refused(api, params):
    client, _ = api

    assert client.get(f"/api/categories/{category_id(client, 'Transport')}/summary", params=params).status_code == 422


async def test_when_totals_are_asked_for_one_month_then_only_its_rows_count(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    expenses = totals_of(client.get("/api/categories/totals", params={"month": "2026-11"}).json(), "expense")

    eating_out = category_id(client, "Eating out")
    assert next(c for c in expenses["categories"] if c["id"] == eating_out) == {"id": eating_out, "total": "-8.00", "count": 1}
    assert category_id(client, "Groceries") not in [c["id"] for c in expenses["categories"]]


def budget_of(client: TestClient, month: str = "2026-12", today: str = "2026-12-10") -> dict:
    answer = client.get("/api/budget", params={"month": month, "today": today})
    assert answer.status_code == 200
    return answer.json()


def set_budget(client: TestClient, name: str, amount):
    return client.put(f"/api/categories/{category_id(client, name)}/budget", json={"amount": amount})


async def test_when_eating_out_gets_a_budget_then_the_month_reads_spent_of_it_and_whats_left(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    saved = set_budget(client, "Eating out", "300.00")

    assert saved.status_code == 200
    budget = budget_of(client)
    assert budget["month"] == "2026-12"
    [line] = budget["budgeted"]
    assert line["category"]["name"] == "Eating out"
    assert line["category"]["type"] == "expense"
    assert (line["amount"], line["actual"], line["left"], line["standing"]) == ("300.00", "12.00", "288.00", "on_track")
    assert budget["totals"]["expense"] == {"budgeted": "300.00", "actual": "12.00", "left": "288.00"}


async def test_when_a_category_has_no_budget_then_it_is_listed_with_its_spend(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    not_budgeted = {row["category"]["name"]: (row["actual"], row["suggested"]) for row in budget_of(client)["not_budgeted"]}

    assert not_budgeted["Groceries"] == ("30.00", "30.00")
    assert not_budgeted["Eating out"] == ("12.00", "12.00")
    assert not_budgeted["Health"] == ("0.00", None)
    assert "Between my accounts" not in not_budgeted


async def test_when_a_month_after_this_one_is_asked_for_then_it_is_refused(api):
    client, _ = api

    answer = client.get("/api/budget", params={"month": "2027-01", "today": "2026-12-31"})

    assert answer.status_code == 422


async def test_when_a_past_month_is_shown_then_nothing_is_suggested(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    november = budget_of(client, month="2026-11")

    assert {row["category"]["name"]: row["suggested"] for row in november["not_budgeted"]}["Eating out"] is None


async def test_when_a_budget_is_cleared_then_the_category_goes_back_to_not_budgeted(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)
    set_budget(client, "Eating out", "300.00")

    cleared = set_budget(client, "Eating out", None)

    assert cleared.status_code == 200
    budget = budget_of(client)
    assert budget["budgeted"] == []
    assert "Eating out" in [row["category"]["name"] for row in budget["not_budgeted"]]


async def test_when_a_budgeted_category_is_archived_then_it_leaves_the_page_and_comes_back_with_its_amount(api):
    client, _ = api
    set_budget(client, "Transport", "250.00")
    transport = category_id(client, "Transport")

    client.patch(f"/api/categories/{transport}", json={"archived": True})
    archived = budget_of(client)
    client.patch(f"/api/categories/{transport}", json={"archived": False})

    assert "Transport" not in [line["category"]["name"] for line in archived["budgeted"] + archived["not_budgeted"]]
    assert [line["amount"] for line in budget_of(client)["budgeted"]] == ["250.00"]


@pytest.mark.parametrize("amount", ["0", "-5", "abc", "1.234"])
async def test_when_a_budget_is_not_a_positive_amount_of_cents_then_it_is_refused(api, amount):
    client, _ = api

    assert set_budget(client, "Eating out", amount).status_code == 422
    assert budget_of(client)["budgeted"] == []


async def test_when_a_budget_is_set_on_a_transfer_category_then_it_is_refused(api):
    client, _ = api

    assert set_budget(client, "Between my accounts", "100.00").status_code == 422


async def test_when_the_category_is_another_readers_then_setting_its_budget_is_not_found(api, new_user):
    client, _ = api
    transport = category_id(client, "Transport")
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert client.put(f"/api/categories/{transport}/budget", json={"amount": "10.00"}).status_code == 404


async def test_when_no_month_is_given_then_every_settled_row_counts(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    expenses = totals_of(client.get("/api/categories/totals").json(), "expense")

    eating_out = category_id(client, "Eating out")
    assert next(c for c in expenses["categories"] if c["id"] == eating_out) == {"id": eating_out, "total": "-70.00", "count": 3}


async def test_when_money_moved_between_his_accounts_then_it_is_under_transfers_and_not_in_spending(api):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)

    answer = client.get("/api/categories/totals", params={"month": "2026-12"}).json()

    own = category_id(client, "Between my accounts")
    assert [kind["type"] for kind in answer["types"]] == ["income", "expense", "transfer"]
    assert totals_of(answer, "transfer")["categories"] == [{"id": own, "total": "-200.00", "count": 1}]
    assert own not in [c["id"] for c in totals_of(answer, "expense")["categories"]]


@pytest.mark.parametrize("month", ["2026-13", "Dec", "2026-1"])
async def test_when_a_month_is_not_year_dash_month_then_it_is_422(api, month):
    client, _ = api

    assert client.get("/api/categories/totals", params={"month": month}).status_code == 422


async def test_when_another_reader_asks_for_totals_then_they_see_none_of_his_rows(api, new_user):
    client, plaid = api
    await spent_in_november_and_december(client, plaid)
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    answer = client.get("/api/categories/totals").json()

    assert [(kind["type"], kind["total"], kind["categories"]) for kind in answer["types"]] == [
        ("income", "0.00", []), ("expense", "0.00", []), ("transfer", "0.00", []),
    ]


def rows_by_name(client: TestClient) -> dict[str, dict]:
    return {row["name"]: row for row in client.get("/api/transactions").json()["transactions"]}


async def test_when_a_rule_is_previewed_then_it_says_how_many_rows_will_move_and_moves_none(api):
    client, _ = api
    link_first_platypus(client)
    draft = {"field": "description", "match": "contains", "value": "uber", "category_id": category_id(client, "Groceries")}

    preview = client.post("/api/category-rules/preview", json=draft)

    assert (preview.status_code, preview.json()) == (200, {"moves": 1})
    assert rows_by_name(client)["Uber 063015 SF**POOL**"]["category"]["name"] == "Transport"
    assert client.get("/api/category-rules").json() == {"rules": []}


async def test_when_a_rule_is_saved_then_every_row_it_matches_moves_except_a_hand_pick(api):
    client, _ = api
    link_first_platypus(client)
    payroll = rows_by_name(client)["Payroll"]
    client.patch(f"/api/transactions/{payroll['id']}", json={"category_id": category_id(client, "Paycheck")})

    saved = client.post("/api/category-rules", json={"field": "merchant", "match": "is", "value": " UBER ", "category_id": category_id(client, "Groceries")})

    assert saved.status_code == 201
    assert saved.json()["moved"] == 1
    assert saved.json()["rule"] | {"id": None} == {
        "id": None, "field": "merchant", "match": "is", "value": "UBER", "category_id": category_id(client, "Groceries"), "clashes_with": [],
    }
    rows = rows_by_name(client)
    assert (rows["Uber 063015 SF**POOL**"]["category"]["name"], rows["Uber 063015 SF**POOL**"]["category_set_by"]) == ("Groceries", "rule")
    assert (rows["Payroll"]["category"]["name"], rows["Payroll"]["category_set_by"]) == ("Paycheck", "you")


async def test_when_a_rule_is_deleted_then_its_rows_go_back_to_plaid(api):
    client, _ = api
    link_first_platypus(client)
    rule = client.post("/api/category-rules", json={"field": "description", "match": "contains", "value": "uber", "category_id": category_id(client, "Groceries")}).json()["rule"]

    deleted = client.delete(f"/api/category-rules/{rule['id']}")

    assert (deleted.status_code, deleted.json()) == (200, {"moved": 1})
    uber = rows_by_name(client)["Uber 063015 SF**POOL**"]
    assert (uber["category"]["name"], uber["category_set_by"]) == ("Transport", "plaid")


async def test_when_two_rules_match_then_the_first_wins_both_are_marked_and_reordering_swaps_them(api):
    client, _ = api
    link_first_platypus(client)
    first = client.post("/api/category-rules", json={"field": "description", "match": "contains", "value": "uber", "category_id": category_id(client, "Groceries")}).json()["rule"]
    second = client.post("/api/category-rules", json={"field": "merchant", "match": "is", "value": "uber", "category_id": category_id(client, "Eating out")}).json()["rule"]

    rows = rows_by_name(client)
    assert (rows["Uber 063015 SF**POOL**"]["category"]["name"], rows["Uber 063015 SF**POOL**"]["rule_clash"]) == ("Groceries", [first["id"], second["id"]])
    assert (rows["Payroll"]["category"]["name"], rows["Payroll"]["rule_clash"]) == ("Eating out", [])
    rules = client.get("/api/category-rules").json()["rules"]
    assert [(rule["id"], rule["clashes_with"]) for rule in rules] == [(first["id"], [second["id"]]), (second["id"], [first["id"]])]

    moved = client.patch(f"/api/category-rules/{second['id']}", json={"position": 0})

    assert moved.json()["moved"] == 1
    assert [rule["id"] for rule in client.get("/api/category-rules").json()["rules"]] == [second["id"], first["id"]]
    assert rows_by_name(client)["Uber 063015 SF**POOL**"]["category"]["name"] == "Eating out"


async def test_when_a_rule_is_edited_then_rows_follow_and_a_preview_of_the_edit_counts_them_first(api):
    client, _ = api
    link_first_platypus(client)
    rule = client.post("/api/category-rules", json={"field": "description", "match": "contains", "value": "uber", "category_id": category_id(client, "Groceries")}).json()["rule"]
    edit = {"field": "description", "match": "contains", "value": "lyft", "category_id": category_id(client, "Groceries")}

    preview = client.post("/api/category-rules/preview", json={**edit, "id": rule["id"]})
    edited = client.patch(f"/api/category-rules/{rule['id']}", json=edit)

    assert preview.json() == {"moves": 1}
    assert (edited.status_code, edited.json()["moved"], edited.json()["rule"]["value"]) == (200, 1, "lyft")
    assert rows_by_name(client)["Uber 063015 SF**POOL**"]["category_set_by"] == "plaid"


async def test_when_a_rule_is_another_readers_or_points_somewhere_it_cannot_then_it_is_refused(api, new_user):
    client, _ = api
    link_first_platypus(client)
    groceries = category_id(client, "Groceries")
    rule = client.post("/api/category-rules", json={"field": "description", "match": "contains", "value": "uber", "category_id": groceries}).json()["rule"]
    client.patch(f"/api/categories/{groceries}", json={"archived": True})
    archived = client.post("/api/category-rules", json={"field": "description", "match": "is", "value": "x", "category_id": groceries})
    blank = client.post("/api/category-rules", json={"field": "description", "match": "is", "value": "  ", "category_id": category_id(client, "Rent")})
    amount = client.post("/api/category-rules", json={"field": "amount", "match": "is", "value": "5", "category_id": category_id(client, "Rent")})
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert (archived.status_code, blank.status_code, amount.status_code) == (422, 422, 422)
    assert client.patch(f"/api/category-rules/{rule['id']}", json={"position": 0}).status_code == 404
    assert client.delete(f"/api/category-rules/{rule['id']}").status_code == 404
    assert client.post("/api/category-rules", json={"field": "description", "match": "is", "value": "x", "category_id": groceries}).status_code == 404
    assert client.get("/api/category-rules").json() == {"rules": []}


async def test_when_a_rule_exists_then_the_next_row_a_sync_brings_arrives_filed_by_it(api):
    client, plaid = api
    link_first_platypus(client)
    account_id = (await plaid.get_balances("access-for-public-sandbox-1"))[0]["account_id"]
    rule = client.post("/api/category-rules", json={"field": "description", "match": "contains", "value": "taptap", "category_id": category_id(client, "Other")}).json()["rule"]
    plaid.queue_sync_page(
        SyncPage(
            added=[
                plaid_transaction(
                    "t-taptap", account_id=account_id, amount=50, date="2026-12-04", name="PMNT SENT 12/04 TAPTAP SEND", merchant_name=None,
                    personal_finance_category={"primary": "TRANSFER_OUT", "detailed": "TRANSFER_OUT_WIRE"},
                )
            ],
            modified=[], removed_ids=[], accounts=[], next_cursor="c2", has_more=False, update_status="HISTORICAL_UPDATE_COMPLETE",
        )
    )
    client.patch(f"/api/category-rules/{rule['id']}", json={"category_id": category_id(client, "Health")})

    client.post("/api/bank-links/sync")

    taptap = rows_by_name(client)["PMNT SENT 12/04 TAPTAP SEND"]
    assert (taptap["category"]["name"], taptap["category_set_by"]) == ("Health", "rule")


def sync_page(*, added=(), modified=(), removed_ids=(), cursor: str) -> SyncPage:
    return SyncPage(
        added=list(added), modified=list(modified), removed_ids=list(removed_ids), accounts=[], next_cursor=cursor, has_more=False,
        update_status="HISTORICAL_UPDATE_COMPLETE",
    )


def put_note(client: TestClient, transaction_id: str, note: str):
    return client.put(f"/api/transactions/{transaction_id}/note", json={"note": note})


async def test_when_he_writes_a_note_on_a_row_then_the_list_and_its_details_show_it_trimmed(api):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]

    saved = put_note(client, uber["id"], "  Paid for Makena on camp \n")

    assert (saved.status_code, saved.json()["note"]) == (200, "Paid for Makena on camp")
    assert client.get("/api/transactions").json()["transactions"][0]["note"] == "Paid for Makena on camp"
    assert client.get(f"/api/transactions/{uber['id']}").json()["note"] == "Paid for Makena on camp"


async def test_when_he_empties_a_note_then_the_row_has_none(api):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    put_note(client, uber["id"], "Sent money to mommy")

    assert put_note(client, uber["id"], "   ").json()["note"] is None


async def test_when_a_note_is_longer_than_500_characters_then_it_is_refused_and_the_old_one_stays(api):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    put_note(client, uber["id"], "Camp")

    assert put_note(client, uber["id"], "x" * 501).status_code == 422
    assert client.get(f"/api/transactions/{uber['id']}").json()["note"] == "Camp"


async def test_when_a_row_is_another_readers_then_writing_a_note_on_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert put_note(client, uber["id"], "Mine now").status_code == 404


async def test_when_he_searches_a_word_from_a_note_then_the_row_is_found(api):
    client, _ = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    put_note(client, uber["id"], "Paid for Makena on camp")

    found = client.get("/api/transactions", params={"q": "camp"}).json()["transactions"]

    assert [row["id"] for row in found] == [uber["id"]]


async def test_when_plaid_updates_a_row_then_his_note_stays(api):
    client, plaid = api
    link_first_platypus(client)
    [uber, *_] = client.get("/api/transactions").json()["transactions"]
    put_note(client, uber["id"], "Ride to camp")
    suffix = plaid._item_id.removeprefix("item-")
    account_id = f"acct-{suffix}"

    plaid.queue_sync_page(sync_page(modified=[plaid_transaction(f"t1-{suffix}", account_id=account_id, amount=13.0, date="2026-11-30")], cursor="c2"))
    client.post("/api/bank-links/sync")

    row = client.get(f"/api/transactions/{uber['id']}").json()
    assert (row["amount"], row["note"]) == ("-13.00", "Ride to camp")


async def test_when_a_pending_charge_posts_then_his_note_and_his_picked_category_move_to_the_posted_row(api):
    client, plaid = api
    link_first_platypus(client)
    suffix = plaid._item_id.removeprefix("item-")
    account_id = f"acct-{suffix}"
    plaid.queue_sync_page(sync_page(added=[plaid_transaction(f"pend-{suffix}", account_id=account_id, amount=40, date="2026-12-10", name="PAYPAL", pending=True)], cursor="c2"))
    client.post("/api/bank-links/sync")
    pending = next(r for r in client.get("/api/transactions").json()["transactions"] if r["name"] == "PAYPAL")
    put_note(client, pending["id"], "Sent money to mommy")
    client.patch(f"/api/transactions/{pending['id']}", json={"category_id": category_id(client, "Family and gifts")})

    posted_row = plaid_transaction(f"post-{suffix}", account_id=account_id, amount=40, date="2026-12-11", name="PAYPAL", pending_transaction_id=f"pend-{suffix}")
    plaid.queue_sync_page(sync_page(added=[posted_row], removed_ids=[f"pend-{suffix}"], cursor="c3"))
    client.post("/api/bank-links/sync")

    [posted] = [r for r in client.get("/api/transactions").json()["transactions"] if r["name"] == "PAYPAL"]
    assert (posted["pending"], posted["note"], posted["category"]["name"], posted["category_set_by"]) == (
        False, "Sent money to mommy", "Family and gifts", "you",
    )


def put_deleted(client: TestClient, transaction_id: str, deleted: bool):
    return client.put(f"/api/transactions/{transaction_id}/deleted", json={"deleted": deleted})


def uber_and_payroll(client: TestClient) -> tuple[dict, dict]:
    rows = rows_by_name(client)
    return rows["Uber 063015 SF**POOL**"], rows["Payroll"]


async def test_when_he_deletes_a_row_then_it_leaves_the_list_and_shows_only_under_deleted_marked_as_such(api):
    client, _ = api
    link_first_platypus(client)
    uber, payroll = uber_and_payroll(client)

    deleted = put_deleted(client, uber["id"], True)

    assert (deleted.status_code, deleted.json()["deleted"]) == (200, True)
    page = client.get("/api/transactions").json()
    assert ([row["id"] for row in page["transactions"]], page["total"]) == ([payroll["id"]], 1)
    bin_page = client.get("/api/transactions", params={"deleted": "true"}).json()
    assert ([row["id"] for row in bin_page["transactions"]], bin_page["total"]) == ([uber["id"]], 1)
    assert client.get(f"/api/transactions/{uber['id']}").json()["deleted"] is True


async def test_when_he_deletes_a_row_then_no_total_counts_it_but_the_balances_still_do(api):
    client, _ = api
    link_first_platypus(client)
    uber, payroll = uber_and_payroll(client)
    transport = category_id(client, "Transport")

    put_deleted(client, uber["id"], True)

    spending = client.get("/api/spending", params={"today": "2026-11-30"}).json()
    assert (spending["total"], spending["categories"]) == ("0.00", [])
    november = client.get("/api/cash-flow", params={"today": "2026-12-03"}).json()["months"][4]
    assert november == {"month": "2026-11", "money_in": "2500.00", "money_out": "0.00"}
    expenses = totals_of(client.get("/api/categories/totals", params={"month": "2026-11"}).json(), "expense")
    assert transport not in [c["id"] for c in expenses["categories"]]
    assert client.get(f"/api/categories/{transport}/summary", params={"month": "2026-11"}).json()["merchants"] == []
    facets = client.get("/api/transactions/facets").json()["categories"]
    assert transport not in [c["id"] for c in facets]
    days = client.get("/api/calendar", params={"month": "2026-11", "today": "2026-12-04"}).json()["days"]
    assert [day for day in days if day["spent"] is not None or any(i["state"] == "paid" for i in day["items"])] == []
    assert client.get(f"/api/transactions/{payroll['id']}").json()["balance_after"] == payroll["balance_after"]


async def test_when_he_restores_a_deleted_row_then_it_is_back_in_the_list_and_the_totals(api):
    client, _ = api
    link_first_platypus(client)
    uber, _ = uber_and_payroll(client)
    put_deleted(client, uber["id"], True)

    restored = put_deleted(client, uber["id"], False)

    assert (restored.status_code, restored.json()["deleted"]) == (200, False)
    assert uber["id"] in [row["id"] for row in client.get("/api/transactions").json()["transactions"]]
    assert client.get("/api/spending", params={"today": "2026-11-30"}).json()["total"] == "-12.50"


async def test_when_a_row_is_another_readers_then_deleting_it_is_not_found(api, new_user):
    client, _ = api
    link_first_platypus(client)
    uber, _ = uber_and_payroll(client)
    stranger = await new_user()
    client.app.dependency_overrides[get_current_user] = lambda: stranger  # type: ignore[attr-defined]

    assert put_deleted(client, uber["id"], True).status_code == 404


async def test_when_plaid_updates_a_deleted_row_then_it_stays_deleted(api):
    client, plaid = api
    link_first_platypus(client)
    uber, _ = uber_and_payroll(client)
    put_deleted(client, uber["id"], True)
    suffix = plaid._item_id.removeprefix("item-")

    plaid.queue_sync_page(sync_page(modified=[plaid_transaction(f"t1-{suffix}", account_id=f"acct-{suffix}", amount=13.0, date="2026-11-30")], cursor="c2"))
    client.post("/api/bank-links/sync")

    row = client.get(f"/api/transactions/{uber['id']}").json()
    assert (row["amount"], row["deleted"]) == ("-13.00", True)


async def test_when_a_deleted_pending_charge_posts_then_the_posted_row_is_deleted_too(api):
    client, plaid = api
    link_first_platypus(client)
    suffix = plaid._item_id.removeprefix("item-")
    account_id = f"acct-{suffix}"
    plaid.queue_sync_page(sync_page(added=[plaid_transaction(f"pend-{suffix}", account_id=account_id, amount=40, date="2026-12-10", name="HOLD", pending=True)], cursor="c2"))
    client.post("/api/bank-links/sync")
    put_deleted(client, rows_by_name(client)["HOLD"]["id"], True)

    posted_row = plaid_transaction(f"post-{suffix}", account_id=account_id, amount=40, date="2026-12-11", name="HOLD", pending_transaction_id=f"pend-{suffix}")
    plaid.queue_sync_page(sync_page(added=[posted_row], removed_ids=[f"pend-{suffix}"], cursor="c3"))
    client.post("/api/bank-links/sync")

    assert "HOLD" not in rows_by_name(client)
    [posted] = client.get("/api/transactions", params={"deleted": "true"}).json()["transactions"]
    assert (posted["name"], posted["pending"]) == ("HOLD", False)
