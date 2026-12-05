import datetime as dt

from moneythread.platform import users_store
from moneythread.platform.database import Database
from moneythread.platform.models import User


async def last_visit(database: Database, user: User) -> dt.datetime | None:
    """When the reader last opened Transactions; rows first seen after it are new to them."""
    return await database.run(lambda connection: users_store.transactions_seen_at(connection, user.id))


async def record_visit(database: Database, user: User) -> None:
    await database.run(lambda connection: users_store.record_transactions_visit(connection, user.id))
