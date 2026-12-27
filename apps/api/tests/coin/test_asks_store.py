"""How many questions he asked Coin today, against the real database."""
import asyncio
from datetime import date

import pytest

from moneythread.coin import asks_store

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

TODAY, TOMORROW = date(2026, 12, 27), date(2026, 12, 28)


async def ask(database, user, day=TODAY, limit=3) -> bool:
    return await database.run(lambda connection: asks_store.count_question(connection, user.id, day, limit))


async def test_when_he_asks_up_to_the_limit_then_each_goes_through_and_the_next_is_refused(database, new_user):
    william = await new_user()

    assert [await ask(database, william) for _ in range(5)] == [True, True, True, False, False]


async def test_when_the_next_day_comes_then_he_can_ask_again(database, new_user):
    william = await new_user()
    for _ in range(4):
        await ask(database, william)

    assert await ask(database, william, TOMORROW) is True


async def test_when_someone_else_used_theirs_up_then_his_are_untouched(database, new_user):
    william, ama = await new_user(), await new_user()
    for _ in range(4):
        await ask(database, ama)

    assert await ask(database, william) is True


async def test_when_questions_arrive_at_the_same_moment_then_no_more_than_the_limit_go_through(database, new_user):
    william = await new_user()

    answers = await asyncio.gather(*(ask(database, william) for _ in range(6)))

    assert sorted(answers) == [False, False, False, True, True, True]
