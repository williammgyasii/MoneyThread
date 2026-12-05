from dataclasses import asdict
import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, Connection, Date, case, cast, delete, func, literal_column, select, update
from sqlalchemy.dialects.postgresql import insert

from moneythread.adapters.tables import accounts, bank_links, transactions
from moneythread.domain import AccountRecord, AccountView, SyncChanges, TransactionView


def account_ids_for_bank(connection: Connection, bank_link_id: UUID) -> dict[str, UUID]:
    """Our account ids by Plaid's, for one bank."""
    return {
        row.plaid_account_id: row.id
        for row in connection.execute(
            select(accounts.c.plaid_account_id, accounts.c.id).where(accounts.c.bank_link_id == bank_link_id)
        )
    }


def apply_sync(connection: Connection, bank_link_id: UUID, changes: SyncChanges) -> None:
    """Applies one sync's changes and moves the link's cursor, in the caller's transaction."""
    save_accounts(connection, bank_link_id, changes.accounts, live=False)
    account_ids = account_ids_for_bank(connection, bank_link_id)
    _upsert_transactions(connection, account_ids, changes)
    if changes.removed_ids and account_ids:
        connection.execute(
            delete(transactions).where(
                transactions.c.plaid_transaction_id.in_(changes.removed_ids),
                transactions.c.account_id.in_(account_ids.values()),
            )
        )
    connection.execute(
        update(bank_links)
        .where(bank_links.c.id == bank_link_id)
        .values(sync_cursor=changes.next_cursor, last_synced_at=func.now())
    )


def save_accounts(connection: Connection, bank_link_id: UUID, records: list[AccountRecord], *, live: bool) -> None:
    """Adds or updates the bank's accounts; `live` balances were asked of the bank just now and get the time."""
    if not records:
        return
    balance_as_of = func.now() if live else None
    statement = insert(accounts).values(
        [{**asdict(account), "bank_link_id": bank_link_id, "balance_as_of": balance_as_of} for account in records]
    )
    excluded = statement.excluded
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[accounts.c.plaid_account_id],
            set_={
                "name": excluded.name,
                "official_name": excluded.official_name,
                "mask": excluded.mask,
                "type": excluded.type,
                "subtype": excluded.subtype,
                "current_balance": excluded.current_balance,
                "available_balance": excluded.available_balance,
                "iso_currency_code": excluded.iso_currency_code,
                "balance_as_of": excluded.balance_as_of,
                "updated_at": func.now(),
            },
            where=accounts.c.bank_link_id == excluded.bank_link_id,
        )
    )


def list_accounts(connection: Connection, user_id: UUID) -> list[AccountView]:
    statement = (
        select(
            accounts.c.id,
            accounts.c.bank_link_id,
            bank_links.c.institution_name,
            accounts.c.name,
            accounts.c.mask,
            accounts.c.type,
            accounts.c.subtype,
            accounts.c.current_balance,
            accounts.c.available_balance,
            accounts.c.iso_currency_code,
            accounts.c.balance_as_of,
        )
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id)
        .order_by(bank_links.c.institution_name, accounts.c.name)
    )
    return [AccountView(**row._mapping) for row in connection.execute(statement)]


def list_transactions(connection: Connection, user_id: UUID, *, limit: int) -> list[TransactionView]:
    statement = (
        select(
            transactions.c.id,
            transactions.c.account_id,
            accounts.c.name.label("account_name"),
            transactions.c.date,
            transactions.c.name,
            transactions.c.merchant_name,
            transactions.c.amount,
            transactions.c.iso_currency_code,
            transactions.c.category,
            transactions.c.pending,
        )
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id)
        .order_by(transactions.c.date.desc(), transactions.c.id.desc())
        .limit(limit)
    )
    return [TransactionView(**row._mapping) for row in connection.execute(statement)]


