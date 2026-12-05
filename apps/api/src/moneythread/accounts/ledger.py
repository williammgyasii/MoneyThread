from moneythread.accounts import accounts_store
from moneythread.accounts.models import Ledger
from moneythread.banks import bank_links_store
from moneythread.platform.database import Database
from moneythread.platform.models import User


async def load_ledger(database: Database, user: User) -> Ledger:
    """Each bank and its accounts, over one database connection."""

    def read(connection) -> Ledger:
        return Ledger(
            bank_links=bank_links_store.list_for_user(connection, user.id),
            accounts=accounts_store.list_accounts(connection, user.id),
        )

    return await database.run(read)
