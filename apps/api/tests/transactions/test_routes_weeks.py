import datetime as dt
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread import deps
from moneythread.app import create_app
from moneythread.config import Settings
from moneythread.deps import get_database, get_settings
from moneythread.platform.models import User
from moneythread.platform.weeks import Week
from moneythread.transactions import routes as transactions_routes
from moneythread.transactions.models import Direction, TransactionsPage, WeekTotal

WILLIAM = User(id=uuid.uuid4(), email="william@example.com")
D = dt.date


@pytest.fixture
def asked(monkeypatch):
    """The queries that reached the loaders."""
    seen = {"pages": [], "weeks": []}

    async def load_transactions_page(database, user, query):
        seen["pages"].append(query)
        return TransactionsPage(transactions=[], total=0, next_cursor=None)

    async def load_week_totals(database, user, query, month):
        seen["weeks"].append((query, month))
        return [WeekTotal(Week(D(2026, 12, 7), D(2026, 12, 13)), money_in=Decimal("1240.00"), money_out=Decimal("-200.00"), count=2)]

    monkeypatch.setattr(transactions_routes, "load_transactions_page", load_transactions_page)
    monkeypatch.setattr(transactions_routes, "load_week_totals", load_week_totals)
    monkeypatch.setitem(deps._users, WILLIAM.email, WILLIAM)
    return seen


def client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(
        plaid_client_id=None, plaid_secret=None, plaid_environment="sandbox", plaid_redirect_uri=None, token_key=None,
        access_team_domain=None, access_audience=None, dev_user_email=WILLIAM.email,
    )
    app.dependency_overrides[get_database] = lambda: None
    return TestClient(app, base_url="http://localhost")


def test_when_a_week_of_the_tagged_month_is_asked_then_the_page_is_that_week(asked):
    response = client().get("/api/transactions", params={"month": "2026-12", "week": "2026-12-07"})

    assert response.status_code == 200
    assert asked["pages"][0].week == Week(D(2026, 12, 7), D(2026, 12, 13))


@pytest.mark.parametrize(
    "params",
    [
        {"week": "2026-12-07"},
        {"month": ["2026-11", "2026-12"], "week": "2026-12-07"},
        {"month": "2026-11", "week": "2026-12-07"},
        {"month": "2026-12", "week": "2026-12-08"},
    ],
)
def test_when_the_week_is_not_one_of_the_one_tagged_months_weeks_then_it_is_refused(asked, params):
    assert client().get("/api/transactions", params=params).status_code == 422
    assert asked["pages"] == []


def test_when_a_months_weeks_are_asked_then_each_comes_with_its_money_in_and_out_under_the_filters(asked):
    response = client().get("/api/transactions/weeks", params={"month": "2026-12", "direction": "out", "q": "uber", "week": "2026-12-07"})

    assert (response.status_code, response.json()) == (
        200,
        {"weeks": [{"start": "2026-12-07", "end": "2026-12-13", "money_in": "1240.00", "money_out": "-200.00", "count": 2}]},
    )
    query, month = asked["weeks"][0]
    assert (month, query.direction, query.search, query.week) == (D(2026, 12, 1), Direction.OUT, None, None)


@pytest.mark.parametrize("months", [[], ["2026-11", "2026-12"]])
def test_when_weeks_are_asked_without_exactly_one_month_then_it_is_refused(asked, months):
    assert client().get("/api/transactions/weeks", params={"month": months}).status_code == 422
    assert asked["weeks"] == []
