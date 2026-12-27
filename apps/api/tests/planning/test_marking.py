"""Marking a transaction as recurring, against the real database."""
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from moneythread.banks import sync_store
from moneythread.home.calendar import load_calendar
from moneythread.planning import recurring, recurring_store
from moneythread.transactions import notes, transactions_store
from moneythread.transactions.models import TransactionQuery
from tests.builders import a_bank_link, a_stream_record, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

DEC_25, JAN_25 = date(2026, 12, 25), date(2027, 1, 25)


async def a_bank(database, user, *rows, streams=(), **fields):
    """A bank with one account holding `rows`, given as (merchant, amount, day); returns our ids for them, in order."""
    link = await a_bank_link(database, user, unique("mark"))
    account_id = unique("acct")
    upserts = [
        a_transaction(unique("t"), account_id, name=f"{merchant.upper()} 0{i}", merchant_name=merchant, amount=Decimal(amount), date=day, **fields)
        for i, (merchant, amount, day) in enumerate(rows)
    ]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts)))
    if streams:
        records = [a_stream_record(unique("rs"), account_id, **stream) for stream in streams]
        await database.run(lambda connection: recurring_store.replace_for_bank(connection, link.id, records))
    page = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery(page_size=50)))
    ours = {(row.merchant_name, row.amount, row.date): row.id for row in page.transactions}
    return [ours[(merchant, Decimal(amount), day)] for merchant, amount, day in rows]


async def marked(database, user, transaction_id, frequency="MONTHLY", purpose=None) -> UUID:
    mark_id = await recurring.mark(database, user, transaction_id, frequency, purpose)
    assert mark_id is not None
    return mark_id


async def names(database, user) -> tuple[list[str], list[str]]:
    page = await recurring.load_recurring(database, user)
    return [s.shown_name for s in page.streams], [s.shown_name for s in page.hidden]


async def test_when_he_marks_learnhub_then_it_is_recurring_and_on_the_calendars(database, new_user):
    user = await new_user()
    [learnhub] = await a_bank(database, user, ("Learnhub", "-49.00", DEC_25))

    mark_id = await marked(database, user, learnhub, "MONTHLY", "For my sister")

    page = await recurring.load_recurring(database, user)
    assert [(s.id, s.shown_name, s.purpose, s.predicted_next_date) for s in page.streams] == [(mark_id, "Learnhub", "For my sister", JAN_25)]
    assert page.monthly_out == Decimal("-49.00")
    december = await load_calendar(database, user, date(2026, 12, 1), today=date(2026, 12, 27))
    january = await load_calendar(database, user, date(2027, 1, 1), today=date(2026, 12, 27))
    assert [(d.date, i.state, i.transaction_id) for d in december for i in d.items] == [(DEC_25, "paid", learnhub)]
    assert [(d.date, i.state, i.amount) for d in january for i in d.items] == [(JAN_25, "upcoming", Decimal("-49.00"))]


async def test_when_the_row_is_filed_as_a_transfer_then_it_is_still_recurring(database, new_user):
    user = await new_user()
    [sent] = await a_bank(database, user, ("TapTap Send", "-100.00", DEC_25), category="TRANSFER_OUT", category_detailed="TRANSFER_OUT_SAVINGS")

    await recurring.mark(database, user, sent, "MONTHLY", None)

    assert (await names(database, user))[0] == ["TapTap Send"]


async def test_when_the_row_isnt_his_or_is_deleted_or_unknown_then_nothing_is_saved(database, new_user):
    his, other = await new_user(), await new_user()
    [learnhub] = await a_bank(database, his, ("Learnhub", "-49.00", DEC_25))

    assert await recurring.mark(database, other, learnhub, "MONTHLY", None) is None
    assert await recurring.mark(database, his, uuid4(), "MONTHLY", None) is None
    await notes.save_deleted(database, his, learnhub, True)
    assert await recurring.mark(database, his, learnhub, "MONTHLY", None) is None
    assert await names(database, his) == ([], [])


async def test_when_the_next_payment_lands_in_another_bank_with_another_amount_then_it_joins(database, new_user):
    user = await new_user()
    [google] = await a_bank(database, user, ("Google", "-12.00", DEC_25))
    await recurring.mark(database, user, google, "MONTHLY", None)

    await a_bank(database, user, ("Google", "-15.00", JAN_25), ("Google", "30.00", date(2027, 1, 26)), ("Netflix", "-15.00", JAN_25))

    [stream] = (await recurring.load_recurring(database, user)).streams
    assert (stream.average_amount, stream.last_date) == (Decimal("-13.50"), JAN_25)


