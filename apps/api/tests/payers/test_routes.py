import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread import deps
from moneythread.app import create_app
from moneythread.deps import get_database, get_settings
from moneythread.payers import routes as payers_routes
from moneythread.payers.models import PayerAnswer, Suggestion
from moneythread.platform.models import User
from tests.builders import settings

WILLIAM = User(id=uuid.uuid4(), email="williammgyasii@gmail.com")
NORTH_HARBOR_ACH = "NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678"


@pytest.fixture
def calls(monkeypatch):
    """What reached the use cases; only NORTH HARBOR HEA and AMZN 1/2 are his payers."""
    seen = {"answers": [], "forgot": []}
    his = {"NORTH HARBOR HEA", "AMZN 1/2"}

    async def load_suggestions(database, user):
        return [Suggestion("NORTH HARBOR HEA", ("NORTH HARBOR HEA", NORTH_HARBOR_ACH))]

    async def load_answers(database, user):
        return [PayerAnswer("CEDARLAB", ("CEDARLAB", "CEDARLAB INC"), same=False)]

    async def answer(database, user, payer_key, same):
        seen["answers"].append((user, payer_key, same))
        return payer_key in his

    async def forget(database, user, payer_key):
        seen["forgot"].append((user, payer_key))
        return payer_key in his

    for name, fake in {"load_suggestions": load_suggestions, "load_answers": load_answers, "answer": answer, "forget": forget}.items():
        monkeypatch.setattr(payers_routes, name, fake)
    monkeypatch.setitem(deps._users, WILLIAM.email, WILLIAM)
    return seen


def client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(bank_links_locked=False)
    app.dependency_overrides[get_database] = lambda: None
    return TestClient(app, base_url="http://localhost")


def test_when_he_opens_any_page_then_the_payers_to_ask_about_and_his_answers_come_back(calls):
    response = client().get("/api/payers")

    assert response.status_code == 200
    assert response.json() == {
        "suggestions": [{"payer_key": "NORTH HARBOR HEA", "names": ["NORTH HARBOR HEA", NORTH_HARBOR_ACH]}],
        "answers": [{"payer_key": "CEDARLAB", "names": ["CEDARLAB", "CEDARLAB INC"], "same": False}],
    }


def test_when_he_says_yes_then_it_is_saved_for_him(calls):
    response = client().put("/api/payers/NORTH%20HARBOR%20HEA", json={"same": True})

    assert response.status_code == 204
    assert calls["answers"] == [(WILLIAM, "NORTH HARBOR HEA", True)]


def test_when_the_payer_has_a_slash_then_the_whole_key_is_answered(calls):
    response = client().put("/api/payers/AMZN%201%2F2", json={"same": False})

    assert response.status_code == 204
    assert calls["answers"] == [(WILLIAM, "AMZN 1/2", False)]


def test_when_the_payer_isnt_his_then_answering_or_undoing_is_a_404(calls):
    assert client().put("/api/payers/SOMEONE%20ELSE", json={"same": True}).status_code == 404
    assert client().delete("/api/payers/SOMEONE%20ELSE").status_code == 404


def test_when_he_undoes_an_answer_then_it_is_forgotten(calls):
    response = client().delete("/api/payers/NORTH%20HARBOR%20HEA")

    assert response.status_code == 204
    assert calls["forgot"] == [(WILLIAM, "NORTH HARBOR HEA")]


def test_when_the_answer_isnt_a_yes_or_no_then_it_is_refused(calls):
    assert client().put("/api/payers/NORTH%20HARBOR%20HEA", json={}).status_code == 422
    assert calls["answers"] == []