def monthly_totals(
    connection: Connection, user_id: UUID, since: dt.date, *, leave_out: frozenset[str]
) -> dict[dt.date, tuple[Decimal, Decimal]]:
    """Settled money in and out per month from `since`, keyed by each month's first day; empty months are absent.

    `leave_out` are detailed categories not to count.
    """
    month = cast(func.date_trunc(literal_column("'month'"), transactions.c.date), Date).label("month")
    zero = Decimal("0")
    statement = (
        select(
            month,
            func.sum(case((transactions.c.amount > 0, transactions.c.amount), else_=zero)),
            func.sum(case((transactions.c.amount < 0, transactions.c.amount), else_=zero)),
        )
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.date >= since, *_counted(leave_out))
        .group_by(month)
    )
    return {row[0]: (row[1], row[2]) for row in connection.execute(statement)}


def spending_by_category(
    connection: Connection, user_id: UUID, start: dt.date, end: dt.date, *, leave_out: frozenset[str]
) -> list[tuple[str | None, Decimal]]:
    """Settled money out from `start` to before `end`, per Plaid primary category, leaving out `leave_out`."""
    statement = (
        select(transactions.c.category, func.sum(transactions.c.amount))
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(
            bank_links.c.user_id == user_id,
            transactions.c.date >= start,
            transactions.c.date < end,
            transactions.c.amount < 0,
            *_counted(leave_out),
        )
        .group_by(transactions.c.category)
    )
    return [(row[0], row[1]) for row in connection.execute(statement)]


def daily_spending(
    connection: Connection, user_id: UUID, start: dt.date, end: dt.date, *, leave_out: frozenset[str]
) -> dict[dt.date, Decimal]:
    """Settled money out per day from `start` to `end` (both included), leaving out `leave_out`."""
    statement = (
        select(transactions.c.date, func.sum(transactions.c.amount))
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(
            bank_links.c.user_id == user_id,
            transactions.c.date >= start,
            transactions.c.date <= end,
            transactions.c.amount < 0,
            *_counted(leave_out),
        )
        .group_by(transactions.c.date)
    )
    return {row[0]: row[1] for row in connection.execute(statement)}


def daily_totals_by_account(connection: Connection, user_id: UUID, since: dt.date) -> dict[UUID, dict[dt.date, Decimal]]:
    """What settled transactions moved each account's balance by, per day from `since`."""
    statement = (
        select(transactions.c.account_id, transactions.c.date, func.sum(transactions.c.amount))
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.date >= since, transactions.c.pending.is_(False))
        .group_by(transactions.c.account_id, transactions.c.date)
    )
    totals: dict[UUID, dict[dt.date, Decimal]] = {}
    for account_id, day, amount in connection.execute(statement):
        totals.setdefault(account_id, {})[day] = amount
    return totals


def _counted(leave_out: frozenset[str]) -> list[ColumnElement[bool]]:
    """A pending charge can still change or vanish, so only settled ones count."""
    return [
        transactions.c.pending.is_(False),
        func.coalesce(transactions.c.category_detailed, "").not_in(leave_out),
    ]


def _upsert_transactions(connection: Connection, account_ids: dict[str, UUID], changes: SyncChanges) -> None:
    rows = []
    for record in changes.upserts:
        if record.plaid_account_id not in account_ids:
            continue
        row = asdict(record)
        row["account_id"] = account_ids[row.pop("plaid_account_id")]
        rows.append(row)
    if not rows:
        return
    statement = insert(transactions).values(rows)
    excluded = statement.excluded
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[transactions.c.plaid_transaction_id],
            set_={
                "date": excluded.date,
                "authorized_date": excluded.authorized_date,
                "name": excluded.name,
                "merchant_name": excluded.merchant_name,
                "amount": excluded.amount,
                "iso_currency_code": excluded.iso_currency_code,
                "category": excluded.category,
                "category_detailed": excluded.category_detailed,
                "pending": excluded.pending,
                "updated_at": func.now(),
            },
            where=transactions.c.account_id == excluded.account_id,
        )
    )
