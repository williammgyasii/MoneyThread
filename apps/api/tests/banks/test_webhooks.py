import datetime as dt
import uuid

import pytest
from sqlalchemy import select

from moneythread.banks import webhooks
from moneythread.banks.plaid_client import PlaidError
from moneythread.banks.webhook_verification import WebhookRejected
from moneythread.banks.webhooks import Webhook, WebhookOutcome
from moneythread.platform.tables import transactions
from tests.builders import cipher, ids, ledger_of, link, page
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction
from tests.webhook_signing import WebhookSigner, webhook_body

pytestmark = pytest.mark.anyio

NOW = dt.datetime(2026, 12, 5, 10, 41, tzinfo=dt.UTC)


def a_signer() -> WebhookSigner:
    # A key id of its own, so the key cache never carries one test's key into another.
    return WebhookSigner(kid=f"key-{uuid.uuid4().hex[:8]}")


async def test_when_a_signed_webhook_arrives_then_what_it_says_comes_back():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk()})
    body = webhook_body(item_id="item-chase")

    webhook = await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)

    assert webhook == Webhook(type="TRANSACTIONS", code="SYNC_UPDATES_AVAILABLE", item_id="item-chase")


async def test_when_there_is_no_signature_then_it_is_rejected_without_asking_plaid():
    plaid = FakePlaid()

    with pytest.raises(WebhookRejected):
        await webhooks.accept(plaid, body=webhook_body(item_id="item-chase"), verification=None, now=NOW)
    assert plaid.webhook_key_calls == []


async def test_when_the_key_id_is_unknown_to_plaid_then_it_is_rejected():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={})
    body = webhook_body(item_id="item-chase")

    with pytest.raises(WebhookRejected):
        await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)


async def test_when_plaid_cannot_hand_over_its_key_then_the_failure_is_plaids():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys=PlaidError("INTERNAL_SERVER_ERROR", "try again"))
    body = webhook_body(item_id="item-chase")

    with pytest.raises(PlaidError):
        await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)


async def test_when_the_signed_body_is_not_a_webhook_then_it_is_rejected():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk()})
    body = b"not json"

    with pytest.raises(WebhookRejected):
        await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)


async def test_when_two_webhooks_share_a_key_then_plaid_is_asked_for_it_once():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk()})
    body = webhook_body(item_id="item-chase")

    for _ in range(2):
        await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)

    assert plaid.webhook_key_calls == [signer.kid]


async def test_when_a_new_key_signs_then_plaid_is_asked_for_that_one_too():
    first, second = a_signer(), a_signer()
    plaid = FakePlaid(webhook_keys={first.kid: first.jwk(), second.kid: second.jwk()})
    body = webhook_body(item_id="item-chase")

    await webhooks.accept(plaid, body=body, verification=first.sign(body, issued_at=NOW), now=NOW)
    await webhooks.accept(plaid, body=body, verification=second.sign(body, issued_at=NOW), now=NOW)

    assert plaid.webhook_key_calls == [first.kid, second.kid]


async def test_when_the_cached_key_has_expired_then_it_is_fetched_again_and_refused_if_still_expired():
    signer = a_signer()
    plaid = FakePlaid(webhook_keys={signer.kid: signer.jwk(expired_at=int(NOW.timestamp()) - 60)})
    body = webhook_body(item_id="item-chase")

    for _ in range(2):
        with pytest.raises(WebhookRejected, match="expired"):
            await webhooks.accept(plaid, body=body, verification=signer.sign(body, issued_at=NOW), now=NOW)

    assert plaid.webhook_key_calls == [signer.kid, signer.kid]


@pytest.mark.neon
async def test_when_new_data_is_announced_for_a_bank_then_only_that_bank_is_synced_without_a_charged_live_balance(database, new_user):
    user, token_cipher = await new_user(), cipher()
    chase_item, chase_account, _ = ids()
    other_item, other_account, _ = ids()
    chase = (await link(FakePlaid(item_id=chase_item, sync_pages=[page(accounts=[plaid_account(chase_account)])]), token_cipher, database, user)).bank_link
    other = (await link(FakePlaid(item_id=other_item, sync_pages=[page(accounts=[plaid_account(other_account)])]), token_cipher, database, user)).bank_link
    plaid = FakePlaid(sync_pages=[page(added=[plaid_transaction(f"{chase_account}-coffee", account_id=chase_account)], cursor="c2")])

    outcome = await webhooks.act(plaid, token_cipher, database, Webhook("TRANSACTIONS", "SYNC_UPDATES_AVAILABLE", chase_item))

    assert outcome == WebhookOutcome.SYNCED
    assert plaid.sync_cursors == ["c1"]
    assert plaid.balance_calls == 0
    banks = {bank.id: bank for bank in (await ledger_of(database, user)).bank_links}
    before, after = chase.last_synced_at, banks[chase.id].last_synced_at
    assert before is not None and after is not None and after > before
    assert banks[other.id].last_synced_at == other.last_synced_at


