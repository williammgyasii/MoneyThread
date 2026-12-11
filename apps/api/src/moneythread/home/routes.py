import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from moneythread.deps import get_current_user, get_database
from moneythread.home.calendar import load_calendar
from moneythread.home.cash_flow import load_cash_flow
from moneythread.home.dashboard import load_dashboard
from moneythread.home.models import CalendarDay, MonthFlow, NetWorth, NetWorthHistory, Spending
from moneythread.home.net_worth_history import Range, load_account_histories, load_net_worth_history, range_start
from moneythread.home.spending import load_spending
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money
from moneythread.platform.money_json import month as month_json
from moneythread.platform.months import reader_today

router = APIRouter(prefix="/api")


Month = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")]


@router.get("/dashboard")
async def get_dashboard(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Net worth and the buckets it comes from."""
    return dashboard_json(await load_dashboard(database, user))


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


@router.get("/accounts/history")
async def get_account_histories(
    since: dt.date,
    today: dt.date | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Each account's balance each day from `since` to today; days before kept balances are marked estimated."""
    day = reader_today(today)
    if not range_start("ALL", day) <= since <= day:
        raise HTTPException(status_code=422, detail="since must be within the last two years")
    histories = await load_account_histories(database, user, since, day)
    return {
        "accounts": [
            {
                "id": str(h.account_id),
                "points": [{"date": p.date.isoformat(), "balance": money(p.balance), "estimated": p.estimated} for p in h.points],
            }
            for h in histories
        ]
    }


def dashboard_json(worth: NetWorth) -> dict:
    return {
        "net_worth": money(worth.net_worth),
        "cash": money(worth.cash),
        "investments": money(worth.investments),
        "credit_owed": money(worth.credit_owed),
        "loans_owed": money(worth.loans_owed),
        "as_of": worth.as_of.isoformat() if worth.as_of else None,
    }


def cash_flow_json(months: list[MonthFlow]) -> dict:
    return {
        "months": [
            {"month": month_json(m.month), "money_in": money(m.money_in), "money_out": money(m.money_out)}
            for m in months
        ]
    }


def spending_json(spending: Spending) -> dict:
    return {
        "month": month_json(spending.month),
        "total": money(spending.total),
        "categories": [
            {"id": str(c.category_id) if c.category_id else None, "amount": money(c.amount)} for c in spending.categories
        ],
    }


def calendar_json(month: dt.date, days: list[CalendarDay]) -> dict:
    return {
        "month": month_json(month),
        "days": [
            {
                "date": day.date.isoformat(),
                "spent": money(day.spent),
                "items": [
                    {
                        "kind": i.kind,
                        "name": i.name,
                        "amount": money(i.amount),
                        "category_id": str(i.category_id) if i.category_id else None,
                        "state": i.state,
                        "transaction_id": str(i.transaction_id) if i.transaction_id else None,
                        "stream_id": str(i.stream_id) if i.stream_id else None,
                    }
                    for i in day.items
                ],
            }
            for day in days
        ],
    }


def net_worth_history_json(range_name: str, history: NetWorthHistory) -> dict:
    return {
        "range": range_name,
        "points": [
            {"date": p.date.isoformat(), "net_worth": money(p.net_worth), "estimated": p.estimated} for p in history.points
        ],
        "change": money(history.change),
        "change_percent": None if history.change_percent is None else str(history.change_percent),
    }
