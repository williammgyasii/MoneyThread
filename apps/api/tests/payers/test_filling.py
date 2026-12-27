from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select, update

from moneythread.banks import sync_store
from moneythread.payers import payers_store
from moneythread.planning import recurring_store
from moneythread.platform.tables import accounts, recurring_streams, transactions
from tests.builders import a_bank_link, a_stream_record, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]

NORTH_HARBOR_ACH = "NORTH HARBOR HEA DES:PAYROLL ID:XXXXX5678"


async def rows_saved_before_payers(database, user):
    """Two rows and a stream as migration 0016 found them: with no payer key."""
    link = await a_bank_link(database, user, unique("fill"))
    account_id = unique("acct")
    upserts = [
        a_transaction(unique("t"), account_id, name=NORTH_HARBOR_ACH, merchant_name=None, amount=Decimal("400.00"), date=date(2026, 12, 5)),
        a_transaction(unique("t"), account_id, name="Uber 063015", amount=Decimal("-5.40"), date=date(2026, 12, 4)),
    ]

    def save(connection):
        sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], upserts))
        recurring_store.replace_for_bank(connection, link.id, [a_stream_record(unique("rs"), account_id, description=NORTH_HARBOR_ACH)])
        theirs = select(accounts.c.id).where(accounts.c.bank_link_id == link.id).scalar_subquery()
        connection.execute(update(transactions).where(transactions.c.account_id.in_(theirs)).values(payer_key=None))
        connection.execute(update(recurring_streams).where(recurring_streams.c.account_id.in_(theirs)).values(payer_key=None))
        return theirs

    return await database.run(save)


async def test_when_rows_have_no_key_then_each_gets_it_from_the_banks_text_and_a_second_run_writes_nothing(database, new_user):
    user = await new_user()
    theirs = await rows_saved_before_payers(database, user)

    first = await database.run(payers_store.fill_missing_keys)
    second = await database.run(payers_store.fill_missing_keys)

    keys = await database.run(
        lambda connection: (
            sorted(connection.execute(select(transactions.c.payer_key).where(transactions.c.account_id.in_(theirs))).scalars()),
            list(connection.execute(select(recurring_streams.c.payer_key).where(recurring_streams.c.account_id.in_(theirs))).scalars()),
        )
    )
    assert first == (2, 1) and second == (0, 0)
    assert keys == (["NORTH HARBOR HEA", "UBER 063015"], ["NORTH HARBOR HEA"])
