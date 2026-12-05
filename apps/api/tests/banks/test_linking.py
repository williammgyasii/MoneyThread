from decimal import Decimal

import pytest

from moneythread.banks.linking import sync_all, unlink_bank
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

    summary = await sync_all(plaid, token_cipher, database, user)

    assert summary.upserted == 1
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

    with pytest.raises(PlaidError) as refused:
        await sync_all(plaid, token_cipher, database, user)

    assert refused.value.code == "ITEM_LOGIN_REQUIRED"
    assert [t.account_id for t in (await transactions_of(database, user))] != []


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
