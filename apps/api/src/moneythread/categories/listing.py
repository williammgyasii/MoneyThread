from sqlalchemy import Connection

from moneythread.categories import categories_store
from moneythread.categories.models import Category
from moneythread.categories.refiling import ensure_starter
from moneythread.platform.database import Database
from moneythread.platform.models import User


async def load_categories(database: Database, user: User) -> list[Category]:
    def read(connection: Connection) -> list[Category]:
        ensure_starter(connection, user.id)
        return categories_store.list_categories(connection, user.id)

    return await database.run(read)
