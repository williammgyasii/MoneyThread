"""The page he's on, read from its address the way the page reads it, so a question can leave out what the page
already shows ("How much on Eating out?" on December's Transactions)."""

import datetime as dt
import re
from collections.abc import Mapping
from dataclasses import dataclass
from uuid import UUID

from moneythread.coin.models import ToolUse
from moneythread.transactions.models import TransactionQuery
from moneythread.transactions.query import read_query

PAGE_NAMES = {
    "/": "Home",
    "/net-worth": "Net worth",
    "/accounts": "Accounts",
    "/transactions": "Transactions",
    "/categories": "Categories",
    "/budget": "Budget",
    "/recurring": "Recurring",
    "/bills": "Bills",
}
_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")
# A question that says which month or time it means, so the page's month isn't needed.
_NAMES_A_TIME = re.compile(
    r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b|\b\d{4}-\d{2}\b|\b(this|last|next) (month|year|week)\b|\b(today|yesterday)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Page:
    path: str
    name: str
    # The months it shows, by their first day; none for a page with no month or every month.
    months: tuple[dt.date, ...] = ()
    # Transactions' filters, for "these".
    transactions: TransactionQuery | None = None
    # The category whose sheet is open on Categories.
    category_id: UUID | None = None


def read_page(path: str, params: Mapping[str, list[str]], today: dt.date) -> Page | None:
    """None for a page Coin doesn't know, or an address its page would refuse."""
    name = PAGE_NAMES.get(path)
    if name is None:
        return None
    this_month = today.replace(day=1)
    try:
        if path == "/transactions":
            query = read_query(params)
            return Page(path, name, months=query.months, transactions=query)
        if path == "/categories":
            # As the page reads it: `all` is every month, none is this month.
            named = params.get("month", [])
            months = () if "all" in named else tuple(_month(m) for m in named) or (this_month,)
            opened = params.get("open", [])
            return Page(path, name, months=months, category_id=UUID(opened[-1]) if opened else None)
        if path == "/budget":
            named = params.get("month", [])
            return Page(path, name, months=(_month(named[-1]) if named else this_month,))
    except ValueError:
        return None
    return Page(path, name)


def _month(text: str) -> dt.date:
    match = _MONTH.match(text)
    if match is None:
        raise ValueError(f"not a month: {text}")
    return dt.date(int(match[1]), int(match[2]), 1)


def page_words(page: Page, category_names: Mapping[UUID, str]) -> str:
    """Transactions, December 2026, the Eating out category, searching "uber": what the page shows, as he'd say it."""
    parts = [page.name]
    if page.months:
        parts.append(" and ".join(f"{month:%B %Y}" for month in page.months))
    if page.transactions:
        named = [category_names[id] for id in page.transactions.category_ids if id in category_names]
        if named:
            parts.append(f"the {' and '.join(named)} {'category' if len(named) == 1 else 'categories'}")
        if page.transactions.search:
            parts.append(f'searching "{page.transactions.search}"')
    if page.category_id is not None and page.category_id in category_names:
        parts.append(f"{category_names[page.category_id]} open")
    return ", ".join(parts)


def taken_from_page(page: Page | None, question: str, used: list[ToolUse]) -> list[str]:
    """The page's months an answer read when the question named none: "December 2026"."""
    if page is None or _NAMES_A_TIME.search(question):
        return []
    read = dict.fromkeys(use.month for use in used if use.month in page.months)
    return [f"{month:%B %Y}" for month in read if month]
