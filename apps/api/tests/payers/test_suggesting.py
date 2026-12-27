from datetime import date
from decimal import Decimal

import pytest

from moneythread.banks import sync_store
from moneythread.home.calendar import load_calendar
from moneythread.payers.models import PayerAnswer, Suggestion
from moneythread.payers.suggesting import answer, forget, load_answers, load_suggestions
from moneythread.planning import recurring_store
from moneythread.planning.recurring import load_recurring
from moneythread.transactions import transactions_store
from moneythread.transactions.models import TransactionQuery
from tests.builders import a_bank_link, a_stream_record, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

NORTH_HARBOR = "NORTH HARBOR HEA"
NORTH_HARBOR_ACH = "NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678 INDN:SAM ADDO CO ID:XXXXX1234 PPD"
BOTH_NAMES = ("NORTH HARBOR HEA", NORTH_HARBOR_ACH)


async def a_bank(database, user, *rows, streams=()):
    """A bank with one checking account holding `rows`, given as (bank text, merchant, amount, day[, detailed code])."""
    link = await a_bank_link(database, user, unique("payer"))
    account_id = unique("acct")
    upserts = [
        a_transaction(
            unique("t"), account_id, name=row[0], merchant_name=row[1], amount=Decimal(row[2]), date=row[3],
            category="TRANSFER_IN" if len(row) > 4 else "INCOME", category_detailed=row[4] if len(row) > 4 else "INCOME_WAGES",
        )
        for row in rows
    ]
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts)))
    if streams:
        records = [a_stream_record(unique("rs"), account_id, description=text) for text in streams]
        await database.run(lambda connection: recurring_store.replace_for_bank(connection, link.id, records))
    return link, account_id


async def his_split_pay(database, user):
    """North Harbor pays one paycheck into two banks, each bank writing it its own way."""
    await a_bank(database, user, (NORTH_HARBOR, None, "1200.00", date(2026, 12, 3)), streams=[NORTH_HARBOR])
    await a_bank(database, user, (NORTH_HARBOR_ACH, None, "400.00", date(2026, 12, 5)), streams=[NORTH_HARBOR_ACH])


async def names_on_transactions(database, user) -> list[str]:
    page = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery(page_size=50)))
    return [row.shown_name for row in page.transactions]


async def names_on_recurring(database, user) -> list[str]:
    return sorted(stream.shown_name for stream in (await load_recurring(database, user)).streams)


async def test_when_two_banks_name_one_payer_differently_then_he_is_asked_once_with_both_names(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)

    assert await load_suggestions(database, user) == [Suggestion(payer_key=NORTH_HARBOR, names=BOTH_NAMES)]


async def test_when_a_payer_always_has_one_name_then_nothing_is_asked(database, new_user):
    user = await new_user()
    await a_bank(database, user, ("CEDARLAB INC", None, "900.00", date(2026, 11, 25)), ("CEDARLAB INC", None, "900.00", date(2026, 12, 10)))

    assert await load_suggestions(database, user) == []


async def test_when_the_names_are_on_money_out_then_nothing_is_asked(database, new_user):
    user = await new_user()
    await a_bank(database, user, ("NETFLIX.COM", None, "-15.49", date(2026, 12, 1)), ("NETFLIX.COM DES:RECUR", None, "-15.49", date(2026, 11, 1)))

    assert await load_suggestions(database, user) == []


async def test_when_the_money_in_is_a_move_between_his_own_accounts_then_nothing_is_asked(database, new_user):
    user = await new_user()
    await a_bank(
        database, user,
        ("SOFI SAVINGS", None, "200.00", date(2026, 12, 1), "TRANSFER_IN_ACCOUNT_TRANSFER"),
        ("SOFI SAVINGS DES:TRANSFER ID:1", None, "50.00", date(2026, 12, 2), "TRANSFER_IN_ACCOUNT_TRANSFER"),
    )

    assert await load_suggestions(database, user) == []


