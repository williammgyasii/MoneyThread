import pytest

from moneythread.adapters.plaid_client import PlaidClient, PlaidError
from tests.fakes import FakeHttp

pytestmark = pytest.mark.anyio

SANDBOX = "https://sandbox.plaid.com"


def client(http: FakeHttp) -> PlaidClient:
    return PlaidClient(client_id="client-1", secret="secret-1", environment="sandbox", http=http)


async def test_when_a_link_token_is_created_then_it_is_for_this_user_and_transactions():
    http = FakeHttp().answer(f"{SANDBOX}/link/token/create", {"link_token": "link-sandbox-1"})

    token = await client(http).create_link_token(user_id="user-1")

    assert token == "link-sandbox-1"
    _, _, payload = http.requests[0]
    assert payload is not None
    assert payload["client_id"] == "client-1" and payload["secret"] == "secret-1"
    assert payload["user"] == {"client_user_id": "user-1"}
    assert payload["products"] == ["transactions"]
    assert "redirect_uri" not in payload


async def test_when_a_link_token_is_created_then_liabilities_are_asked_for_without_being_required():
    http = FakeHttp().answer(f"{SANDBOX}/link/token/create", {"link_token": "link-sandbox-1"})

    await client(http).create_link_token(user_id="user-1")

    _, _, payload = http.requests[0]
    assert payload is not None and payload["optional_products"] == ["liabilities"]


async def test_when_a_redirect_uri_is_set_then_link_tokens_carry_it_for_oauth_banks():
    http = FakeHttp().answer(f"{SANDBOX}/link/token/create", {"link_token": "link-sandbox-1"})
    oauth_client = PlaidClient(
        client_id="client-1",
        secret="secret-1",
        environment="sandbox",
        http=http,
        redirect_uri="https://app.moneythread.org/oauth-return",
    )

    await oauth_client.create_link_token(user_id="user-1")

    _, _, payload = http.requests[0]
    assert payload is not None
    assert payload["redirect_uri"] == "https://app.moneythread.org/oauth-return"


async def test_when_a_public_token_is_exchanged_then_the_access_token_and_item_come_back():
    http = FakeHttp().answer(
        f"{SANDBOX}/item/public_token/exchange", {"access_token": "access-sandbox-1", "item_id": "item-1"}
    )

    exchanged = await client(http).exchange_public_token("public-sandbox-1")

    assert (exchanged.access_token, exchanged.item_id) == ("access-sandbox-1", "item-1")


async def test_when_transactions_are_synced_then_the_page_comes_back_with_its_cursor():
    http = FakeHttp().answer(
        f"{SANDBOX}/transactions/sync",
        {
            "added": [{"transaction_id": "t1"}],
            "modified": [],
            "removed": [{"transaction_id": "t0"}],
            "accounts": [{"account_id": "a1"}],
            "next_cursor": "cursor-2",
            "has_more": False,
            "transactions_update_status": "HISTORICAL_UPDATE_COMPLETE",
        },
    )

    page = await client(http).sync_transactions("access-sandbox-1", cursor="cursor-1")

    _, _, payload = http.requests[0]
    assert payload is not None and payload["cursor"] == "cursor-1"
    assert page.added == [{"transaction_id": "t1"}]
    assert page.removed_ids == ["t0"]
    assert page.accounts == [{"account_id": "a1"}]
    assert (page.next_cursor, page.has_more, page.update_status) == ("cursor-2", False, "HISTORICAL_UPDATE_COMPLETE")


async def test_when_there_is_no_cursor_yet_then_none_is_sent():
    http = FakeHttp().answer(
        f"{SANDBOX}/transactions/sync",
        {"added": [], "modified": [], "removed": [], "accounts": [], "next_cursor": "", "has_more": False},
    )

    await client(http).sync_transactions("access-sandbox-1", cursor=None)

    _, _, payload = http.requests[0]
    assert payload is not None and "cursor" not in payload


async def test_when_plaid_answers_with_an_error_then_it_raises_with_plaids_code():
    http = FakeHttp().answer(
        f"{SANDBOX}/item/public_token/exchange",
        {"error_code": "INVALID_PUBLIC_TOKEN", "error_message": "provided public token is in an invalid format"},
        status=400,
    )

    with pytest.raises(PlaidError) as raised:
        await client(http).exchange_public_token("nonsense")

    assert raised.value.code == "INVALID_PUBLIC_TOKEN"


async def test_when_liabilities_are_fetched_then_plaids_liabilities_come_back_with_every_account():
    liabilities = {"credit": [{"account_id": "a1"}], "student": None, "mortgage": None}
    http = FakeHttp().answer(f"{SANDBOX}/liabilities/get", {"accounts": [{"account_id": "a1"}], "liabilities": liabilities})

    fetched = await client(http).get_liabilities("access-sandbox-1")

    _, _, payload = http.requests[0]
    assert payload is not None and payload["access_token"] == "access-sandbox-1"
    assert (fetched.accounts, fetched.liabilities) == ([{"account_id": "a1"}], liabilities)


async def test_when_a_bank_has_no_liabilities_then_plaids_code_is_raised():
    http = FakeHttp().answer(
        f"{SANDBOX}/liabilities/get",
        {"error_code": "PRODUCTS_NOT_SUPPORTED", "error_message": "liabilities is not supported"},
        status=400,
    )

    with pytest.raises(PlaidError) as raised:
        await client(http).get_liabilities("access-sandbox-1")

    assert raised.value.code == "PRODUCTS_NOT_SUPPORTED"


async def test_when_recurring_transactions_are_fetched_then_money_in_and_out_come_back_apart():
    http = FakeHttp().answer(
        f"{SANDBOX}/transactions/recurring/get",
        {"inflow_streams": [{"stream_id": "s-in"}], "outflow_streams": [{"stream_id": "s-out"}], "updated_datetime": "x"},
    )

    streams = await client(http).get_recurring_transactions("access-sandbox-1")

    _, _, payload = http.requests[0]
    assert payload is not None and payload["access_token"] == "access-sandbox-1"
    assert (streams.inflow, streams.outflow) == ([{"stream_id": "s-in"}], [{"stream_id": "s-out"}])


async def test_when_live_balances_are_fetched_then_the_accounts_come_back():
    http = FakeHttp().answer(f"{SANDBOX}/accounts/balance/get", {"accounts": [{"account_id": "a1"}], "item": {}})

    accounts = await client(http).get_balances("access-sandbox-1")

    _, _, payload = http.requests[0]
    assert payload is not None and payload["access_token"] == "access-sandbox-1"
    assert accounts == [{"account_id": "a1"}]


async def test_when_an_item_is_removed_then_plaid_is_told():
    http = FakeHttp().answer(f"{SANDBOX}/item/remove", {"request_id": "r1"})

    await client(http).remove_item("access-sandbox-1")

    assert http.requests[0][1] == f"{SANDBOX}/item/remove"


def test_when_the_environment_is_unknown_then_the_client_refuses_it():
    with pytest.raises(ValueError):
        PlaidClient(client_id="c", secret="s", environment="staging", http=FakeHttp())
