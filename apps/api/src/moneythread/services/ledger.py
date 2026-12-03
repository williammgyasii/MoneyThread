from moneythread.adapters import bank_links_store, ledger_store
from moneythread.adapters.database import Database
from moneythread.domain import Ledger, User

MAX_TRANSACTIONS = 500


async def load_ledger(database: Database, user: User, *, limit: int) -> Ledger:
    """Everything the money page shows, over one database connection."""
    bounded = max(1, min(limit, MAX_TRANSACTIONS))

    def read(connection) -> Ledger:
        return Ledger(
            bank_links=bank_links_store.list_for_user(connection, user.id),
            accounts=ledger_store.list_accounts(connection, user.id),
            transactions=ledger_store.list_transactions(connection, user.id, limit=bounded),
        )

    return await database.run(read)