async def test_when_plaid_spots_it_too_then_it_is_listed_once_and_not_asked_about(database, new_user):
    user = await new_user()
    outflow = {"direction": "outflow", "average_amount": Decimal("-49.00"), "last_amount": Decimal("-49.00"), "frequency": "MONTHLY", "status": "EARLY_DETECTION"}
    [learnhub] = await a_bank(
        database, user, ("Learnhub", "-49.00", DEC_25),
        streams=[{**outflow, "description": "LEARNHUB 00", "merchant_name": "Learnhub"}, {**outflow, "description": "NETFLIX", "merchant_name": "Netflix"}],
    )

    await recurring.mark(database, user, learnhub, "MONTHLY", None)

    page = await recurring.load_recurring(database, user)
    assert sorted((s.shown_name, s.yours, s.ask) for s in page.streams) == [("Learnhub", True, False), ("Netflix", False, True)]


async def test_when_he_stops_it_then_it_is_hidden_and_show_again_brings_it_back(database, new_user):
    user = await new_user()
    [learnhub] = await a_bank(database, user, ("Learnhub", "-49.00", DEC_25))
    mark_id = await marked(database, user, learnhub, "MONTHLY", None)

    assert await recurring.answer(database, user, mark_id, False, cancelled=True)
    [hidden] = (await recurring.load_recurring(database, user)).hidden
    assert (await names(database, user))[0] == [] and hidden.cancelled
    assert (await load_calendar(database, user, date(2027, 1, 1), today=date(2026, 12, 27))) == []

    assert await recurring.answer(database, user, mark_id, True)
    assert await names(database, user) == (["Learnhub"], [])


async def test_when_he_marks_the_same_name_again_then_it_changes_the_one_he_has(database, new_user):
    user = await new_user()
    [december, january] = await a_bank(database, user, ("Learnhub", "-49.00", DEC_25), ("Learnhub", "-49.00", JAN_25))
    first = await marked(database, user, december, "MONTHLY", None)

    assert await recurring.mark(database, user, january, "ANNUALLY", "For my sister") == first

    [stream] = (await recurring.load_recurring(database, user)).streams
    assert (stream.frequency, stream.purpose, stream.last_date) == ("ANNUALLY", "For my sister", DEC_25)


async def test_when_he_marks_a_stopped_one_again_then_it_starts_over_from_that_row(database, new_user):
    user = await new_user()
    [december, june] = await a_bank(database, user, ("Learnhub", "-49.00", DEC_25), ("Learnhub", "-59.00", date(2027, 6, 10)))
    mark_id = await marked(database, user, december, "MONTHLY", None)
    await recurring.answer(database, user, mark_id, False, cancelled=True)

    await recurring.mark(database, user, june, "MONTHLY", None)

    [stream] = (await recurring.load_recurring(database, user)).streams
    assert (stream.average_amount, stream.last_date, stream.cancelled) == (Decimal("-59.00"), date(2027, 6, 10), False)


async def test_when_he_removes_it_then_it_is_as_if_he_never_marked_it_and_only_he_can(database, new_user):
    his, other = await new_user(), await new_user()
    [learnhub] = await a_bank(database, his, ("Learnhub", "-49.00", DEC_25))
    mark_id = await marked(database, his, learnhub, "MONTHLY", None)

    assert not await recurring.answer(database, other, mark_id, False)
    assert not await recurring.unmark(database, other, mark_id)
    assert await recurring.unmark(database, his, mark_id)
    assert await names(database, his) == ([], [])


async def test_when_he_opens_its_related_transactions_then_every_payment_with_the_name_is_listed(database, new_user):
    his, other = await new_user(), await new_user()
    [learnhub, extra, _] = await a_bank(
        database, his, ("Learnhub", "-49.00", DEC_25), ("Learnhub", "-20.00", date(2027, 1, 6)), ("Netflix", "-15.49", DEC_25)
    )
    await a_bank(database, other, ("Learnhub", "-49.00", DEC_25))
    mark_id = await marked(database, his, learnhub, "MONTHLY", None)

    async def related(user):
        query = TransactionQuery(page_size=50, stream_id=mark_id)
        return {row.id for row in (await database.run(lambda connection: transactions_store.list_page(connection, user.id, query))).transactions}

    assert await related(his) == {learnhub, extra}
    assert await related(other) == set()


async def test_when_the_marked_row_was_pending_and_posts_a_day_earlier_then_it_is_still_the_first_payment(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("mark"))
    account_id, pending, posted = unique("acct"), unique("t"), unique("t")

    async def sync(upserts, removed=()):
        await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts, removed)))

    await sync([a_transaction(pending, account_id, merchant_name="Learnhub", date=DEC_25, pending=True)])
    [row] = (await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery(page_size=50)))).transactions
    await marked(database, user, row.id)
    await sync([a_transaction(posted, account_id, merchant_name="Learnhub", date=date(2026, 12, 24))], [pending])

    [stream] = (await recurring.load_recurring(database, user)).streams
    assert stream.last_date == date(2026, 12, 24)
