"""The reader files one row themselves, or hands it back to their rules and Plaid."""

from uuid import UUID

from sqlalchemy import Connection

from moneythread.categories import categories_store
from moneythread.categories.refiling import refile
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store


class NotFound(Exception):
    """The row or the category isn't the reader's."""


async def pick_category(database: Database, user: User, transaction_id: UUID, category_id: UUID | None) -> None:
    """Raises NotFound for anyone else's row or category, ValueError for an archived category."""

    def write(connection: Connection) -> None:
        if category_id is not None:
            category = categories_store.find_category(connection, user.id, category_id)
            if category is None:
                raise NotFound
            if category.archived_at is not None:
                raise ValueError("the category is archived")
        if not transactions_store.pick_category(connection, user.id, transaction_id, category_id):
            raise NotFound
        if category_id is None:
            refile(connection, user.id)

    await database.run(write)
