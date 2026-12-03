import uuid
from datetime import date
from decimal import Decimal

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from moneythread.adapters import bank_links_store, ledger_store, users_store
from moneythread.adapters.tables import metadata
from moneythread.domain import AccountRecord, SyncChanges, TransactionRecord

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


def an_account(plaid_account_id: str, **overrides) -> AccountRecord:
    fields = {
        "plaid_account_id": plaid_account_id,
        "name": "Plaid Checking",
        "official_name": None,
        "mask": "0000",
        "type": "depository",
        "subtype": "checking",
        "current_balance": Decimal("110.00"),
        "available_balance": Decimal("100.00"),
        "iso_currency_code": "USD",
        **overrides,
    }
    return AccountRecord(**fields)


def a_transaction(plaid_transaction_id: str, plaid_account_id: str, **overrides) -> TransactionRecord:
    fields = {
        "plaid_transaction_id": plaid_transaction_id,
        "plaid_account_id": plaid_account_id,
        "date": date(2026, 11, 30),
        "authorized_date": None,
        "name": "Uber 063015 SF**POOL**",
        "merchant_name": "Uber",
        "amount": Decimal("-5.40"),
        "iso_currency_code": "USD",
        "category": "TRANSPORTATION",
        "category_detailed": "TRANSPORTATION_TAXIS_AND_RIDE_SHARES",
        "pending": False,
        **overrides,
    }
    return TransactionRecord(**fields)


def changes(accounts=(), upserts=(), removed_ids=(), cursor="cursor-1") -> SyncChanges:
    return SyncChanges(
        accounts=list(accounts), upserts=list(upserts), removed_ids=list(removed_ids), next_cursor=cursor
    )


async def a_bank_link(database, user, suffix: str):
    return await database.run(
        lambda connection: bank_links_store.add(
            connection,
            user_id=user.id,
            plaid_item_id=f"item-{suffix}",
            institution_id="ins_109508",
            institution_name="First Platypus Bank",
            access_token_encrypted="sealed",
        )
    )


def unique(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


async def test_when_the_migrations_have_run_then_the_schema_matches_the_tables(database):
    def diff(connection):
        return compare_metadata(MigrationContext.configure(connection), metadata)

    assert await database.run(diff) == []


async def test_when_every_bank_is_listed_then_it_includes_every_users_banks(database, new_user):
    first_user, second_user = await new_user(), await new_user()
    first = await a_bank_link(database, first_user, unique("all"))
    second = await a_bank_link(database, second_user, unique("all"))

    listed = await database.run(bank_links_store.list_all)

    assert {first.id, second.id} <= {bank_link.id for bank_link in listed}


async def test_when_the_same_email_signs_in_twice_then_it_is_the_same_user(database):
    email = f"{unique('same')}@example.com"

    first = await database.run(lambda connection: users_store.get_or_create(connection, email))
    second = await database.run(lambda connection: users_store.get_or_create(connection, email))

    assert first == second


async def test_when_a_sync_is_applied_then_accounts_and_transactions_are_listed(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("a"))
    account_id = unique("acct")
    sync = changes(
        accounts=[an_account(account_id)],
        upserts=[
            a_transaction(unique("t"), account_id, date=date(2026, 11, 29), amount=Decimal("2500.00"), name="Payroll"),
            a_transaction(unique("t"), account_id),
        ],
        cursor="cursor-after-first",
    )

    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, sync))

    listed_accounts = await database.run(lambda connection: ledger_store.list_accounts(connection, user.id))
    listed = await database.run(lambda connection: ledger_store.list_transactions(connection, user.id, limit=10))
    saved = await database.run(lambda connection: bank_links_store.get_for_user(connection, user.id, link.id))
    assert [(a.name, a.current_balance, a.institution_name) for a in listed_accounts] == [
        ("Plaid Checking", Decimal("110.00"), "First Platypus Bank")
    ]
    assert [(t.name, t.amount, t.account_name) for t in listed] == [
        ("Uber 063015 SF**POOL**", Decimal("-5.40"), "Plaid Checking"),
        ("Payroll", Decimal("2500.00"), "Plaid Checking"),
    ]
    assert saved is not None and saved.sync_cursor == "cursor-after-first" and saved.last_synced_at is not None


async def test_when_a_transaction_is_modified_then_it_is_updated_not_duplicated(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("b"))
    account_id, transaction_id = unique("acct"), unique("t")
    first = changes([an_account(account_id)], [a_transaction(transaction_id, account_id, pending=True)])
    later = changes([], [a_transaction(transaction_id, account_id, amount=Decimal("-6.10"))], cursor="cursor-2")

    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, first))
    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, later))

    listed = await database.run(lambda connection: ledger_store.list_transactions(connection, user.id, limit=10))
    assert [(t.amount, t.pending) for t in listed] == [(Decimal("-6.10"), False)]


async def test_when_a_transaction_is_removed_then_it_is_no_longer_listed(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("c"))
    account_id, kept, gone = unique("acct"), unique("t"), unique("t")
    first = changes([an_account(account_id)], [a_transaction(kept, account_id), a_transaction(gone, account_id)])

    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, first))
    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, changes(removed_ids=[gone])))

    listed = await database.run(lambda connection: ledger_store.list_transactions(connection, user.id, limit=10))
    assert len(listed) == 1


async def test_when_another_user_asks_then_they_see_none_of_it(database, new_user):
    owner, stranger = await new_user(), await new_user()
    link = await a_bank_link(database, owner, unique("d"))
    account_id = unique("acct")
    sync = changes([an_account(account_id)], [a_transaction(unique("t"), account_id)])
    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, sync))

    assert await database.run(lambda connection: ledger_store.list_accounts(connection, stranger.id)) == []
    assert await database.run(lambda connection: ledger_store.list_transactions(connection, stranger.id, limit=10)) == []
    assert await database.run(lambda connection: bank_links_store.get_for_user(connection, stranger.id, link.id)) is None


async def test_when_a_bank_link_is_deleted_then_its_accounts_and_transactions_go_with_it(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("e"))
    account_id = unique("acct")
    sync = changes([an_account(account_id)], [a_transaction(unique("t"), account_id)])
    await database.run(lambda connection: ledger_store.apply_sync(connection, link.id, sync))

    await database.run(lambda connection: bank_links_store.delete_link(connection, link.id))

    assert await database.run(lambda connection: ledger_store.list_accounts(connection, user.id)) == []
    assert await database.run(lambda connection: ledger_store.list_transactions(connection, user.id, limit=10)) == []
