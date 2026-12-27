from uuid import UUID

from sqlalchemy import Connection, Table, bindparam, func, select, update

from moneythread.payers.cleaning import payer_key
from moneythread.payers.naming import plain_name
from moneythread.platform.tables import accounts, bank_links, categories, recurring_streams, transactions
from moneythread.transactions.transactions_store import not_deleted, not_own_transfer


def names_by_key(connection: Connection, user_id: UUID) -> dict[str, tuple[str, ...]]:
    """Each payer of his money in (moves between his own accounts left out) whose rows show under two or more names,
    with those names in order."""
    name = plain_name(transactions.c.merchant_name, transactions.c.name)
    statement = (
        select(transactions.c.payer_key, func.array_agg(func.distinct(name)))
        .select_from(transactions)
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .outerjoin(categories, transactions.c.category_id == categories.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.amount > 0, transactions.c.payer_key.is_not(None), not_deleted(), not_own_transfer())
        .group_by(transactions.c.payer_key)
        .having(func.count(func.distinct(name)) > 1)
        .order_by(transactions.c.payer_key)
    )
    return {key: tuple(names) for key, names in connection.execute(statement)}


def fill_missing_keys(connection: Connection) -> tuple[int, int]:
    """Gives every row and stream saved before payers its key, cleaned from the bank's text as a sync does; how many
    rows and streams it wrote. A second run writes nothing."""
    return _fill(connection, transactions, transactions.c.name), _fill(connection, recurring_streams, recurring_streams.c.description)


def _fill(connection: Connection, table: Table, bank_text) -> int:
    missing = connection.execute(select(table.c.id, bank_text).where(table.c.payer_key.is_(None))).all()
    if missing:
        statement = update(table).where(table.c.id == bindparam("row_id")).values(payer_key=bindparam("key"))
        connection.execute(statement, [{"row_id": row_id, "key": payer_key(text)} for row_id, text in missing])
    return len(missing)
