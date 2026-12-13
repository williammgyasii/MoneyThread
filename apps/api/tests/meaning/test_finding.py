from datetime import date
from decimal import Decimal

import pytest

from moneythread.banks import sync_store
from moneythread.meaning import catching_up
from moneythread.meaning.finding import JUDGE_MODEL, find_similar
from moneythread.transactions import transactions_store
from moneythread.transactions.models import TransactionQuery
from tests.ai_fakes import FakeIndex, FakeModel
from tests.builders import a_bank_link, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

# Rides point one way, streaming another: what the real model does with meaning, by hand.
MEANINGS = {"rides": [1.0, 0.0, 0.0], "uber": [1.0, 0.0, 0.0], "UBER": [0.95, 0.05, 0.0], "LYFT": [0.9, 0.1, 0.0], "NETFLIX": [0.0, 1.0, 0.0]}
ROWS = [("UBER *TRIP", date(2026, 12, 3)), ("LYFT RIDE", date(2026, 11, 20)), ("NETFLIX.COM", date(2026, 12, 2))]


async def his_embedded_rows(database, user, index, rows=ROWS):
    link = await a_bank_link(database, user, unique("find"))
    account_id = unique("acct")
    upserts = [a_transaction(unique("t"), account_id, name=name, merchant_name=None, date=day, amount=Decimal("-9.00")) for name, day in rows]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts)))
    await catching_up.catch_up(database, FakeModel(MEANINGS), index, user.id)


def names(rows):
    return [row.name for row in rows]


async def test_when_he_searches_rides_then_the_judge_reads_the_nearest_first_and_what_it_picks_comes_back_in_its_order(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)
    model = FakeModel(MEANINGS, replies=["[2, 1]"])

    found = await find_similar(database, model, index, user, TransactionQuery(search="rides"))

    assert names(found) == ["LYFT RIDE", "UBER *TRIP"]
    assert model.embedded == [["task: search result | query: rides"]]
    listing = model.chats[0][1]["content"]
    assert listing.index("1. UBER *TRIP") < listing.index("2. LYFT RIDE") < listing.index("3. NETFLIX.COM")
    assert JUDGE_MODEL == "@cf/openai/gpt-oss-120b"


async def test_when_the_letters_already_found_a_row_then_the_judge_never_sees_it(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)
    model = FakeModel(MEANINGS, replies=["[1]"])

    found = await find_similar(database, model, index, user, TransactionQuery(search="uber"))

    assert "UBER" not in model.chats[0][1]["content"]
    assert names(found) == ["LYFT RIDE"]


async def test_when_the_page_shows_one_month_then_similar_keeps_to_it(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)
    model = FakeModel(MEANINGS, replies=["[1]"])

    found = await find_similar(database, model, index, user, TransactionQuery(search="rides", months=(date(2026, 12, 1),)))

    assert names(found) == ["UBER *TRIP"]
    assert "LYFT" not in model.chats[0][1]["content"]


async def test_when_he_deleted_a_row_then_similar_never_shows_it(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)
    page = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery(search="lyft")))
    await database.run(lambda connection: transactions_store.save_deleted(connection, user.id, page.transactions[0].id, True))

    found = await find_similar(database, FakeModel(MEANINGS, replies=["[1, 2, 3]"]), index, user, TransactionQuery(search="rides"))

    assert "LYFT RIDE" not in names(found)


async def test_when_another_reader_has_a_ride_then_his_search_never_reaches_it(database, new_user):
    william, ama, index = await new_user(), await new_user(), FakeIndex()
    await his_embedded_rows(database, william, index, [("NETFLIX.COM", date(2026, 12, 2))])
    await his_embedded_rows(database, ama, index, [("UBER *TRIP", date(2026, 12, 3))])
    model = FakeModel(MEANINGS, replies=["[1]"])

    found = await find_similar(database, model, index, william, TransactionQuery(search="rides"))

    assert "UBER" not in model.chats[0][1]["content"]
    assert names(found) == ["NETFLIX.COM"]


async def test_when_the_judge_picks_none_then_similar_is_empty(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)

    assert await find_similar(database, FakeModel(MEANINGS, replies=["[]"]), index, user, TransactionQuery(search="medicine")) == []


async def test_when_the_judge_writes_no_readable_list_then_similar_is_empty(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)

    assert await find_similar(database, FakeModel(MEANINGS, replies=["Probably the Uber one"]), index, user, TransactionQuery(search="rides")) == []


async def test_when_the_model_is_down_then_similar_is_empty(database, new_user):
    user, index = await new_user(), FakeIndex()
    await his_embedded_rows(database, user, index)

    assert await find_similar(database, FakeModel(down=True), index, user, TransactionQuery(search="rides")) == []


async def test_when_the_index_is_down_then_similar_is_empty(database, new_user):
    user = await new_user()

    assert await find_similar(database, FakeModel(MEANINGS), FakeIndex(down=True), user, TransactionQuery(search="rides")) == []


async def test_when_the_search_is_under_3_letters_then_no_model_is_called(database, new_user):
    user, model = await new_user(), FakeModel(MEANINGS)

    assert await find_similar(database, model, FakeIndex(), user, TransactionQuery(search=" ub ")) == []
    assert model.embedded == [] and model.chats == []


async def test_when_nothing_of_his_is_near_then_the_judge_is_not_asked(database, new_user):
    user, model = await new_user(), FakeModel(MEANINGS)

    assert await find_similar(database, model, FakeIndex(), user, TransactionQuery(search="rides")) == []
    assert model.chats == []
