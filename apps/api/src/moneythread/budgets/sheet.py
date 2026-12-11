"""One month against the reader's budgets: each budgeted category, the rest with their spend, and the totals."""

import datetime as dt
from decimal import Decimal
from fractions import Fraction

from moneythread.budgets.models import BudgetLine, BudgetSheet, TypeTotals, Unbudgeted
from moneythread.budgets.standing import month_elapsed, prefill, standing
from moneythread.categories.models import Category
from moneythread.transactions.models import CategoryTotal

ZERO = Decimal("0.00")
BUDGETABLE = ("income", "expense")


def budget_sheet(
    categories: list[Category], totals: list[CategoryTotal], last_month: list[CategoryTotal], *, month: dt.date, today: dt.date
) -> BudgetSheet:
    """`categories` in the reader's order; `totals` for `month`; `last_month` for the month before it."""
    actual = {row.category_id: _actual(row.type, row.total) for row in totals}
    before = {row.category_id: _actual(row.type, row.total) for row in last_month}
    elapsed = month_elapsed(month, today)
    shown = sorted((c for c in categories if c.type in BUDGETABLE and c.archived_at is None), key=lambda c: BUDGETABLE.index(c.type))
    budgeted = [
        _line(category, category.monthly_budget, actual.get(category.id, ZERO), elapsed) for category in shown if category.monthly_budget is not None
    ]
    not_budgeted = sorted(
        (_unbudgeted(category, actual.get(category.id, ZERO), before.get(category.id, ZERO), this_month=elapsed is not None)
         for category in shown if category.monthly_budget is None),
        key=lambda row: (BUDGETABLE.index(row.category.type), -row.actual),
    )
    return BudgetSheet(
        month=month,
        budgeted=budgeted,
        not_budgeted=not_budgeted,
        expense=_totals(line for line in budgeted if line.category.type == "expense"),
        income=_totals(line for line in budgeted if line.category.type == "income"),
    )


def _actual(type: str, total: Decimal) -> Decimal:
    """Money out reads positive for an expense; money in for income."""
    return -total if type == "expense" else total


def _line(category: Category, amount: Decimal, actual: Decimal, elapsed: Fraction | None) -> BudgetLine:
    return BudgetLine(
        category=category, amount=amount, actual=actual, left=amount - actual, standing=standing(category.type, actual, amount, elapsed=elapsed)
    )


def _unbudgeted(category: Category, actual: Decimal, last_month: Decimal, *, this_month: bool) -> Unbudgeted:
    return Unbudgeted(category=category, actual=actual, suggested=prefill(last_month, actual) if this_month else None)


def _totals(lines) -> TypeTotals:
    lines = list(lines)
    budgeted = sum((line.amount for line in lines), ZERO)
    actual = sum((line.actual for line in lines), ZERO)
    return TypeTotals(budgeted=budgeted, actual=actual, left=budgeted - actual)
