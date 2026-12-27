from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select

from moneythread.banks import sync_store
from moneythread.planning import recurring_store
from moneythread.platform.tables import recurring_streams, transactions
from tests.builders import a_bank_link, a_stream_record, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

NORTH_HARBOR_ACH = "NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678 INDN:SAM ADDO CO ID:XXXXX1234 PPD"


async def keys_of(database, plaid_ids):
    rows = await database.run(
        lambda connection: connection.execute(
            select(transactions.c.plaid_transaction_id, transactions.c.payer_key).where(transactions.c.plaid_transaction_id.in_(plaid_ids))
        ).all()
    )
    return dict(rows)


async def test_when_a_sync_saves_a_row_then_it_keeps_who_sent_it_cleaned_from_the_banks_text(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("payer"))
    account_id, pay_id = unique("acct"), unique("t")
    pay = a_transaction(pay_id, account_id, name=NORTH_HARBOR_ACH, merchant_name=None, amount=Decimal("1200.00"), date=date(2026, 12, 5))

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [pay])))

    assert await keys_of(database, [pay_id]) == {pay_id: "NORTH HARBOR HEA"}


async def test_when_plaid_sends_the_row_again_with_new_text_then_its_key_follows(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("payer"))
    account_id, pay_id = unique("acct"), unique("t")
    pending = a_transaction(pay_id, account_id, name="CEDARLAB  PENDING", merchant_name=None, amount=Decimal("900.00"), date=date(2026, 12, 10))
    posted = a_transaction(pay_id, account_id, name="CEDARLAB INC", merchant_name=None, amount=Decimal("900.00"), date=date(2026, 12, 10))

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [pending])))
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [posted])))

    assert await keys_of(database, [pay_id]) == {pay_id: "CEDARLAB INC"}


async def test_when_a_banks_streams_are_saved_then_each_keeps_who_it_is_from_its_description(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("payer"))
    account_id = unique("acct")
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)])))
    stream = a_stream_record(unique("rs"), account_id, description=NORTH_HARBOR_ACH)

    await database.run(lambda connection: recurring_store.replace_for_bank(connection, link.id, [stream]))

    keys = await database.run(
        lambda connection: connection.execute(
            select(recurring_streams.c.payer_key).where(recurring_streams.c.plaid_stream_id == stream.plaid_stream_id)
        ).scalars().all()
    )
    assert keys == ["NORTH HARBOR HEA"]
