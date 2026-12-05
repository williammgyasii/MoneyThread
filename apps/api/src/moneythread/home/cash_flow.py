import datetime as dt
from decimal import Decimal

from moneythread.home import totals_store
from moneythread.home.models import MonthFlow
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions.models import OWN_TRANSFERS

ZERO = Decimal("0.00")
MONTHS = 6


def months_back(today: dt.date, count: int) -> list[dt.date]:
    """The first day of this month and the `count - 1` before it, oldest first."""
    index = today.year * 12 + today.month - 1
    return [dt.date(i // 12, i % 12 + 1, 1) for i in range(index - count + 1, index + 1)]


def fill_months(months: list[dt.date], totals: dict[dt.date, tuple[Decimal, Decimal]]) -> list[MonthFlow]:
    """One entry per month, so a quiet month shows as empty rather than missing from the chart."""
    return [MonthFlow(month, *totals.get(month, (ZERO, ZERO))) for month in months]


async def load_cash_flow(database: Database, user: User, today: dt.date) -> list[MonthFlow]:
    months = months_back(today, MONTHS)
    totals = await database.run(
        lambda connection: totals_store.monthly_totals(connection, user.id, months[0], leave_out=OWN_TRANSFERS)
    )
    return fill_months(months, totals)
