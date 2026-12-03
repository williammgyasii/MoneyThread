import pytest

from moneythread.adapters.plaid_client import PlaidError
from moneythread.services.syncing import sync_bank_links
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction
from tests.test_linking_service import cipher, ids, ledger_of, link, page

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def linked_bank(token_cipher, database, user):
    item_id, account_id, _ = ids()
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])])
    linked = await link(plaid, token_cipher, database, user)
    return linked.bank_link, account_id


async def test_when_the_schedule_runs_then_every_users_banks_are_synced(database, new_user):
    first_user, second_user = await new_user(), await new_user()
    token_cipher = cipher()
    first_bank, first_account = await linked_bank(token_cipher, database, first_user)
    second_bank, second_account = await linked_bank(token_cipher, database, second_user)
    plaid = FakePlaid(
        sync_pages=[
            page(added=[plaid_transaction(f"{first_account}-t", account_id=first_account)], cursor="c2"),
            page(added=[plaid_transaction(f"{second_account}-t", account_id=second_account)], cursor="c2"),
        ]
    )

    report = await sync_bank_links(plaid, token_cipher, database, [first_bank, second_bank])

    assert report.synced == [first_bank.id, second_bank.id]
    assert report.failed == []
    assert report.total.upserted == 2
    assert len((await ledger_of(database, first_user)).transactions) == 1
    assert len((await ledger_of(database, second_user)).transactions) == 1


async def test_when_one_bank_fails_then_the_others_still_sync_and_the_failure_is_named(database, new_user):
    user = await new_user()
    token_cipher = cipher()
    broken_bank, _ = await linked_bank(token_cipher, database, user)
    working_bank, working_account = await linked_bank(token_cipher, database, user)
    plaid = FakePlaid(
        sync_pages=[
            PlaidError("ITEM_LOGIN_REQUIRED", "the login details of this item have changed"),
            page(added=[plaid_transaction(f"{working_account}-t", account_id=working_account)], cursor="c2"),
        ]
    )

    report = await sync_bank_links(plaid, token_cipher, database, [broken_bank, working_bank])

    assert report.synced == [working_bank.id]
    assert report.failed == [(broken_bank.id, "ITEM_LOGIN_REQUIRED")]
    banks = {bank.id: bank for bank in (await ledger_of(database, user)).bank_links}
    assert banks[broken_bank.id].last_synced_at == broken_bank.last_synced_at
    before, after = working_bank.last_synced_at, banks[working_bank.id].last_synced_at
    assert before is not None and after is not None and after > before


async def test_when_no_banks_are_linked_then_plaid_is_never_called(database):
    plaid = FakePlaid()

    report = await sync_bank_links(plaid, cipher(), database, [])

    assert (report.synced, report.failed, plaid.sync_cursors) == ([], [], [])
