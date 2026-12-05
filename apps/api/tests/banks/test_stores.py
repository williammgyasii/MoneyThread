from datetime import date
from decimal import Decimal

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
import pytest
from sqlalchemy import select

from moneythread.accounts import accounts_store
from moneythread.banks import bank_links_store, sync_store
from moneythread.platform import users_store
from moneythread.platform.tables import accounts, metadata, transactions
from moneythread.transactions import transactions_store
from moneythread.transactions.models import TransactionQuery
from tests.builders import a_bank_link, a_transaction, an_account, changes, unique

pytestmark = [pytest.mark.neon, pytest.mark.anyio]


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


async def test_when_a_bank_is_looked_up_by_its_plaid_item_then_that_link_comes_back(database, new_user):
    user = await new_user()
    suffix = unique("by-item")
    linked = await a_bank_link(database, user, suffix)

    found = await database.run(lambda connection: bank_links_store.by_item_id(connection, f"item-{suffix}"))
    missing = await database.run(lambda connection: bank_links_store.by_item_id(connection, "item-nobody-holds"))

    assert found is not None and found.id == linked.id
    assert missing is None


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

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, sync))

    listed_accounts = await database.run(lambda connection: accounts_store.list_accounts(connection, user.id))
    listed = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery()).transactions)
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

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, first))
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, later))

    listed = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery()).transactions)
    assert [(t.amount, t.pending) for t in listed] == [(Decimal("-6.10"), False)]


async def test_when_a_transaction_gains_details_then_they_replace_what_was_kept(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("b"))
    account_id, transaction_id = unique("acct"), unique("t")
    first = changes([an_account(account_id)], [a_transaction(transaction_id, account_id)])
    later = changes([], [a_transaction(transaction_id, account_id, payment_channel="online", counterparties=[{"name": "Uber"}])])

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, first))
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, later))

    stored = await database.run(
        lambda connection: connection.execute(
            select(transactions.c.payment_channel, transactions.c.counterparties).where(
                transactions.c.plaid_transaction_id == transaction_id
            )
        ).one()
    )
    assert tuple(stored) == ("online", [{"name": "Uber"}])


async def test_when_a_transaction_has_no_place_or_counterparties_then_they_are_kept_as_nothing(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("b"))
    account_id, transaction_id = unique("acct"), unique("t")
    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [a_transaction(transaction_id, account_id)]))
    )

    is_null = await database.run(
        lambda connection: connection.execute(
            select(
                transactions.c.location.is_(None), transactions.c.payment_meta.is_(None), transactions.c.counterparties.is_(None)
            ).where(transactions.c.plaid_transaction_id == transaction_id)
        ).one()
    )
    assert tuple(is_null) == (True, True, True)


async def test_when_a_sync_brings_more_rows_than_one_write_holds_then_every_row_is_kept(database, new_user, monkeypatch):
    monkeypatch.setattr(sync_store, "UPSERT_BATCH", 2)
    user = await new_user()
    link = await a_bank_link(database, user, unique("b"))
    account_id = unique("acct")
    many = [a_transaction(unique("t"), account_id) for _ in range(5)]

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], many)))

    page = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery()))
    assert page.total == 5


async def test_when_a_transaction_is_removed_then_it_is_no_longer_listed(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("c"))
    account_id, kept, gone = unique("acct"), unique("t"), unique("t")
    first = changes([an_account(account_id)], [a_transaction(kept, account_id), a_transaction(gone, account_id)])

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, first))
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes(removed_ids=[gone])))

    listed = await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery()).transactions)
    assert len(listed) == 1


async def test_when_another_user_asks_then_they_see_none_of_it(database, new_user):
    owner, stranger = await new_user(), await new_user()
    link = await a_bank_link(database, owner, unique("d"))
    account_id = unique("acct")
    sync = changes([an_account(account_id)], [a_transaction(unique("t"), account_id)])
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, sync))

    assert await database.run(lambda connection: accounts_store.list_accounts(connection, stranger.id)) == []
    assert await database.run(lambda connection: transactions_store.list_page(connection, stranger.id, TransactionQuery()).transactions) == []
    assert await database.run(lambda connection: bank_links_store.get_for_user(connection, stranger.id, link.id)) is None


async def test_when_a_bank_link_is_deleted_then_its_accounts_and_transactions_go_with_it(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("e"))
    account_id = unique("acct")
    sync = changes([an_account(account_id)], [a_transaction(unique("t"), account_id)])
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, sync))

    await database.run(lambda connection: bank_links_store.delete_link(connection, link.id))

    assert await database.run(lambda connection: accounts_store.list_accounts(connection, user.id)) == []
    assert await database.run(lambda connection: transactions_store.list_page(connection, user.id, TransactionQuery()).transactions) == []


