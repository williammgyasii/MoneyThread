import pytest

from moneythread.banks import sync_store
from moneythread.categories import categories_store
from moneythread.categories.refiling import refile
from moneythread.meaning import embeddings_store
from moneythread.transactions import transactions_store
from tests.builders import a_bank_link, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

LOCAL = "moneythread-transactions-local"
PROD = "moneythread-transactions"


async def a_row(database, user, **overrides):
    """One of the reader's rows, filed in his categories; returns its id."""
    link = await a_bank_link(database, user, unique("mean"))
    account_id, plaid_id = unique("acct"), unique("t")

    def write(connection):
        sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [a_transaction(plaid_id, account_id, **overrides)]))
        refile(connection, user.id)
        [row] = [row for row in transactions_store.list_rows_to_file(connection, user.id)]
        return row.id

    return await database.run(write)


def stale(database, user, index=LOCAL):
    return database.run(lambda connection: embeddings_store.stale_rows(connection, user.id, index, limit=200))


def embedded(database, rows, index=LOCAL):
    return database.run(lambda connection: embeddings_store.save_embedded(connection, rows, index))


async def test_when_a_row_was_never_embedded_then_it_is_stale_with_its_name_and_the_words_about_it(database, new_user):
    user = await new_user()
    row_id = await a_row(database, user, name="UBER *TRIP", merchant_name="Uber")

    [row] = await stale(database, user)

    assert (row.id, row.user_id, row.title) == (row_id, user.id, "UBER *TRIP")
    assert row.details == "Uber; Transport"
    assert row.text == "UBER *TRIP; Uber; Transport"


async def test_when_the_merchant_is_just_the_name_again_then_it_is_left_out(database, new_user):
    user = await new_user()
    await a_row(database, user, name="Netflix", merchant_name="NETFLIX", category="ENTERTAINMENT", category_detailed="ENTERTAINMENT_TV_AND_MOVIES")

    [row] = await stale(database, user)

    assert row.details == "Entertainment"


async def test_when_there_is_no_merchant_then_the_first_counterparty_with_another_name_stands_in(database, new_user):
    user = await new_user()
    parties = [{"name": "AMZN Mktp", "type": "marketplace"}, {"name": "Amazon", "type": "marketplace"}]
    await a_row(
        database, user, name="AMZN Mktp US*2K4", merchant_name=None, counterparties=parties,
        category="GENERAL_MERCHANDISE", category_detailed="GENERAL_MERCHANDISE_ONLINE_MARKETPLACES",
    )

    [row] = await stale(database, user)

    assert row.details.startswith("AMZN Mktp; ")


async def test_when_there_is_a_merchant_then_no_counterparty_is_added(database, new_user):
    user = await new_user()
    await a_row(database, user, name="SQ *BLUE BOTTLE", merchant_name="Blue Bottle Coffee", counterparties=[{"name": "Square", "type": "payment_terminal"}])

    [row] = await stale(database, user)

    assert "Square" not in row.text


async def test_when_a_row_was_embedded_with_the_same_text_then_it_is_not_stale(database, new_user):
    user = await new_user()
    await a_row(database, user)
    await embedded(database, await stale(database, user))

    assert await stale(database, user) == []


async def test_when_his_note_changes_then_the_row_is_stale_again_with_the_note(database, new_user):
    user = await new_user()
    row_id = await a_row(database, user, name="UBER *TRIP", merchant_name="Uber")
    await embedded(database, await stale(database, user))

    await database.run(lambda connection: transactions_store.save_note(connection, user.id, row_id, "airport with Ama"))

    [row] = await stale(database, user)
    assert row.text == "UBER *TRIP; Uber; Transport; note: airport with Ama"


async def test_when_his_category_is_renamed_then_every_row_in_it_is_stale_again(database, new_user):
    user = await new_user()
    await a_row(database, user, name="UBER *TRIP", merchant_name="Uber")
    await embedded(database, await stale(database, user))
    transport = next(c for c in await database.run(lambda connection: categories_store.list_categories(connection, user.id)) if c.name == "Transport")

    await database.run(lambda connection: categories_store.change_category(connection, transport.id, {"name": "Rides"}))

    [row] = await stale(database, user)
    assert row.details == "Uber; Rides"


async def test_when_plaid_sends_a_new_merchant_name_then_the_row_is_stale_again(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("mean"))
    account_id, plaid_id = unique("acct"), unique("t")
    first = a_transaction(plaid_id, account_id, name="TST* SHAKE SHACK", merchant_name=None)
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [first])))
    await embedded(database, await stale(database, user))

    renamed = a_transaction(plaid_id, account_id, name="TST* SHAKE SHACK", merchant_name="Shake Shack")
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [renamed])))

    [row] = await stale(database, user)
    assert row.details.startswith("Shake Shack")


async def test_when_a_row_was_embedded_only_into_another_index_then_it_is_still_stale_for_this_one(database, new_user):
    user = await new_user()
    await a_row(database, user)
    await embedded(database, await stale(database, user, PROD), PROD)

    assert len(await stale(database, user, LOCAL)) == 1
    assert await stale(database, user, PROD) == []


async def test_when_another_reader_has_rows_then_they_never_come_with_this_readers(database, new_user):
    william, ama = await new_user(), await new_user()
    await a_row(database, william, name="UBER *TRIP")
    await a_row(database, ama, name="LYFT RIDE")

    assert [row.title for row in await stale(database, william)] == ["UBER *TRIP"]


async def test_when_texts_are_asked_for_by_id_then_only_the_readers_rows_come_back_as_the_models_read_them(database, new_user):
    william, ama = await new_user(), await new_user()
    uber = await a_row(database, william, name="UBER *TRIP", merchant_name="Uber")
    lyft = await a_row(database, ama, name="LYFT RIDE")

    texts = await database.run(lambda connection: embeddings_store.texts_of(connection, william.id, [uber, lyft]))

    assert {row_id: row.text for row_id, row in texts.items()} == {uber: "UBER *TRIP; Uber; Transport"}


async def test_when_plaid_removes_an_embedded_row_then_its_entry_is_left_behind_until_forgotten(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("mean"))
    account_id, plaid_id = unique("acct"), unique("t")
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [a_transaction(plaid_id, account_id)])))
    [row] = await stale(database, user)
    await embedded(database, [row])

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], removed_ids=[plaid_id])))

    left = await database.run(lambda connection: embeddings_store.left_behind(connection, LOCAL, limit=10_000))
    assert row.id in left
    assert row.id not in await database.run(lambda connection: embeddings_store.left_behind(connection, PROD, limit=10_000))
    await database.run(lambda connection: embeddings_store.forget(connection, [row.id], LOCAL))
    assert row.id not in await database.run(lambda connection: embeddings_store.left_behind(connection, LOCAL, limit=10_000))


async def test_when_no_reader_is_named_then_every_readers_stale_rows_come_up_to_the_limit(database, new_user):
    william, ama = await new_user(), await new_user()
    await a_row(database, william, name="UBER *TRIP")
    await a_row(database, ama, name="LYFT RIDE")

    every = await database.run(lambda connection: embeddings_store.stale_rows(connection, None, LOCAL, limit=10_000))
    one = await database.run(lambda connection: embeddings_store.stale_rows(connection, None, LOCAL, limit=1))

    assert {william.id, ama.id} <= {row.user_id for row in every}
    assert len(one) == 1
