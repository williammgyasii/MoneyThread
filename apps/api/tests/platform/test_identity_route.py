from dataclasses import replace
import inspect
from types import SimpleNamespace
import uuid

from fastapi import Depends
from fastapi.testclient import TestClient
import pytest

from moneythread.app import create_app
from moneythread.config import Settings
from moneythread.deps import get_access_verifier, get_account_email, get_current_user, get_email, get_settings
from moneythread.platform.access_identity import AccessDenied
from moneythread.platform.models import User


class FakeVerifier:
    async def verify(self, token: str) -> str:
        if token != "good-token":
            raise AccessDenied("bad signature")
        return "williammgyasii@gmail.com"


def settings(dev_user_email: str | None = None) -> Settings:
    return Settings(
        plaid_client_id=None,
        plaid_secret=None,
        plaid_environment="sandbox",
        plaid_redirect_uri=None,
        token_key=None,
        access_team_domain="moneythread.cloudflareaccess.com",
        access_audience="aud-123",
        dev_user_email=dev_user_email,
    )


def client(*, base_url: str, dev_user_email: str | None = None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: settings(dev_user_email)
    app.dependency_overrides[get_access_verifier] = lambda: FakeVerifier()

    async def user_from_email(email: str = Depends(get_email)) -> User:
        return User(id=uuid.uuid4(), email=email)

    app.dependency_overrides[get_current_user] = user_from_email
    return TestClient(app, base_url=base_url)


def test_when_access_vouches_for_the_request_then_it_is_that_person():
    response = client(base_url="https://app.moneythread.org").get(
        "/api/me", headers={"Cf-Access-Jwt-Assertion": "good-token"}
    )

    assert response.status_code == 200
    assert response.json() == {"email": "williammgyasii@gmail.com", "bank_links_locked": False, "coin": False}


def test_when_there_is_no_access_token_then_the_request_is_refused():
    response = client(base_url="https://app.moneythread.org").get("/api/me")

    assert response.status_code == 401


def test_when_the_access_token_is_forged_then_the_request_is_refused():
    response = client(base_url="https://app.moneythread.org").get(
        "/api/me", headers={"Cf-Access-Jwt-Assertion": "forged"}
    )

    assert response.status_code == 401


def test_when_running_on_localhost_with_a_dev_email_then_it_is_that_person():
    response = client(base_url="http://localhost:8787", dev_user_email="dev@example.com").get("/api/me")

    assert response.json() == {"email": "dev@example.com", "bank_links_locked": False, "coin": False}


@pytest.mark.anyio
async def test_when_the_same_person_asks_twice_then_their_user_is_looked_up_once():
    looked_up = User(id=uuid.uuid4(), email=f"cached-{uuid.uuid4().hex[:6]}@example.com")

    class CountingDatabase:
        runs = 0

        async def run(self, _work):
            CountingDatabase.runs += 1
            return looked_up

    database = CountingDatabase()
    request = SimpleNamespace(state=SimpleNamespace())

    first = await get_current_user(request, email=looked_up.email, database=database)  # type: ignore[arg-type]
    second = await get_current_user(request, email=looked_up.email.upper(), database=database)  # type: ignore[arg-type]

    assert first == second == looked_up
    assert CountingDatabase.runs == 1
    assert request.state.user == looked_up


def test_when_the_dev_email_is_set_on_the_live_site_then_it_is_ignored():
    response = client(base_url="https://app.moneythread.org", dev_user_email="dev@example.com").get("/api/me")

    assert response.status_code == 401


SHARED = replace(settings(), owner_email="owner@example.com", shared_emails=frozenset({"ama@example.com"}))


@pytest.mark.parametrize("email", ["ama@example.com", "Ama@Example.com"])
def test_when_the_owner_shares_his_account_with_someone_then_her_own_sign_in_opens_it(email):
    assert get_account_email(email, SHARED) == "owner@example.com"


@pytest.mark.parametrize("email", ["owner@example.com", "kofi@example.com", "ama@example.com.evil.com"])
def test_when_the_account_is_not_shared_with_someone_then_they_are_only_themselves(email):
    assert get_account_email(email, SHARED) == email


def test_when_no_owner_is_named_then_nobody_opens_another_account():
    assert get_account_email("ama@example.com", replace(SHARED, owner_email=None)) == "ama@example.com"


def test_when_a_route_asks_who_it_is_then_it_goes_by_the_account_not_the_sign_in():
    assert inspect.signature(get_current_user).parameters["email"].default.dependency is get_account_email