def stamps(database, transaction_id):
    """When the row was first seen and last changed."""
    return database.run(
        lambda connection: connection.execute(
            select(transactions.c.first_seen_at, transactions.c.updated_at).where(transactions.c.plaid_transaction_id == transaction_id)
        ).one()
    )


async def test_when_a_transaction_first_arrives_then_it_remembers_when(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("seen"))
    account_id, transaction_id = unique("acct"), unique("t")

    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [a_transaction(transaction_id, account_id)]))
    )

    first_seen, updated = await stamps(database, transaction_id)
    assert first_seen is not None and first_seen == updated


async def test_when_a_transaction_comes_again_changed_then_it_keeps_when_it_was_first_seen_and_moves_when_it_changed(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("seen"))
    account_id, transaction_id = unique("acct"), unique("t")
    await database.run(
        lambda connection: sync_store.apply_sync(
            connection, link.id, changes([an_account(account_id)], [a_transaction(transaction_id, account_id, pending=True)])
        )
    )
    first_seen, first_updated = await stamps(database, transaction_id)

    await database.run(
        lambda connection: sync_store.apply_sync(connection, link.id, changes([], [a_transaction(transaction_id, account_id, pending=False)]))
    )

    seen_again, updated = await stamps(database, transaction_id)
    assert seen_again == first_seen and updated > first_updated


async def test_when_a_transaction_comes_again_unchanged_then_its_changed_time_stays(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("seen"))
    account_id, transaction_id = unique("acct"), unique("t")
    same = a_transaction(transaction_id, account_id, location={"city": "Austin"}, counterparties=[{"name": "Uber"}])
    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], [same])))
    before = await stamps(database, transaction_id)

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([], [same])))

    assert await stamps(database, transaction_id) == before


NOV_23 = date(2026, 11, 23)


def stored_ids(database, account_id):
    return database.run(
        lambda connection: set(
            connection.execute(
                select(transactions.c.plaid_transaction_id)
                .join(accounts, accounts.c.id == transactions.c.account_id)
                .where(accounts.c.plaid_account_id == account_id)
            ).scalars()
        )
    )


async def test_when_history_starts_on_a_day_then_rows_plaid_sends_from_before_it_are_not_kept(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("cut"))
    account_id = unique("acct")
    before, on, after = unique("t"), unique("t"), unique("t")
    sent = [
        a_transaction(before, account_id, date=date(2026, 11, 22)),
        a_transaction(on, account_id, date=NOV_23),
        a_transaction(after, account_id, date=date(2026, 12, 1)),
    ]

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes([an_account(account_id)], sent), keep_from=NOV_23))

    assert await stored_ids(database, account_id) == {on, after}


async def test_when_history_starts_on_a_day_then_rows_already_kept_from_before_it_go_and_other_banks_keep_theirs(database, new_user):
    user = await new_user()
    link, other = await a_bank_link(database, user, unique("cut")), await a_bank_link(database, user, unique("other"))
    account_id, other_account_id = unique("acct"), unique("acct")
    old, recent, others_old = unique("t"), unique("t"), unique("t")
    await database.run(
        lambda connection: sync_store.apply_sync(
            connection,
            link.id,
            changes([an_account(account_id)], [a_transaction(old, account_id, date=date(2025, 5, 20)), a_transaction(recent, account_id, date=NOV_23)]),
        )
    )
    await database.run(
        lambda connection: sync_store.apply_sync(
            connection, other.id, changes([an_account(other_account_id)], [a_transaction(others_old, other_account_id, date=date(2025, 5, 20))])
        )
    )

    await database.run(lambda connection: sync_store.apply_sync(connection, link.id, changes(), keep_from=NOV_23))

    assert await stored_ids(database, account_id) == {recent}
    assert await stored_ids(database, other_account_id) == {others_old}


async def test_when_history_has_no_start_then_every_row_is_kept(database, new_user):
    user = await new_user()
    link = await a_bank_link(database, user, unique("cut"))
    account_id, old = unique("acct"), unique("t")

    await database.run(
        lambda connection: sync_store.apply_sync(
            connection, link.id, changes([an_account(account_id)], [a_transaction(old, account_id, date=date(2025, 5, 20))]), keep_from=None
        )
    )

    assert await stored_ids(database, account_id) == {old}
