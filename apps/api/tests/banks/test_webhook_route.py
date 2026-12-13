import datetime as dt
import uuid

from fastapi.testclient import TestClient
import pytest

from moneythread.app import create_app
from moneythread.banks.plaid_client import PlaidError
from moneythread.deps import get_cipher, get_database, get_plaid
from tests.builders import cipher, ids, ledger_of, link, page
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction
from tests.webhook_signing import WebhookSigner, webhook_body

pytestmark = pytest.mark.anyio

ADDRESS = "/api/plaid/webhook"


def api(plaid, *, database=None, token_cipher=None) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_plaid] = lambda: plaid
    app.dependency_overrides[get_cipher] = lambda: token_cipher or cipher()
    app.dependency_overrides[get_database] = lambda: database
    return TestClient(app)


def a_signer() -> WebhookSigner:
    return WebhookSigner(kid=f"key-{uuid.uuid4().hex[:8]}")


def post(client: TestClient, body: bytes, verification: str | None) -> int:
    headers = {"content-type": "application/json"}
    if verification:
        headers["plaid-verification"] = verification
    return client.post(ADDRESS, content=body, headers=headers).status_code


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


async def test_when_a_webhook_has_no_signature_then_it_is_refused_with_401():
    plaid = FakePlaid()

    assert post(api(plaid), webhook_body(item_id="item-chase"), None) == 401
    assert plaid.webhook_key_calls == []


async def test_when_a_webhook_is_signed_by_someone_else_then_it_is_refused_with_401():
    plaid_key, forger = a_signer(), WebhookSigner()
    forger.kid = plaid_key.kid
    body = webhook_body(item_id="item-chase")

    assert post(api(FakePlaid(webhook_keys={plaid_key.kid: plaid_key.jwk()})), body, forger.sign(body, issued_at=now())) == 401


async def test_when_a_webhook_is_replayed_later_then_it_is_refused_with_401():
    signer = a_signer()
    body = webhook_body(item_id="item-chase")
    hour_old = signer.sign(body, issued_at=now() - dt.timedelta(hours=1))

    assert post(api(FakePlaid(webhook_keys={signer.kid: signer.jwk()})), body, hour_old) == 401


async def test_when_plaid_cannot_hand_over_its_key_then_it_answers_503_so_plaid_retries():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys=PlaidError("INTERNAL_SERVER_ERROR", "try again"))
    body = webhook_body(item_id="item-chase")

    assert post(api(plaid), body, signer.sign(body, issued_at=now())) == 503


async def test_when_it_is_a_webhook_we_dont_act_on_then_it_answers_200():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk()})
    body = webhook_body("ITEM", "WEBHOOK_UPDATE_ACKNOWLEDGED", item_id="item-chase")

    assert post(api(plaid), body, signer.sign(body, issued_at=now())) == 200
    assert plaid.sync_cursors == []


@pytest.mark.neon
async def test_when_new_data_is_announced_then_it_answers_200_and_the_bank_is_synced(database, new_user):
    user, token_cipher, signer = await new_user(), cipher(), a_signer()
    item_id, account_id, transaction_id = ids()
    await link(FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])]), token_cipher, database, user)
    plaid = FakePlaid(
        webhook_keys={signer.kid: signer.jwk()},
        sync_pages=[page(added=[plaid_transaction(transaction_id, account_id=account_id)], cursor="c2")],
    )
    body = webhook_body(item_id=item_id)

    status = post(api(plaid, database=database, token_cipher=token_cipher), body, signer.sign(body, issued_at=now()))

    assert status == 200
    assert plaid.sync_cursors == ["c1"]
    assert (await ledger_of(database, user)).bank_links[0].last_synced_at is not None


@pytest.mark.neon
async def test_when_the_item_is_not_one_we_hold_then_it_still_answers_200(database):
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk()})
    body = webhook_body(item_id=f"item-gone-{uuid.uuid4().hex[:8]}")

    assert post(api(plaid, database=database), body, signer.sign(body, issued_at=now())) == 200
    assert plaid.sync_cursors == []


async def test_when_a_webhook_is_accepted_then_every_readers_rows_are_caught_up_after_it(monkeypatch):
    from moneythread.banks import routes as banks_routes

    kept_up = []

    async def keep_up(env, user_id):
        kept_up.append(user_id)

    monkeypatch.setattr(banks_routes, "keep_up", keep_up)
    signer = a_signer()
    body = webhook_body("ITEM", "WEBHOOK_UPDATE_ACKNOWLEDGED", item_id="item-chase")
    client = api(FakePlaid(webhook_keys={signer.kid: signer.jwk()}))

    assert post(client, body, None) == 401
    assert kept_up == []
    assert post(client, body, signer.sign(body, issued_at=now())) == 200
    assert kept_up == [None]
