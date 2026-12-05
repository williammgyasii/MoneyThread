import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from moneythread.adapters.database import Database
from moneythread.domain import User
from moneythread.routes.deps import get_current_user, get_database
from moneythread.routes.serialize import calendar_json, cash_flow_json, net_worth_history_json, spending_json
from moneythread.services.calendar import load_calendar
from moneythread.services.cash_flow import load_cash_flow
from moneythread.services.net_worth_history import Range, load_net_worth_history
from moneythread.services.spending import load_spending

router = APIRouter(prefix="/api")


def reader_today(today: dt.date | None) -> dt.date:
    """The app sends the reader's own date, so a month or a day ends when theirs does."""
    return today or dt.datetime.now(dt.UTC).date()


Month = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")]


@router.get("/cash-flow")
async def get_cash_flow(
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Six months of settled money in and out, oldest first, ending with the reader's month."""
    return cash_flow_json(await load_cash_flow(database, user, reader_today(today)))


@router.get("/spending")
async def get_spending(
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """The reader's month of money out by category."""
    return spending_json(await load_spending(database, user, reader_today(today)))


@router.get("/calendar")
async def get_calendar(
    month: Month,
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Each day of the month with what was spent on it so far, and the recurring money and bills due on it."""
    first_day = dt.date.fromisoformat(f"{month}-01")
    return calendar_json(first_day, await load_calendar(database, user, first_day, reader_today(today)))


@router.get("/net-worth/history")
async def get_net_worth_history(
    range: Range = "1M",
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Net worth for each day of the range, ending today; days before kept balances are marked estimated."""
    return net_worth_history_json(range, await load_net_worth_history(database, user, range, reader_today(today)))
