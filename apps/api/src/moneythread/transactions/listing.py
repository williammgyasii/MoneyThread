import datetime as dt
from dataclasses import replace
from uuid import UUID

from sqlalchemy import Connection

from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store
from moneythread.transactions.models import (
    MoneyInOut,
    TransactionDetail,
    TransactionFacets,
    TransactionQuery,
    TransactionsPage,
    TransactionView,
    TransferSide,
    WeekTotal,
)
from moneythread.transactions.transfers import TRANSFER_WINDOW_DAYS, pair_own_transfers
from moneythread.transactions.weekly import in_and_out, week_totals

MAX_PAGE_SIZE = 200


async def load_transactions_page(database: Database, user: User, query: TransactionQuery) -> TransactionsPage:
    """Raises ValueError for a cursor made under another sort (its place means nothing in this order)."""
    if query.after is not None and (query.after.sort, query.after.descending) != (query.sort, query.descending):
        raise ValueError("the cursor belongs to another sort")

    def read(connection: Connection) -> TransactionsPage:
        page = transactions_store.list_page(connection, user.id, query)
        pairs = _transfer_pairs(connection, user)
        shown = [replace(transaction, counterpart=pairs.get(transaction.id)) for transaction in page.transactions]
        return replace(page, transactions=shown)

    return await database.run(read)


async def load_by_ids(database: Database, user: User, query: TransactionQuery, ids: list[UUID]) -> list[TransactionView]:
    """The reader's rows among `ids`, inside the page's filters, minus what its search's letters found, in `ids`' order."""

    def read(connection: Connection) -> list[TransactionView]:
        rows = transactions_store.list_by_ids(connection, user.id, query, ids)
        pairs = _transfer_pairs(connection, user) if rows else {}
        return [replace(row, counterpart=pairs.get(row.id)) for row in rows]

    return await database.run(read)


async def load_week_totals(database: Database, user: User, query: TransactionQuery, month: dt.date) -> list[WeekTotal]:
    """Each week of `month`, with the money in and out of every row `query`'s filters keep in it."""
    by_day = await database.run(lambda connection: transactions_store.money_by_day(connection, user.id, query))
    return week_totals(month, by_day)


async def load_money_in_out(database: Database, user: User, query: TransactionQuery) -> MoneyInOut:
    """The money in and out of every row `query`'s filters keep, however many pages they fill."""
    by_day = await database.run(lambda connection: transactions_store.money_by_day(connection, user.id, query))
    return in_and_out(by_day)


async def load_transaction_facets(database: Database, user: User, months: tuple[dt.date, ...]) -> TransactionFacets:
    return await database.run(lambda connection: transactions_store.list_facets(connection, user.id, months))


async def load_transaction_detail(database: Database, user: User, transaction_id: UUID) -> TransactionDetail | None:

    def read(connection: Connection) -> TransactionDetail | None:
        detail = transactions_store.get_detail(connection, user.id, transaction_id)
        if detail is None:
            return None
        counterpart = _transfer_pairs(connection, user).get(transaction_id)
        return replace(detail, row=replace(detail.row, counterpart=counterpart))

    return await database.run(read)


def _transfer_pairs(connection: Connection, user: User) -> dict[UUID, TransferSide]:
    """Each row's other side among all the user's moves, so it's found even when it isn't on the page."""
    return pair_own_transfers(transactions_store.list_transfer_candidates(connection, user.id, TRANSFER_WINDOW_DAYS))
