import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import ColumnElement, Connection, Date, case, cast, func, literal_column, select

from moneythread.platform.tables import accounts, bank_links, transactions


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
