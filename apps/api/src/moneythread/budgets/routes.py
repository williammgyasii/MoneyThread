import datetime as dt
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from moneythread.budgets import budgeting
from moneythread.budgets.models import BudgetLine, BudgetSheet, TypeTotals, Unbudgeted
from moneythread.categories.models import Category
from moneythread.deps import get_current_user, get_database
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money
from moneythread.platform.money_json import month as month_json
from moneythread.platform.months import Month, first_days, reader_today

router = APIRouter(prefix="/api")

Amount = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class BudgetChange(BaseModel):
    # None clears it.
    amount: Amount | None


@router.get("/budget")
async def get_budget(
    month: Month | None = None,
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """One month (this month when none is given) against the reader's budgets: each budgeted income and expense
    category with what came in or went out and what's left, the rest with their spend, and the totals. 422 for a month
    after the reader's this month."""
    day = reader_today(today)
    shown = first_days([month])[0] if month else day.replace(day=1)
    if shown > day.replace(day=1):
        raise HTTPException(422, "no budget for a month that hasn't started")
    return sheet_json(await budgeting.load_budget(database, user, shown, day))


@router.put("/categories/{category_id}/budget")
async def put_category_budget(
    category_id: UUID, change: BudgetChange, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """The same amount every month; `null` clears it. 422 for a transfer category, 404 when it isn't the reader's."""
    try:
        await budgeting.set_budget(database, user, category_id, change.amount)
    except budgeting.NotFound as error:
        raise HTTPException(404, "no such category") from error
    except budgeting.NotBudgetable as error:
        raise HTTPException(422, "a transfer category has no budget") from error
    return {"amount": money(change.amount)}


def sheet_json(sheet: BudgetSheet) -> dict:
    return {
        "month": month_json(sheet.month),
        "budgeted": [line_json(line) for line in sheet.budgeted],
        "not_budgeted": [unbudgeted_json(row) for row in sheet.not_budgeted],
        "totals": {"expense": totals_json(sheet.expense), "income": totals_json(sheet.income)},
    }


def line_json(line: BudgetLine) -> dict:
    return {"category": category_json(line.category), "amount": money(line.amount), "actual": money(line.actual), "left": money(line.left), "standing": line.standing}


def unbudgeted_json(row: Unbudgeted) -> dict:
    return {"category": category_json(row.category), "actual": money(row.actual), "suggested": money(row.suggested)}


def totals_json(totals: TypeTotals) -> dict:
    return {"budgeted": money(totals.budgeted), "actual": money(totals.actual), "left": money(totals.left)}


def category_json(category: Category) -> dict:
    return {"id": str(category.id), "name": category.name, "color": category.color, "icon": category.icon, "type": category.type}
