import datetime as dt
import json
import uuid
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from moneythread import deps
from moneythread.app import create_app
from moneythread.coin import routes as coin_routes
from moneythread.coin.models import Answer, Done, Earlier, Step, Text, ToolUse
from moneythread.config import Settings
from moneythread.deps import get_database, get_settings
from moneythread.meaning import routes as meaning_routes
from moneythread.platform.models import User
from moneythread.platform.workers_ai import ModelUnavailable
from tests.ai_fakes import FakeModel

WILLIAM = User(id=uuid.uuid4(), email="william@example.com")
NOVEMBER = dt.date(2026, 11, 1)
QUESTION = {"question": "How much did I spend on Eating out in November?", "today": "2026-12-12"}


def settings(*, on: bool) -> Settings:
    return Settings(
        plaid_client_id=None, plaid_secret=None, plaid_environment="sandbox", plaid_redirect_uri=None, token_key=None,
        access_team_domain=None, access_audience=None, dev_user_email=WILLIAM.email,
        ai_coin_enabled=on, ai_coin_model="coin-model", ai_coin_daily_questions=30, ai_coin_thinking="medium",
    )


@pytest.fixture
def coin(monkeypatch):
    """What the route handed the loop, and the events the loop gives back."""
    seen = {"asked": [], "events": [], "kept_up": [], "model": FakeModel(), "counted": [], "under_the_limit": True}

    async def ask(context, chat, model, question, **options):
        seen["asked"].append({"context": context, "chat": chat, "model": model, "question": question, **options})
        for event in seen["events"]:
            if isinstance(event, Exception):
                raise event
            yield event

    async def history_starts_on(database, user):
        return dt.date(2026, 11, 23)

    async def counted(database, user, today, limit):
        seen["counted"].append((user, today, limit))
        return seen["under_the_limit"]

    async def keep_up(env, user_id):
        seen["kept_up"].append(user_id)

    monkeypatch.setattr(coin_routes, "ask", ask)
    monkeypatch.setattr(coin_routes, "history_starts_on", history_starts_on)
    monkeypatch.setattr(coin_routes, "counted", counted)
    monkeypatch.setattr(coin_routes, "coin_chat", lambda env, settings: seen["model"])
    monkeypatch.setattr(coin_routes, "meaning_tools", lambda env, settings: None)
    monkeypatch.setattr(meaning_routes, "keep_up", keep_up)
    monkeypatch.setitem(deps._users, WILLIAM.email, WILLIAM)
    return seen


def client(*, on: bool = True) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(on=on)
    app.dependency_overrides[get_database] = lambda: None
    return TestClient(app, base_url="http://localhost")


def lines(response) -> list[dict]:
    return [json.loads(line.removeprefix("data: ")) for line in response.text.splitlines() if line.startswith("data: ")]


def test_when_he_asks_then_each_event_comes_as_its_own_line_as_it_happens(coin):
    coin["events"] = [
        Step("Categories", NOVEMBER),
        Text("You spent "),
        Text("$214.60."),
        Done(Answer("You spent $214.60.", [ToolUse("Categories", NOVEMBER)], "answered", note="From your own pages; not financial advice.")),
    ]

    response = client().post("/api/coin", json=QUESTION)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert lines(response) == [
        {"type": "step", "page": "Categories", "month": "2026-11"},
        {"type": "text", "text": "You spent "},
        {"type": "text", "text": "$214.60."},
        {
            "type": "done",
            "answer": {
                "text": "You spent $214.60.",
                "used": [{"page": "Categories", "month": "2026-11"}],
                "outcome": "answered",
                "from_page": [],
                "note": "From your own pages; not financial advice.",
                "examples": [],
                "unmatched": [],
            },
        },
    ]


def test_the_loop_gets_his_date_his_history_start_and_the_settings_model(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json=QUESTION)

    [asked] = coin["asked"]
    assert (asked["question"], asked["model"], asked["chat"]) == (QUESTION["question"], "coin-model", coin["model"])
    context = asked["context"]
    assert (context.user, context.today, context.history_starts_on) == (WILLIAM, dt.date(2026, 12, 12), dt.date(2026, 11, 23))


def test_when_coin_is_switched_off_then_the_address_is_not_there(coin):
    assert client(on=False).post("/api/coin", json=QUESTION).status_code == 404
    assert coin["asked"] == []


def test_when_this_worker_has_no_model_then_coin_says_it_is_not_answering(coin, monkeypatch):
    monkeypatch.setattr(coin_routes, "coin_chat", lambda env, settings: None)

    assert client().post("/api/coin", json=QUESTION).status_code == 503


def test_when_the_model_fails_before_anything_is_said_then_the_answer_is_503(coin):
    coin["events"] = [ModelUnavailable("timed out")]

    response = client().post("/api/coin", json=QUESTION)

    assert response.status_code == 503
    assert response.json() == {"detail": "Coin isn't answering right now"}


