from dataclasses import replace
from uuid import UUID

from sqlalchemy import Connection

from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store
from moneythread.transactions.models import (
    TransactionDetail,
    TransactionFacets,
    TransactionQuery,
    TransactionsPage,
    TransferSide,
)
from moneythread.transactions.transfers import TRANSFER_WINDOW_DAYS, pair_own_transfers

MAX_PAGE_SIZE = 200


async def load_transactions_page(database: Database, user: User, query: TransactionQuery) -> TransactionsPage:
    """Raises ValueError for a cursor made under another sort (its place means nothing in this order),
    or dates that end before they start."""
    if query.after is not None and (query.after.sort, query.after.descending) != (query.sort, query.descending):
        raise ValueError("the cursor belongs to another sort")
    if query.since is not None and query.until is not None and query.since > query.until:
        raise ValueError("the dates end before they start")

    def read(connection: Connection) -> TransactionsPage:
        page = transactions_store.list_page(connection, user.id, query)
        pairs = _transfer_pairs(connection, user)
        shown = [replace(transaction, counterpart=pairs.get(transaction.id)) for transaction in page.transactions]
        return replace(page, transactions=shown)

    return await database.run(read)


async def load_transaction_facets(database: Database, user: User) -> TransactionFacets:
    return await database.run(lambda connection: transactions_store.list_facets(connection, user.id))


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
