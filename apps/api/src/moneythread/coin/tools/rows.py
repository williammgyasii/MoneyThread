"""Transactions as a tool gives them: the money of every row under some filters, read the way the Transactions page
reads them, and the first few rows to name."""

from dataclasses import replace
from decimal import Decimal

from moneythread.coin.tools.tool import ToolContext
from moneythread.platform.money_json import money
from moneythread.transactions.listing import load_money_in_out, load_transactions_page
from moneythread.transactions.models import TransactionQuery, TransactionView

# Rows named in a tool's result; the money always covers every row.
SHOWN = 20
ZERO = Decimal("0")


async def matching(context: ToolContext, query: TransactionQuery) -> dict:
    page = await load_transactions_page(context.database, context.user, replace(query, page_size=SHOWN, after=None))
    total = await load_money_in_out(context.database, context.user, query)
    found = {
        "count": total.count,
        "money_in": money(total.money_in),
        "money_out": money(abs(total.money_out)),
        "rows": [row_json(row) for row in page.transactions],
        "rows_not_shown": max(total.count - len(page.transactions), 0),
    }
    # Added up by name only when every row is in hand; from some of them it would be a wrong number.
    if found["rows_not_shown"] == 0:
        found["by_name"] = _by_name(page.transactions)
    return found


def _by_name(views: list[TransactionView]) -> list[dict]:
    named: dict[str, list[TransactionView]] = {}
    for row in views:
        named.setdefault(row.shown_name, []).append(row)
    totals = [{"name": name} | added_up(group) for name, group in named.items()]
    return sorted(totals, key=lambda t: (-Decimal(t["money_out"]), -Decimal(t["money_in"])))


def added_up(views: list[TransactionView]) -> dict:
    """A few rows already in hand (search by meaning's), added up the same way."""
    return {
        "count": len(views),
        "money_in": money(sum((row.amount for row in views if row.amount > 0), ZERO)),
        "money_out": money(abs(sum((row.amount for row in views if row.amount < 0), ZERO))),
    }


def row_json(row: TransactionView) -> dict:
    """The amount without its sign; `money` says which way it went."""
    return {
        "date": f"{row.date:%A, %B} {row.date.day}, {row.date.year}",
        "name": row.shown_name,
        "category": row.filed.name if row.filed else None,
        "money": "out" if row.amount < 0 else "in",
        "amount": money(abs(row.amount)),
    }
