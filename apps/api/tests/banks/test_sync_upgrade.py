import pytest
from sqlalchemy import select, update

from moneythread.banks import bank_links_store
from moneythread.banks.models import InstitutionBranding
from moneythread.banks.plaid_client import PlaidError
from moneythread.banks.syncing import SYNC_VERSION, sync_bank_links
from moneythread.platform.tables import bank_links, transactions
from tests.builders import cipher, ids, link, page
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

BRANDED = InstitutionBranding(logo="iVBORw0KGgo=", primary_color="#1f8ad1", url="https://firstplatypus.com")


async def a_linked_bank(database, user, **plaid_answers):
    token_cipher = cipher()
    item_id, account_id, transaction_id = ids()
    first = page(added=[plaid_transaction(transaction_id, account_id=account_id)], accounts=[plaid_account(account_id)], cursor="c1")
    plaid = FakePlaid(item_id=item_id, sync_pages=[first], **plaid_answers)
    linked = await link(plaid, token_cipher, database, user)
    return linked.bank_link, token_cipher, account_id, transaction_id, plaid


async def reloaded(database, user, bank_link):
    return await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, bank_link.id))


async def mark_synced_by_an_older_version(database, bank_link):
    await database.run(lambda connection: connection.execute(update(bank_links).where(bank_links.c.id == bank_link.id).values(sync_version=0)))


async def stored(database, transaction_id):
    statement = select(transactions).where(transactions.c.plaid_transaction_id == transaction_id)
    return await database.run(lambda connection: connection.execute(statement).one())


async def test_when_a_bank_is_linked_then_it_is_on_the_current_sync_version_and_carries_on_from_its_cursor(database, new_user):
    user = await new_user()
    bank, token_cipher, *_ = await a_linked_bank(database, user)
    plaid = FakePlaid(sync_pages=[page(cursor="c2")])

    await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)

    assert (await reloaded(database, user, bank)).sync_version == SYNC_VERSION
    assert plaid.sync_cursors == ["c1"]


async def test_when_a_bank_was_synced_by_an_older_version_then_the_next_sync_starts_over_and_records_the_version(database, new_user):
    user = await new_user()
    bank, token_cipher, *_ = await a_linked_bank(database, user)
    await mark_synced_by_an_older_version(database, bank)
    plaid = FakePlaid(sync_pages=[page(cursor="c9"), page(cursor="c10")])

    await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)
    await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)

    assert plaid.sync_cursors == [None, "c9"]
    assert (await reloaded(database, user, bank)).sync_version == SYNC_VERSION


async def test_when_history_is_pulled_again_then_transactions_gain_their_details(database, new_user):
    user = await new_user()
    bank, token_cipher, account_id, transaction_id, _ = await a_linked_bank(database, user)
    await mark_synced_by_an_older_version(database, bank)
    detailed = plaid_transaction(
        transaction_id,
        account_id=account_id,
        payment_channel="in store",
        logo_url="https://plaid-merchant-logos.plaid.com/uber_1060.png",
        datetime="2026-11-30T18:04:00Z",
        location={"city": "San Francisco", "region": "CA"},
    )
    plaid = FakePlaid(sync_pages=[page(added=[detailed], accounts=[plaid_account(account_id)], cursor="c9")])

    await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)

    row = await stored(database, transaction_id)
    assert (row.payment_channel, row.logo_url) == ("in store", "https://plaid-merchant-logos.plaid.com/uber_1060.png")
    assert row.datetime is not None and row.location == {"city": "San Francisco", "region": "CA"}


async def test_when_a_bank_is_linked_then_its_logo_and_colour_are_kept_and_not_asked_for_again(database, new_user):
    user = await new_user()
    bank, token_cipher, _, _, linking_plaid = await a_linked_bank(database, user, institution=BRANDED)
    plaid = FakePlaid(sync_pages=[page(cursor="c2")], institution=BRANDED)

    await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)

    branded = await reloaded(database, user, bank)
    assert (branded.has_logo, branded.primary_color) == (True, "#1f8ad1")
    assert await database.run(lambda connection: bank_links_store.logo_for_user(connection, user.id, bank.id)) == "iVBORw0KGgo="
    assert (linking_plaid.institution_calls, plaid.institution_calls) == (["ins_109508"], [])


async def test_when_plaid_cannot_say_what_a_bank_looks_like_then_the_sync_still_succeeds_and_asks_again_next_time(database, new_user):
    user = await new_user()
    refused = PlaidError("INSTITUTION_NOT_RESPONDING", "try later")
    bank, token_cipher, _, _, linking_plaid = await a_linked_bank(database, user, institution=refused)
    plaid = FakePlaid(sync_pages=[page(cursor="c2")], institution=BRANDED)

    report = await sync_bank_links(plaid, token_cipher, database, [await reloaded(database, user, bank)], live_balances=True)

    assert report.failed == [] and linking_plaid.institution_calls == ["ins_109508"]
    assert plaid.institution_calls == ["ins_109508"]
    assert (await reloaded(database, user, bank)).has_logo
