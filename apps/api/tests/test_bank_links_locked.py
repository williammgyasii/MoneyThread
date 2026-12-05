import types
import uuid

import pytest
from fastapi.testclient import TestClient

from moneythread.app import create_app
from moneythread.config import Settings, settings_from_env
from moneythread.domain import User
from moneythread.routes.deps import get_cipher, get_current_user, get_database, get_plaid, get_settings


class UntouchablePlaid:
    """Any call to Plaid fails the test: a locked bank link must be refused before Plaid is reached."""

    def __getattr__(self, name):
        raise AssertionError(f"Plaid was called: {name}")


class UntouchableDatabase:
    async def run(self, work):
        raise AssertionError("the database was touched")


def settings(*, bank_links_locked: bool) -> Settings:
    return Settings(
        plaid_client_id="client",
        plaid_secret="secret",
        plaid_environment="production",
        plaid_redirect_uri=None,
        token_key=None,
        access_team_domain=None,
        access_audience=None,
        dev_user_email="williammgyasii@gmail.com",
        bank_links_locked=bank_links_locked,
    )


def client(*, bank_links_locked: bool) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(bank_links_locked=bank_links_locked)
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid.uuid4(), email="williammgyasii@gmail.com")
    app.dependency_overrides[get_plaid] = UntouchablePlaid
    app.dependency_overrides[get_cipher] = lambda: object()
    app.dependency_overrides[get_database] = UntouchableDatabase
    return TestClient(app)


LOCKED_MESSAGE = "Banks are linked and unlinked on app.moneythread.org; this is a copy of its data."


def test_when_bank_links_are_locked_then_a_link_token_is_refused_before_plaid_is_asked():
    response = client(bank_links_locked=True).post("/api/link-token")

    assert (response.status_code, response.json()) == (409, {"detail": LOCKED_MESSAGE})


def test_when_bank_links_are_locked_then_linking_a_bank_is_refused_before_plaid_is_asked():
    response = client(bank_links_locked=True).post(
        "/api/bank-links",
        json={"public_token": "public-production-1", "institution_id": "ins_1", "institution_name": "Chase"},
    )

    assert (response.status_code, response.json()) == (409, {"detail": LOCKED_MESSAGE})


def test_when_bank_links_are_locked_then_unlinking_is_refused_and_the_real_bank_stays_linked():
    response = client(bank_links_locked=True).delete(f"/api/bank-links/{uuid.uuid4()}")

    assert (response.status_code, response.json()) == (409, {"detail": LOCKED_MESSAGE})


@pytest.mark.parametrize("locked", [True, False])
def test_when_you_ask_who_you_are_then_it_says_whether_bank_links_are_locked(locked):
    response = client(bank_links_locked=locked).get("/api/me")

    assert response.json() == {"email": "williammgyasii@gmail.com", "bank_links_locked": locked}


@pytest.mark.parametrize(("value", "locked"), [("1", True), (None, False), ("0", False), ("", False)])
def test_when_the_worker_starts_then_bank_links_are_locked_only_when_lock_bank_links_is_1(value, locked):
    env = types.SimpleNamespace(**({"LOCK_BANK_LINKS": value} if value is not None else {}))

    assert settings_from_env(env).bank_links_locked is locked
