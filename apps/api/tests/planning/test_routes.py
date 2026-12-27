import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread import deps
from moneythread.app import create_app
from moneythread.deps import get_database, get_settings
from moneythread.planning import recurring
from moneythread.platform.models import User
from tests.builders import settings

WILLIAM = User(id=uuid.uuid4(), email="williammgyasii@gmail.com")
LEARNHUB, MARK = uuid.uuid4(), uuid.uuid4()


@pytest.fixture
def calls(monkeypatch):
    """What reached the use cases; only LEARNHUB is his row and MARK his mark."""
    seen = []

    async def mark(database, user, transaction_id, frequency, purpose):
        seen.append((user, transaction_id, frequency, purpose))
        return MARK if transaction_id == LEARNHUB else None

    async def unmark(database, user, mark_id):
        seen.append((user, mark_id))
        return mark_id == MARK

    monkeypatch.setattr(recurring, "mark", mark)
    monkeypatch.setattr(recurring, "unmark", unmark)
    monkeypatch.setitem(deps._users, WILLIAM.email, WILLIAM)
    return seen


def client() -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(bank_links_locked=False)
    app.dependency_overrides[get_database] = lambda: None
    return TestClient(app, base_url="http://localhost")


def body(**overrides) -> dict:
    return {"transaction_id": str(LEARNHUB), "frequency": "MONTHLY", **overrides}


def test_when_he_marks_a_row_then_it_is_saved_and_its_id_comes_back(calls):
    response = client().post("/api/recurring", json=body(purpose="  For my sister "))

    assert (response.status_code, response.json()) == (201, {"id": str(MARK)})
    assert calls == [(WILLIAM, LEARNHUB, "MONTHLY", "For my sister")]


@pytest.mark.parametrize("purpose", [None, "", "   "])
def test_when_he_doesnt_say_what_its_for_then_nothing_is_kept(calls, purpose):
    client().post("/api/recurring", json=body(purpose=purpose))

    assert calls == [(WILLIAM, LEARNHUB, "MONTHLY", None)]


def test_when_the_row_isnt_his_then_it_is_not_found(calls):
    assert client().post("/api/recurring", json=body(transaction_id=str(uuid.uuid4()))).status_code == 404


@pytest.mark.parametrize("wrong", [{"frequency": "UNKNOWN"}, {"frequency": "DAILY"}, {"purpose": "x" * 501}, {"transaction_id": "nope"}])
def test_when_the_request_makes_no_sense_then_it_is_refused(calls, wrong):
    assert client().post("/api/recurring", json=body(**wrong)).status_code == 422
    assert calls == []


def test_when_he_removes_his_mark_then_it_is_gone_and_any_other_id_is_not_found(calls):
    assert client().delete(f"/api/recurring/{MARK}").status_code == 204
    assert client().delete(f"/api/recurring/{uuid.uuid4()}").status_code == 404
