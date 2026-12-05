import datetime as dt
from decimal import Decimal

from moneythread.home import totals_store
from moneythread.home.cash_flow import months_back
from moneythread.home.models import CategoryAmount, Spending
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions.models import OWN_TRANSFERS

ZERO = Decimal("0.00")
OTHER = "OTHER"
TOP = 5


def top_categories(rows: list[tuple[str | None, Decimal]], keep: int = TOP) -> tuple[Decimal, list[CategoryAmount]]:
    """The total and the `keep` biggest categories; the rest, and money Plaid gave no category, go in OTHER."""
    named = sorted(((c, a) for c, a in rows if c is not None), key=lambda row: row[1])
    rest = sum((a for _, a in named[keep:]), ZERO) + sum((a for c, a in rows if c is None), ZERO)
    categories = [CategoryAmount(c, a) for c, a in named[:keep]]
    if rest:
        categories.append(CategoryAmount(OTHER, rest))
    return sum((a for _, a in rows), ZERO), categories


def _next_month(month: dt.date) -> dt.date:
    return dt.date(month.year + month.month // 12, month.month % 12 + 1, 1)


async def load_spending(database: Database, user: User, today: dt.date) -> Spending:
    [month] = months_back(today, 1)
    rows = await database.run(
        lambda connection: totals_store.spending_by_category(
            connection, user.id, month, _next_month(month), leave_out=OWN_TRANSFERS
        )
    )
    total, categories = top_categories(rows)
    return Spending(month=month, total=total, categories=categories)
