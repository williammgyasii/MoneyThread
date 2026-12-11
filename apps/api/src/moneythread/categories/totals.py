"""What he spent and earned in each category, over the months he picks."""

import datetime as dt

from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store
from moneythread.transactions.models import CategoryTotal


async def load_totals(database: Database, user: User, months: tuple[dt.date, ...]) -> list[CategoryTotal]:
    """`months` by their first day; none means every month."""
    return await database.run(lambda connection: transactions_store.totals_by_category(connection, user.id, months))