async def test_when_he_says_yes_then_every_row_and_stream_shows_as_the_payer_and_he_isnt_asked_again(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)

    assert await answer(database, user, NORTH_HARBOR, same=True)

    assert await load_suggestions(database, user) == []
    assert await load_answers(database, user) == [PayerAnswer(payer_key=NORTH_HARBOR, names=BOTH_NAMES, same=True)]
    assert await names_on_transactions(database, user) == [NORTH_HARBOR, NORTH_HARBOR]
    assert await names_on_recurring(database, user) == [NORTH_HARBOR, NORTH_HARBOR]


async def test_when_he_says_no_then_the_names_stay_and_he_isnt_asked_again(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)

    assert await answer(database, user, NORTH_HARBOR, same=False)

    assert await load_suggestions(database, user) == []
    assert await load_answers(database, user) == [PayerAnswer(payer_key=NORTH_HARBOR, names=BOTH_NAMES, same=False)]
    assert await names_on_transactions(database, user) == [NORTH_HARBOR_ACH, NORTH_HARBOR]


async def test_when_he_changes_his_mind_then_the_last_answer_holds(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)

    await answer(database, user, NORTH_HARBOR, same=False)
    await answer(database, user, NORTH_HARBOR, same=True)

    assert [a.same for a in await load_answers(database, user)] == [True]


async def test_when_he_undoes_an_answer_then_the_old_names_come_back_and_he_is_asked_again(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)
    await answer(database, user, NORTH_HARBOR, same=True)

    assert await forget(database, user, NORTH_HARBOR)

    assert await load_answers(database, user) == []
    assert await load_suggestions(database, user) == [Suggestion(payer_key=NORTH_HARBOR, names=BOTH_NAMES)]
    assert await names_on_transactions(database, user) == [NORTH_HARBOR_ACH, NORTH_HARBOR]


async def test_when_a_new_spelling_of_a_payer_he_said_yes_to_comes_in_then_it_joins_without_asking(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)
    await answer(database, user, NORTH_HARBOR, same=True)

    await a_bank(database, user, ("North Harbor Hea  DES:BONUS", None, "100.00", date(2026, 12, 12)))

    assert await load_suggestions(database, user) == []
    assert await names_on_transactions(database, user) == [NORTH_HARBOR, NORTH_HARBOR, NORTH_HARBOR]


async def test_another_readers_key_cannot_be_answered_or_undone_and_his_answer_changes_nothing_for_them(database, new_user):
    william, stranger = await new_user(), await new_user()
    await his_split_pay(database, william)
    await his_split_pay(database, stranger)

    assert not await answer(database, stranger, "SOMEONE ELSES PAYER", same=True)
    assert not await forget(database, stranger, NORTH_HARBOR)
    await answer(database, william, NORTH_HARBOR, same=True)

    assert await load_suggestions(database, stranger) == [Suggestion(payer_key=NORTH_HARBOR, names=BOTH_NAMES)]
    assert await names_on_transactions(database, stranger) == [NORTH_HARBOR_ACH, NORTH_HARBOR]


async def test_when_he_said_yes_then_searching_the_payers_name_finds_every_bank_however_it_spaced_the_text(database, new_user):
    user = await new_user()
    await a_bank(database, user, (NORTH_HARBOR, None, "1200.00", date(2026, 12, 3)))
    await a_bank(database, user, ("NORTH  HARBOR  HEA DES:PAYROLL ID:1", None, "400.00", date(2026, 12, 5)))

    def found(connection):
        return transactions_store.list_page(connection, user.id, TransactionQuery(search="north harbor", page_size=50)).total

    before = await database.run(found)
    await answer(database, user, NORTH_HARBOR, same=True)

    assert (before, await database.run(found)) == (1, 2)


async def test_when_he_said_yes_then_homes_calendar_names_both_streams_as_the_payer(database, new_user):
    user = await new_user()
    await his_split_pay(database, user)

    await answer(database, user, NORTH_HARBOR, same=True)

    days = await load_calendar(database, user, date(2026, 12, 1), date(2026, 12, 13))
    assert {item.name for day in days for item in day.items if item.kind == "recurring"} == {NORTH_HARBOR}
