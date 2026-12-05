import pytest

from moneythread.platform import users_store

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


def seen_at(database, user):
    return database.run(lambda connection: users_store.transactions_seen_at(connection, user.id))


def record_visit(database, user):
    return database.run(lambda connection: users_store.record_transactions_visit(connection, user.id))


async def test_when_the_reader_has_never_opened_transactions_then_there_is_no_last_visit(database, new_user):
    user = await new_user()

    assert await seen_at(database, user) is None


async def test_when_a_visit_is_recorded_then_it_is_the_last_visit_and_a_later_one_moves_it(database, new_user):
    user = await new_user()

    await record_visit(database, user)
    first = await seen_at(database, user)
    await record_visit(database, user)

    assert first is not None and await seen_at(database, user) > first


async def test_when_someone_else_records_a_visit_then_the_readers_last_visit_stays(database, new_user):
    reader, stranger = await new_user(), await new_user()
    await record_visit(database, reader)
    before = await seen_at(database, reader)

    await record_visit(database, stranger)

    assert await seen_at(database, reader) == before


async def test_when_the_reader_has_not_picked_where_history_starts_then_it_has_no_start(database, new_user):
    user = await new_user()

    assert await database.run(lambda connection: users_store.history_starts_on(connection, user.id)) is None
