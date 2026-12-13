import pytest

from moneythread.banks import sync_store
from moneythread.meaning import catching_up, embeddings_store
from moneythread.meaning.catching_up import CaughtUp
from moneythread.platform.vectorize import IndexUnavailable
from tests.ai_fakes import FakeIndex, FakeModel
from tests.builders import a_bank_link, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def a_bank_with(database, user, *names: str):
    """One account holding a row per name; returns the bank and its Plaid ids by name."""
    link = await a_bank_link(database, user, unique("catch"))
    account_id = unique("acct")
    plaid_ids = {name: unique("t") for name in names}
    upserts = [a_transaction(plaid_ids[name], account_id, name=name, merchant_name=None) for name in names]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts)))
    return link, account_id, plaid_ids


def stale(database, user, index):
    return database.run(lambda connection: embeddings_store.stale_rows(connection, user.id, index.name, limit=1000))


async def test_when_his_rows_were_never_embedded_then_catch_up_embeds_each_into_the_index_under_his_id(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, "UBER *TRIP", "LYFT RIDE")
    model, index = FakeModel(), FakeIndex()

    embedded = await catching_up.catch_up(database, model, index, user.id)

    assert embedded == CaughtUp(embedded=2, dropped=0)
    assert sorted(model.embedded[0]) == ["title: LYFT RIDE | text: none", "title: UBER *TRIP | text: none"]
    assert {vector.user_id for vector in index.vectors.values()} == {user.id}
    assert await stale(database, user, index) == []


async def test_when_nothing_changed_since_then_catch_up_calls_no_model(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, "UBER *TRIP")
    model, index = FakeModel(), FakeIndex()
    await catching_up.catch_up(database, model, index, user.id)

    assert await catching_up.catch_up(database, model, index, user.id) == CaughtUp(embedded=0, dropped=0)
    assert len(model.embedded) == 1 and index.upserts == 1


async def test_when_there_are_more_rows_than_a_batch_then_they_go_in_batches_up_to_the_runs_limit(database, new_user, monkeypatch):
    monkeypatch.setattr(catching_up, "BATCH", 2)
    monkeypatch.setattr(catching_up, "MOST_PER_RUN", 3)
    user = await new_user()
    await a_bank_with(database, user, "A ROW", "B ROW", "C ROW", "D ROW")
    model, index = FakeModel(), FakeIndex()

    assert await catching_up.catch_up(database, model, index, user.id) == CaughtUp(embedded=3, dropped=0)
    assert [len(batch) for batch in model.embedded] == [2, 1]
    assert len(await stale(database, user, index)) == 1


async def test_when_the_index_fails_then_nothing_is_marked_embedded_and_the_next_run_tries_again(database, new_user):
    user = await new_user()
    await a_bank_with(database, user, "UBER *TRIP")
    model = FakeModel()

    with pytest.raises(IndexUnavailable):
        await catching_up.catch_up(database, model, FakeIndex(down=True), user.id)

    assert len(await stale(database, user, FakeIndex())) == 1
    assert await catching_up.catch_up(database, model, FakeIndex(), user.id) == CaughtUp(embedded=1, dropped=0)


async def test_when_plaid_removed_an_embedded_row_then_catch_up_drops_its_vector_then_forgets_it(database, new_user):
    user = await new_user()
    link, account_id, plaid_ids = await a_bank_with(database, user, "UBER *TRIP", "LYFT RIDE")
    model, index = FakeModel(), FakeIndex()
    await catching_up.catch_up(database, model, index, user.id)
    [uber_id] = [vector.id for vector in index.vectors.values() if vector.id in await ids_named(database, user, "UBER *TRIP")]

    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], removed_ids=[plaid_ids["UBER *TRIP"]]))
    )
    assert await catching_up.catch_up(database, model, index, user.id) == CaughtUp(embedded=0, dropped=1)

    assert uber_id in index.deleted and uber_id not in index.vectors
    assert uber_id not in await database.run(lambda connection: embeddings_store.left_behind(connection, index.name, limit=1000))


async def ids_named(database, user, name):
    texts = await database.run(lambda connection: embeddings_store.stale_rows(connection, user.id, "never-used", limit=1000))
    return {row.id for row in texts if row.title == name}
