import datetime as dt
from decimal import Decimal
from uuid import UUID

from moneythread.home.models import CategoryAmount, Spending
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.months import months_back
from moneythread.transactions import transactions_store

ZERO = Decimal("0.00")
TOP = 5


def top_categories(rows: list[tuple[UUID, Decimal]], keep: int = TOP) -> tuple[Decimal, list[CategoryAmount]]:
    """The total and the `keep` biggest categories; the rest go together, under no category."""
    ranked = sorted(rows, key=lambda row: row[1])
    categories = [CategoryAmount(category_id, amount) for category_id, amount in ranked[:keep]]
    if len(ranked) > keep:
        categories.append(CategoryAmount(None, sum((amount for _, amount in ranked[keep:]), ZERO)))
    return sum((amount for _, amount in rows), ZERO), categories


async def load_spending(database: Database, user: User, today: dt.date) -> Spending:
    """This month's expenses, added up the way the Categories page adds them, so the two always agree."""
    [month] = months_back(today, 1)
    totals = await database.run(lambda connection: transactions_store.totals_by_category(connection, user.id, (month,)))
    total, categories = top_categories([(row.category_id, row.total) for row in totals if row.type == "expense"])
    return Spending(month=month, total=total, categories=categories)
