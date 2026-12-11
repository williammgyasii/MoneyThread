import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, Connection, Date, case, cast, func, literal_column, select

from moneythread.platform.tables import accounts, bank_links, categories, transactions
from moneythread.transactions.transactions_store import not_deleted, not_own_transfer


def monthly_totals(connection: Connection, user_id: UUID, since: dt.date) -> dict[dt.date, tuple[Decimal, Decimal]]:
    """Settled money in and out per month from `since`, keyed by each month's first day; empty months are absent."""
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
        .outerjoin(categories, transactions.c.category_id == categories.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.date >= since, *_counted())
        .group_by(month)
    )
    return {row[0]: (row[1], row[2]) for row in connection.execute(statement)}


def daily_spending(connection: Connection, user_id: UUID, start: dt.date, end: dt.date) -> dict[dt.date, Decimal]:
    """Settled money out per day from `start` to `end` (both included)."""
    statement = (
        select(transactions.c.date, func.sum(transactions.c.amount))
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .outerjoin(categories, transactions.c.category_id == categories.c.id)
        .where(
            bank_links.c.user_id == user_id,
            transactions.c.date >= start,
            transactions.c.date <= end,
            transactions.c.amount < 0,
            *_counted(),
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


def _counted() -> list[ColumnElement[bool]]:
    """Settled rows he hasn't deleted that aren't moves between his own accounts: a pending charge can still change or
    vanish."""
    return [transactions.c.pending.is_(False), not_deleted(), not_own_transfer()]
