import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Connection, func, select
from sqlalchemy.dialects.postgresql import insert

from moneythread.adapters.tables import accounts, balance_snapshots, bank_links


def keep_todays_balances(connection: Connection, bank_link_id: UUID) -> None:
    """Copies the bank's account balances into today's snapshot, replacing any taken earlier today."""
    todays = select(accounts.c.id, func.current_date(), accounts.c.current_balance).where(
        accounts.c.bank_link_id == bank_link_id,
        accounts.c.current_balance.is_not(None),
    )
    statement = insert(balance_snapshots).from_select(["account_id", "day", "current_balance"], todays)
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[balance_snapshots.c.account_id, balance_snapshots.c.day],
            set_={"current_balance": statement.excluded.current_balance},
        )
    )


def kept_since(connection: Connection, user_id: UUID, since: dt.date) -> dict[UUID, dict[dt.date, Decimal]]:
    """Every kept balance from `since` on, by account and day."""
    statement = (
        select(balance_snapshots.c.account_id, balance_snapshots.c.day, balance_snapshots.c.current_balance)
        .join(accounts, balance_snapshots.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id, balance_snapshots.c.day >= since)
    )
    kept: dict[UUID, dict[dt.date, Decimal]] = {}
    for account_id, day, balance in connection.execute(statement):
        kept.setdefault(account_id, {})[day] = balance
    return kept
