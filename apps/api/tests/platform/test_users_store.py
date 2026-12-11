import pytest

from moneythread.platform import users_store

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


async def test_when_the_reader_has_not_picked_where_history_starts_then_it_has_no_start(database, new_user):
    user = await new_user()

    assert await database.run(lambda connection: users_store.history_starts_on(connection, user.id)) is None
