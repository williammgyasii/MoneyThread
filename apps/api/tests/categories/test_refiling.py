import pytest
from sqlalchemy import func, select

from moneythread.banks.linking import sync_all
from moneythread.categories import categories_store
from moneythread.categories.refiling import refile
from moneythread.categories.starter import STARTER
from moneythread.platform.tables import categories
from moneythread.transactions import transactions_store
from tests.builders import cipher, ids, link, page, transactions_of
from tests.plaid_fakes import FakePlaid, plaid_account, plaid_transaction

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def a_linked_user(database, new_user, *rows, more_pages=()):
    user = await new_user()
    item_id, account_id, transaction_id = ids()
    added = rows or (plaid_transaction(transaction_id),)
    plaid = FakePlaid(
        item_id=item_id,
        sync_pages=[
            page(added=[{**row, "account_id": account_id} for row in added], accounts=[plaid_account(account_id)]),
            *[page(added=[{**row, "account_id": account_id} for row in more], cursor=f"c{n + 2}") for n, more in enumerate(more_pages)],
        ],
    )
    token_cipher = cipher()
    await link(plaid, token_cipher, database, user)
    return user, plaid, token_cipher


async def category_named(database, user, name):
    listed = await database.run(lambda connection: categories_store.list_categories(connection, user.id))
    return next(category for category in listed if category.name == name)


async def test_when_a_bank_is_linked_then_its_rows_are_filed_by_plaids_code_in_the_short_list(database, new_user):
    user, _, _ = await a_linked_user(database, new_user)

    [row] = await transactions_of(database, user)

    transport = await category_named(database, user, "Transport")
    assert (row.filed.id, row.category_set_by, row.rule_clash) == (transport.id, "plaid", None)


async def test_when_rows_are_refiled_again_then_the_starter_list_is_added_once_and_nothing_changes(database, new_user):
    user, _, _ = await a_linked_user(database, new_user)

    changed = await database.run(lambda connection: refile(connection, user.id))

    count = select(func.count()).where(categories.c.user_id == user.id)
    assert await database.run(lambda connection: connection.execute(count).scalar_one()) == len(STARTER)
    assert changed == 0


async def test_when_a_rule_matches_then_it_files_the_row_and_a_second_match_is_flagged(database, new_user):
    user, _, _ = await a_linked_user(database, new_user)
    family = await category_named(database, user, "Family and gifts")
    work = await category_named(database, user, "Bills and subscriptions")
    first = await database.run(
        lambda connection: categories_store.add_rule(connection, user.id, field="merchant", match="is", value="uber", category_id=family.id)
    )

    await database.run(lambda connection: refile(connection, user.id))
    [row] = await transactions_of(database, user)
    assert (row.filed.id, row.category_set_by, row.rule_clash) == (family.id, "rule", None)

    second = await database.run(
        lambda connection: categories_store.add_rule(connection, user.id, field="description", match="contains", value="POOL", category_id=work.id)
    )
    await database.run(lambda connection: refile(connection, user.id))
    [row] = await transactions_of(database, user)
    assert (row.filed.id, row.rule_clash) == (family.id, (first.id, second.id))


async def test_when_the_reader_picked_a_category_then_rules_refiling_and_the_next_sync_keep_it(database, new_user):
    _, _, transaction_id = ids()
    first = plaid_transaction(transaction_id)
    user, plaid, token_cipher = await a_linked_user(database, new_user, first, more_pages=[[{**first, "name": "UBER *TRIP"}]])
    picked = await category_named(database, user, "Eating out")
    [row] = await transactions_of(database, user)
    await database.run(lambda connection: transactions_store.pick_category(connection, user.id, row.id, picked.id))
    other = await category_named(database, user, "Bills and subscriptions")
    await database.run(
        lambda connection: categories_store.add_rule(connection, user.id, field="merchant", match="is", value="Uber", category_id=other.id)
    )

    await database.run(lambda connection: refile(connection, user.id))
    await sync_all(plaid, token_cipher, database, user)

    [row] = await transactions_of(database, user)
    assert (row.name, row.filed.id, row.category_set_by) == ("UBER *TRIP", picked.id, "you")


async def test_when_a_pick_is_handed_back_then_the_row_is_filed_again(database, new_user):
    user, _, _ = await a_linked_user(database, new_user)
    picked = await category_named(database, user, "Eating out")
    [row] = await transactions_of(database, user)
    await database.run(lambda connection: transactions_store.pick_category(connection, user.id, row.id, picked.id))

    await database.run(lambda connection: transactions_store.pick_category(connection, user.id, row.id, None))
    await database.run(lambda connection: refile(connection, user.id))

    [row] = await transactions_of(database, user)
    transport = await category_named(database, user, "Transport")
    assert (row.filed.id, row.category_set_by) == (transport.id, "plaid")