@pytest.mark.neon
async def test_when_the_item_is_not_one_we_hold_then_nothing_is_synced(database):
    plaid = FakePlaid()

    outcome = await webhooks.act(plaid, cipher(), database, Webhook("TRANSACTIONS", "SYNC_UPDATES_AVAILABLE", f"item-gone-{uuid.uuid4().hex[:8]}"))

    assert outcome == WebhookOutcome.UNKNOWN_ITEM
    assert plaid.sync_cursors == []


@pytest.mark.parametrize(
    ("webhook_type", "code"),
    [("ITEM", "ERROR"), ("ITEM", "WEBHOOK_UPDATE_ACKNOWLEDGED"), ("TRANSACTIONS", "RECURRING_TRANSACTIONS_UPDATE")],
)
async def test_when_it_is_any_other_webhook_then_it_is_only_acknowledged(webhook_type, code):
    plaid = FakePlaid()

    outcome = await webhooks.act(plaid, cipher(), None, Webhook(webhook_type, code, "item-chase"))  # type: ignore[arg-type]

    assert outcome == WebhookOutcome.IGNORED
    assert plaid.sync_cursors == []


@pytest.mark.neon
async def test_when_the_banks_sync_fails_then_the_outcome_says_so(database, new_user):
    user, token_cipher = await new_user(), cipher()
    item_id, account_id, _ = ids()
    await link(FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])]), token_cipher, database, user)
    plaid = FakePlaid(sync_pages=[PlaidError("ITEM_LOGIN_REQUIRED", "the login details of this item have changed")])

    outcome = await webhooks.act(plaid, token_cipher, database, Webhook("TRANSACTIONS", "SYNC_UPDATES_AVAILABLE", item_id))

    assert outcome == WebhookOutcome.FAILED


@pytest.mark.neon
async def test_when_the_same_webhook_comes_twice_then_the_second_changes_no_row(database, new_user):
    user, token_cipher = await new_user(), cipher()
    item_id, account_id, transaction_id = ids()
    await link(FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])]), token_cipher, database, user)
    coffee = plaid_transaction(transaction_id, account_id=account_id)
    plaid = FakePlaid(sync_pages=[page(added=[coffee], cursor="c2"), page(added=[coffee], cursor="c2")])
    webhook = Webhook("TRANSACTIONS", "SYNC_UPDATES_AVAILABLE", item_id)

    async def changed_at():
        query = select(transactions.c.updated_at).where(transactions.c.plaid_transaction_id == transaction_id)
        return await database.run(lambda connection: connection.execute(query).scalar_one())

    await webhooks.act(plaid, token_cipher, database, webhook)
    first = await changed_at()
    await webhooks.act(plaid, token_cipher, database, webhook)

    assert await changed_at() == first


@pytest.mark.neon
async def test_when_every_bank_is_pointed_at_the_address_then_each_gets_it_with_its_own_token(database, new_user):
    user, token_cipher = await new_user(), cipher()
    first_item, first_account, _ = ids()
    second_item, second_account, _ = ids()
    first = (await link(FakePlaid(item_id=first_item, sync_pages=[page(accounts=[plaid_account(first_account)])]), token_cipher, database, user)).bank_link
    second = (await link(FakePlaid(item_id=second_item, sync_pages=[page(accounts=[plaid_account(second_account)])]), token_cipher, database, user)).bank_link
    plaid = FakePlaid()

    report = await webhooks.point_banks_at(plaid, token_cipher, [first, second], "https://app.moneythread.org/api/plaid/webhook")

    assert report.updated == 2 and report.failed == []
    assert plaid.webhooks_set == [
        (token_cipher.decrypt(first.access_token_encrypted), "https://app.moneythread.org/api/plaid/webhook"),
        (token_cipher.decrypt(second.access_token_encrypted), "https://app.moneythread.org/api/plaid/webhook"),
    ]


async def test_when_plaid_refuses_one_bank_then_the_others_still_get_the_address():
    class RefusesFirst(FakePlaid):
        async def update_item_webhook(self, access_token: str, webhook_url: str) -> None:
            if not self.webhooks_set and access_token == "token-1":
                raise PlaidError("ITEM_LOGIN_REQUIRED", "login changed")
            await super().update_item_webhook(access_token, webhook_url)

    token_cipher = cipher()
    links = [_a_link(token_cipher, "token-1"), _a_link(token_cipher, "token-2")]
    plaid = RefusesFirst()

    report = await webhooks.point_banks_at(plaid, token_cipher, links, "https://example.test/hook")

    assert report.updated == 1
    assert report.failed == [(links[0].id, "ITEM_LOGIN_REQUIRED")]


def _a_link(token_cipher, access_token: str):
    from moneythread.banks.models import BankLink

    return BankLink(
        id=uuid.uuid4(), user_id=uuid.uuid4(), plaid_item_id=f"item-{access_token}", institution_name="Bank",
        access_token_encrypted=token_cipher.encrypt(access_token), sync_cursor=None, last_synced_at=None,
        institution_id=None, has_logo=False, primary_color=None, branding_checked_at=None, sync_version=1,
        plaid_checked_at=None,
    )
