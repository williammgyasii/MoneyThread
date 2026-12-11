import calendar as month_lengths
import datetime as dt
from decimal import Decimal
from typing import Literal
from uuid import UUID

from moneythread.accounts import accounts_store
from moneythread.accounts.models import AccountView
from moneythread.home import snapshots_store, totals_store
from moneythread.home.models import AccountHistory, BalancePoint, NetWorthHistory, NetWorthPoint
from moneythread.platform.database import Database
from moneythread.platform.models import User

ZERO = Decimal("0.00")
TENTH = Decimal("0.1")

Range = Literal["1W", "1M", "3M", "YTD", "ALL"]

# Plaid sends about two years of transactions, so ALL can't reach further back than that.
ALL_YEARS = 2
# Accounts whose balance only moves through their transactions, so walking those back is honest.
# An investment's value or a loan's interest moves without one.
WALKABLE = {"depository", "credit"}


def _months_back(day: dt.date, months: int) -> dt.date:
    index = day.year * 12 + day.month - 1 - months
    year, month = index // 12, index % 12 + 1
    return dt.date(year, month, min(day.day, month_lengths.monthrange(year, month)[1]))


def range_start(range_name: Range, today: dt.date) -> dt.date:
    """The first day a range button shows."""
    if range_name == "1W":
        return today - dt.timedelta(days=7)
    if range_name == "1M":
        return _months_back(today, 1)
    if range_name == "3M":
        return _months_back(today, 3)
    if range_name == "YTD":
        return dt.date(today.year, 1, 1)
    return _months_back(today, ALL_YEARS * 12)


def _account_days(
    walkable: bool, balance: Decimal, moved: dict[dt.date, Decimal], kept: dict[dt.date, Decimal], start: dt.date, today: dt.date
) -> dict[dt.date, tuple[Decimal, bool]]:
    """One account's balance each day back from today's: kept days as kept, the rest walked back or held."""
    days = {today: (balance, False)}
    day = today
    while day > start:
        if walkable:
            balance -= moved.get(day, ZERO)
        day -= dt.timedelta(days=1)
        if day in kept:
            balance = kept[day]
            days[day] = (balance, False)
        else:
            days[day] = (balance, True)
    return days


def rebuild_days(
    accounts: list[AccountView],
    moved: dict[UUID, dict[dt.date, Decimal]],
    kept: dict[UUID, dict[dt.date, Decimal]],
    start: dt.date,
    today: dt.date,
) -> list[NetWorthPoint]:
    """Net worth each day from `start` to `today`, oldest first.

    Today is the live balance. A day with a kept balance uses it. Before that, cash and cards step back through
    the transactions (yesterday's balance is today's less what today moved), and other accounts hold the nearest
    later balance known. Accounts the bank gave no balance for are left out, as on the dashboard.
    """
    per_account = [
        _account_days(a.type in WALKABLE, a.current_balance, moved.get(a.id, {}), kept.get(a.id, {}), start, today)
        for a in accounts
        if a.current_balance is not None
    ]
    points = []
    day = start
    while day <= today:
        balances = [days[day] for days in per_account]
        points.append(
            NetWorthPoint(day, sum((b for b, _ in balances), ZERO), any(estimated for _, estimated in balances))
        )
        day += dt.timedelta(days=1)
    return points


def account_histories(
    accounts: list[AccountView],
    moved: dict[UUID, dict[dt.date, Decimal]],
    kept: dict[UUID, dict[dt.date, Decimal]],
    start: dt.date,
    today: dt.date,
) -> list[AccountHistory]:
    """Each account's balance each day from `start` to `today`, the same way net worth is rebuilt."""
    histories = []
    for a in accounts:
        if a.current_balance is None:
            continue
        days = _account_days(a.type in WALKABLE, a.current_balance, moved.get(a.id, {}), kept.get(a.id, {}), start, today)
        histories.append(AccountHistory(a.id, [BalancePoint(day, *days[day]) for day in sorted(days)]))
    return histories


async def load_account_histories(database: Database, user: User, start: dt.date, today: dt.date) -> list[AccountHistory]:
    def read(connection):
        return (
            accounts_store.list_accounts(connection, user.id),
            totals_store.daily_totals_by_account(connection, user.id, start),
            snapshots_store.kept_since(connection, user.id, start),
        )

    accounts, moved, kept = await database.run(read)
    return account_histories(accounts, moved, kept, start, today)


def change_between(points: list[NetWorthPoint]) -> tuple[Decimal, Decimal | None]:
    """The last day less the first, and that as a percent of the first's size."""
    first, last = points[0].net_worth, points[-1].net_worth
    change = last - first
    percent = None if first == 0 else (change / abs(first) * 100).quantize(TENTH)
    return change, percent


async def load_net_worth_history(database: Database, user: User, range_name: Range, today: dt.date) -> NetWorthHistory:
    start = range_start(range_name, today)

    def read(connection):
        return (
            accounts_store.list_accounts(connection, user.id),
            totals_store.daily_totals_by_account(connection, user.id, start),
            snapshots_store.kept_since(connection, user.id, start),
        )

    accounts, moved, kept = await database.run(read)
    points = rebuild_days(accounts, moved, kept, start, today)
    change, percent = change_between(points)
    return NetWorthHistory(points=points, change=change, change_percent=percent)