def test_when_the_model_fails_halfway_then_what_was_said_stays_and_an_error_line_ends_it(coin):
    coin["events"] = [Text("You spent "), ModelUnavailable("timed out")]

    response = client().post("/api/coin", json=QUESTION)

    assert response.status_code == 200
    assert lines(response) == [{"type": "text", "text": "You spent "}, {"type": "error", "message": "cut_off"}]


def test_when_he_asks_then_the_question_counts_toward_his_own_day(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json=QUESTION)

    assert coin["counted"] == [(WILLIAM, dt.date(2026, 12, 12), 30)]


def test_when_the_day_is_used_up_then_he_is_refused_and_no_model_is_asked(coin):
    coin["under_the_limit"] = False

    response = client().post("/api/coin", json=QUESTION)

    assert response.status_code == 429
    assert response.json() == {"detail": "That's today's 30 questions. Coin is back tomorrow."}
    assert coin["asked"] == []


def test_when_the_question_never_reaches_coin_then_it_does_not_count(coin, monkeypatch):
    client(on=False).post("/api/coin", json=QUESTION)
    client().post("/api/coin", json={"question": " "})
    monkeypatch.setattr(coin_routes, "coin_chat", lambda env, settings: None)
    client().post("/api/coin", json=QUESTION)

    assert coin["counted"] == []


@pytest.mark.parametrize("question", ["", " ", "x" * 501])
def test_when_the_question_is_empty_or_too_long_then_it_is_refused(coin, question):
    assert client().post("/api/coin", json={"question": question}).status_code == 422
    assert coin["asked"] == []


def test_a_question_is_a_read_so_nothing_is_embedded_again_after_it(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json=QUESTION)

    assert coin["kept_up"] == []


@pytest.mark.parametrize("on", [True, False])
def test_when_the_app_asks_who_he_is_then_it_hears_whether_coin_is_on(coin, on):
    assert client(on=on).get("/api/me").json()["coin"] is on


def test_when_the_question_comes_with_his_page_then_the_loop_gets_the_page_and_its_words(coin, monkeypatch):
    eating_out = uuid.uuid4()

    async def load_categories(database, user):
        return [SimpleNamespace(id=eating_out, name="Eating out")]

    monkeypatch.setattr(coin_routes, "load_categories", load_categories)
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]
    page = {"path": "/transactions", "params": {"month": ["2026-12"], "category": [str(eating_out)]}}

    client().post("/api/coin", json={**QUESTION, "page": page})

    [asked] = coin["asked"]
    assert asked["page"].months == (dt.date(2026, 12, 1),)
    assert asked["page_words"] == "Transactions, December 2026, the Eating out category"
    assert asked["context"].page_query == asked["page"].transactions


def test_when_earlier_turns_come_with_the_question_then_the_loop_gets_them_oldest_first(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]
    earlier = [
        {"question": "Eating out in December?", "answer": "You spent **$186.10**."},
        {"question": "And both?", "answer": "**$588.43** together.", "unmatched": ["$588.43"]},
    ]

    client().post("/api/coin", json={**QUESTION, "earlier": earlier})

    [asked] = coin["asked"]
    assert asked["earlier"] == [
        Earlier("Eating out in December?", "You spent **$186.10**."),
        Earlier("And both?", "**$588.43** together.", ("$588.43",)),
    ]


def test_when_no_earlier_turns_come_then_the_loop_gets_none(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json=QUESTION)

    [asked] = coin["asked"]
    assert asked["earlier"] == []


@pytest.mark.parametrize(
    "earlier",
    [
        [{"question": "Eating out?", "answer": "You spent $186.10."}] * 7,
        [{"question": "Eating out?", "answer": "x" * 2001}],
        [{"question": "x" * 501, "answer": "You spent $186.10."}],
    ],
    ids=["seven turns", "answer too long", "question too long"],
)
def test_when_the_earlier_turns_are_too_many_or_too_long_then_the_question_is_refused(coin, earlier):
    assert client().post("/api/coin", json={**QUESTION, "earlier": earlier}).status_code == 422
    assert coin["asked"] == []


def test_when_his_page_cant_be_read_then_the_question_goes_without_one(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json={**QUESTION, "page": {"path": "/transactions", "params": {"month": ["December"]}}})

    [asked] = coin["asked"]
    assert (asked.get("page"), asked.get("page_words"), asked["context"].page_query) == (None, None, None)


def test_when_the_page_has_no_categories_then_none_are_looked_up(coin, monkeypatch):
    async def load_categories(database, user):
        raise AssertionError("not needed")

    monkeypatch.setattr(coin_routes, "load_categories", load_categories)
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json={**QUESTION, "page": {"path": "/budget", "params": {"month": ["2026-11"]}}})

    assert coin["asked"][0]["page_words"] == "Budget, November 2026"


def test_when_he_asks_then_coin_thinks_as_hard_as_the_setting_says(coin):
    coin["events"] = [Done(Answer("Hi.", [], "chat"))]

    client().post("/api/coin", json=QUESTION)

    assert coin["asked"][0]["thinking"] == "medium"
