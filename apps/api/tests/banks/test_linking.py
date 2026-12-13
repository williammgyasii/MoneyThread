from decimal import Decimal

import pytest

from moneythread.banks.linking import NotSynced, create_reconnect_token, sync_all, unlink_bank
from moneythread.banks.plaid_client import PlaidError
from tests.builders import cipher, ids, ledger_of, link, page, transactions_of
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def test_when_a_bank_is_linked_then_its_accounts_and_transactions_are_listed(database, new_user):
    user = await new_user()
    item_id, account_id, transaction_id = ids()
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[
            page(
                added=[plaid_transaction(transaction_id, account_id=account_id, amount=12.5)],
                accounts=[plaid_account(account_id)],
            )
        ],
    )

    linked = await link(plaid, cipher(), database, user)

    assert (linked.sync.accounts, linked.sync.upserted) == (1, 1)
    assert linked.bank_link.last_synced_at is not None
    loaded = await ledger_of(database, user)
    assert [a.name for a in loaded.accounts] == ["Plaid Checking"]
    assert [t.amount for t in await transactions_of(database, user)] == [Decimal("-12.50")]


async def test_when_a_bank_is_linked_then_the_access_token_is_stored_encrypted(database, new_user):
    user = await new_user()
    item_id, account_id, _ = ids()
    token_cipher = cipher()
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])])

    linked = await link(plaid, token_cipher, database, user)

    sealed = linked.bank_link.access_token_encrypted
    assert "access-for-public-sandbox-1" not in sealed
    assert token_cipher.decrypt(sealed) == "access-for-public-sandbox-1"


async def test_when_plaid_is_not_ready_after_linking_then_it_waits_for_the_first_data(database, new_user):
    user = await new_user()
    item_id, account_id, transaction_id = ids()
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[
            page(cursor="", status="NOT_READY"),
            page(cursor="c1", status="INITIAL_UPDATE_COMPLETE"),
            page(
                added=[plaid_transaction(transaction_id, account_id=account_id)],
                accounts=[plaid_account(account_id)],
                cursor="c2",
            ),
        ],
    )

    linked = await link(plaid, cipher(), database, user)

    assert linked.sync.upserted == 1
    assert plaid.sync_cursors == [None, None, None]


async def test_when_the_bank_is_refreshed_then_the_sync_continues_from_the_saved_cursor(database, new_user):
    user = await new_user()
    item_id, account_id, transaction_id = ids()
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[
            page(added=[plaid_transaction(transaction_id, account_id=account_id)], accounts=[plaid_account(account_id)], cursor="c1"),
            page(added=[plaid_transaction(f"{transaction_id}-new", account_id=account_id)], cursor="c2"),
        ],
    )
    token_cipher = cipher()
    await link(plaid, token_cipher, database, user)

    refreshed = await sync_all(plaid, token_cipher, database, user)

    assert refreshed.total.upserted == 1
    assert plaid.sync_cursors == [None, "c1"]
    assert len((await transactions_of(database, user))) == 2


async def test_when_one_of_my_banks_fails_on_refresh_then_the_others_still_sync_and_refresh_says_so(database, new_user):
    user = await new_user()
    token_cipher = cipher()
    broken_item, broken_account, _ = ids()
    working_item, working_account, working_transaction = ids()
    await link(FakePlaid(item_id=broken_item, sync_pages=[page(accounts=[plaid_account(broken_account)])]), token_cipher, database, user)
    await link(FakePlaid(item_id=working_item, sync_pages=[page(accounts=[plaid_account(working_account)])]), token_cipher, database, user)
    plaid = FakePlaid(
        sync_pages=[
            PlaidError("ITEM_LOGIN_REQUIRED", "the login details of this item have changed"),
            page(added=[plaid_transaction(working_transaction, account_id=working_account)], cursor="c2"),
        ]
    )

    refreshed = await sync_all(plaid, token_cipher, database, user)

    broken = next(bank for bank in (await ledger_of(database, user)).bank_links if bank.plaid_item_id == broken_item)
    assert refreshed.total.upserted == 1
    assert refreshed.not_synced == [NotSynced(bank_link_id=broken.id, institution_name=broken.institution_name, needs_login=True)]
    assert [t.account_id for t in (await transactions_of(database, user))] != []


async def test_when_a_bank_fails_on_refresh_for_another_reason_then_it_is_named_without_asking_for_its_login(database, new_user):
    user = await new_user()
    token_cipher = cipher()
    item_id, account_id, _ = ids()
    linked = await link(FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])]), token_cipher, database, user)

    refreshed = await sync_all(FakePlaid(sync_pages=[PlaidError("INSTITUTION_DOWN", "the bank is down")]), token_cipher, database, user)

    assert refreshed.not_synced == [NotSynced(bank_link_id=linked.bank_link.id, institution_name=linked.bank_link.institution_name, needs_login=False)]


async def test_when_he_reconnects_a_bank_then_the_link_token_is_made_for_that_banks_access_token(database, new_user):
    user = await new_user()
    token_cipher = cipher()
    item_id, account_id, _ = ids()
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])])
    linked = await link(plaid, token_cipher, database, user)

    token = await create_reconnect_token(plaid, token_cipher, database, user, linked.bank_link.id)

    assert token == "link-update-for-access-for-public-sandbox-1"


async def test_when_someone_else_asks_to_reconnect_a_bank_then_there_is_no_token(database, new_user):
    owner, stranger = await new_user(), await new_user()
    token_cipher = cipher()
    item_id, account_id, _ = ids()
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])])
    linked = await link(plaid, token_cipher, database, owner)

    assert await create_reconnect_token(plaid, token_cipher, database, stranger, linked.bank_link.id) is None


async def test_when_a_bank_is_unlinked_then_plaid_forgets_it_and_its_data_is_gone(database, new_user):
    user = await new_user()
    item_id, account_id, transaction_id = ids()
    token_cipher = cipher()
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[page(added=[plaid_transaction(transaction_id, account_id=account_id)], accounts=[plaid_account(account_id)])],
    )
    linked = await link(plaid, token_cipher, database, user)

    assert await unlink_bank(plaid, token_cipher, database, user, linked.bank_link.id) is True

    assert plaid.removed_tokens == ["access-for-public-sandbox-1"]
    loaded = await ledger_of(database, user)
    assert (loaded.bank_links, loaded.accounts, await transactions_of(database, user)) == ([], [], [])


async def test_when_someone_else_unlinks_my_bank_then_nothing_happens(database, new_user):
    owner, stranger = await new_user(), await new_user()
    item_id, account_id, _ = ids()
    token_cipher = cipher()
    plaid = FakePlaid(item_id=item_id, sync_pages=[page(accounts=[plaid_account(account_id)])])
    linked = await link(plaid, token_cipher, database, owner)

    assert await unlink_bank(plaid, token_cipher, database, stranger, linked.bank_link.id) is False

    assert plaid.removed_tokens == []
    assert len((await ledger_of(database, owner)).bank_links) == 1


async def test_when_plaid_already_forgot_the_bank_then_unlinking_still_deletes_it(database, new_user):
    user = await new_user()
    item_id, account_id, _ = ids()
    token_cipher = cipher()
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[page(accounts=[plaid_account(account_id)])],
        remove_error=PlaidError("ITEM_NOT_FOUND", "the item you requested cannot be found"),
    )
    linked = await link(plaid, token_cipher, database, user)

    assert await unlink_bank(plaid, token_cipher, database, user, linked.bank_link.id) is True
    assert (await ledger_of(database, user)).bank_links == []
