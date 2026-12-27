import dataclasses
import datetime as dt
from decimal import Decimal
import json
import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread import deps
from moneythread.app import create_app
from moneythread.config import Settings
from moneythread.deps import get_database, get_settings
from moneythread.meaning import routes as meaning_routes
from moneythread.platform.logs import log
from moneythread.platform.models import User
from moneythread.transactions.models import TransactionView

WILLIAM = User(id=uuid.uuid4(), email="william@example.com")
UBER = TransactionView(
    id=uuid.uuid4(), account_id=uuid.uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid.uuid4(),
    institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 12, 3),
    authorized_date=None, name="UBER *TRIP", merchant_name="Uber", shown_name="Uber", amount=Decimal("-26.94"), iso_currency_code="USD",
    category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="online",
    balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=None, category_set_by=None, rule_clash=None,
)


def settings(*, on: bool) -> Settings:
    return Settings(
        plaid_client_id=None, plaid_secret=None, plaid_environment="sandbox", plaid_redirect_uri=None, token_key=None,
        access_team_domain=None, access_audience=None, dev_user_email=WILLIAM.email,
        ai_search_enabled=on, vectorize_index="moneythread-transactions-local" if on else None,
    )


@pytest.fixture
def calls(monkeypatch):
    """What reached the use cases: the searches asked and the readers caught up."""
    seen = {"searches": [], "kept_up": []}

    async def find_similar(database, model, index, user, query):
        seen["searches"].append((user, query))
        return [UBER]

    async def keep_up(env, user_id):
        seen["kept_up"].append(user_id)

    monkeypatch.setattr(meaning_routes, "find_similar", find_similar)
    monkeypatch.setattr(meaning_routes, "keep_up", keep_up)
    monkeypatch.setattr(meaning_routes, "meaning_tools", lambda request, settings: (None, None))
    monkeypatch.setitem(deps._users, WILLIAM.email, WILLIAM)
    return seen


def client(*, on: bool = True) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(on=on)
    app.dependency_overrides[get_database] = lambda: None
    return TestClient(app, base_url="http://localhost")


def test_when_he_searches_then_similar_rows_come_back_as_the_table_shows_rows(calls):
    response = client().get("/api/transactions/similar", params={"q": "rides"})

    assert response.status_code == 200
    [row] = response.json()["rows"]
    assert (row["id"], row["name"], row["merchant_name"], row["amount"]) == (str(UBER.id), "UBER *TRIP", "Uber", "-26.94")


def test_when_the_page_has_filters_then_similar_gets_the_same_ones(calls):
    account = uuid.uuid4()

    client().get("/api/transactions/similar", params={"q": "rides", "month": "2026-12", "account": str(account), "transfers": "hide"})

    [(user, query)] = calls["searches"]
    assert user == WILLIAM
    assert (query.search, query.months, query.account_ids, query.hide_own_transfers) == ("rides", (dt.date(2026, 12, 1),), (account,), True)


def test_when_search_by_meaning_is_off_then_similar_answers_404_as_if_it_did_not_exist(calls):
    response = client(on=False).get("/api/transactions/similar", params={"q": "rides"})

    assert response.status_code == 404
    assert calls["searches"] == []


def test_when_a_write_fails_then_nothing_is_caught_up(calls, monkeypatch):
    async def save_note(database, user, transaction_id, note):
        return True

    async def load_transaction_detail(database, user, transaction_id):
        return None

    from moneythread.transactions import routes as transactions_routes

    monkeypatch.setattr(transactions_routes, "save_note", save_note)
    monkeypatch.setattr(transactions_routes, "load_transaction_detail", load_transaction_detail)

    client().put(f"/api/transactions/{uuid.uuid4()}/note", json={"note": "airport with Ama"})

    assert calls["kept_up"] == []


def test_when_a_write_succeeds_then_his_rows_are_caught_up(calls, monkeypatch):
    from moneythread.transactions import routes as transactions_routes

    async def save_deleted(database, user, transaction_id, deleted):
        return True

    async def load_transaction_detail(database, user, transaction_id):
        return FakeDetail()

    monkeypatch.setattr(transactions_routes, "save_deleted", save_deleted)
    monkeypatch.setattr(transactions_routes, "load_transaction_detail", load_transaction_detail)
    monkeypatch.setattr(transactions_routes, "transaction_detail_json", lambda detail: {"ok": True})

    response = client().put(f"/api/transactions/{uuid.uuid4()}/deleted", json={"deleted": True})

    assert response.status_code == 200
    assert calls["kept_up"] == [WILLIAM.id]


def test_when_a_signed_in_request_logs_then_its_line_names_the_request_and_the_reader(calls, monkeypatch, capsys):
    async def find_similar(database, model, index, user, query):
        log("ai_call", model="@cf/openai/gpt-oss-120b")
        return []

    monkeypatch.setattr(meaning_routes, "find_similar", find_similar)

    client().get("/api/transactions/similar", params={"q": "rides"}, headers={"cf-ray": "8f2a1c-IAD"})

    [line] = [json.loads(line) for line in capsys.readouterr().out.splitlines() if '"ai_call"' in line]
    assert (line["request_id"], line["user_id"]) == ("8f2a1c-IAD", str(WILLIAM.id))


def test_when_he_only_reads_then_nothing_is_caught_up(calls):
    client().get("/api/transactions/similar", params={"q": "rides"})

    assert calls["kept_up"] == []


@dataclasses.dataclass
class FakeDetail:
    pass
