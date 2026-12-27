"""What he spent and earned in each category, over the months he picks."""

import datetime as dt
from decimal import Decimal

from moneythread.categories.models import CategoryType
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions import transactions_store
from moneythread.transactions.models import CategoryTotal


async def load_totals(database: Database, user: User, months: tuple[dt.date, ...]) -> list[CategoryTotal]:
    """`months` by their first day; none means every month."""
    return await database.run(lambda connection: transactions_store.totals_by_category(connection, user.id, months))


def total_of(totals: list[CategoryTotal], kind: CategoryType) -> Decimal:
    """One kind's total (all spending, all income, all moved), the number at the top of its group on the Categories
    page; zero when nothing of that kind happened."""
    return sum((t.total for t in totals if t.type == kind), Decimal("0"))
