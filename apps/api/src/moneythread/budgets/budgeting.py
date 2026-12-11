"""The reader's budgets: a month read against them, and an amount set or cleared on a category."""

import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Connection

from moneythread.budgets.models import BudgetSheet
from moneythread.budgets.sheet import BUDGETABLE, budget_sheet
from moneythread.categories import categories_store
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.months import months_back
from moneythread.transactions import transactions_store


class NotFound(Exception):
    """The category isn't the reader's."""


class NotBudgetable(Exception):
    """A transfer moves money between his own accounts; it has no budget."""


async def load_budget(database: Database, user: User, month: dt.date, today: dt.date) -> BudgetSheet:
    """`month` by its first day."""

    def read(connection: Connection) -> BudgetSheet:
        categories = categories_store.list_categories(connection, user.id)
        totals = transactions_store.totals_by_category(connection, user.id, (month,))
        # Only the prefill reads it, and a past month has no prefill.
        this_month = month == today.replace(day=1)
        last_month = transactions_store.totals_by_category(connection, user.id, (months_back(month, 2)[0],)) if this_month else []
        return budget_sheet(categories, totals, last_month, month=month, today=today)

    return await database.run(read)


async def set_budget(database: Database, user: User, category_id: UUID, amount: Decimal | None) -> None:
    """None clears it."""

    def write(connection: Connection) -> None:
        category = categories_store.find_category(connection, user.id, category_id)
        if category is None:
            raise NotFound
        if category.type not in BUDGETABLE:
            raise NotBudgetable
        categories_store.set_monthly_budget(connection, category_id, amount)

    await database.run(write)
