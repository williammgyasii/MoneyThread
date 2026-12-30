"""What a tool is: a sentence the model chooses by, its inputs, and the page function it runs."""

import datetime as dt
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from moneythread.meaning.ports import Index, Model
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions.models import TransactionQuery

MONTH_INPUT = {"type": "string", "description": "The calendar month, as YYYY-MM."}
_MONTH = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


class BadInput(Exception):
    """The model's inputs don't make sense for the tool (a month that isn't one)."""


@dataclass(frozen=True)
class ToolContext:
    """What every tool may read: his own data, through the same functions the pages call."""

    database: Database
    user: User
    today: dt.date
    history_starts_on: dt.date | None = None
    # The Transactions filters of the page he's on, for "these".
    page_query: TransactionQuery | None = None
    # The model and index behind search by meaning; None when it's off.
    meaning: tuple[Model, Index] | None = None


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    # The page the numbers come from, named under the answer.
    page: str
    run: Callable[[ToolContext, dict], Awaitable[dict]]
    inputs: dict = field(default_factory=dict)
    required: tuple[str, ...] = ()


def schema(tool: Tool) -> dict:
    """The tool in the OpenAI function shape Workers AI takes."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": {"type": "object", "properties": tool.inputs, "required": list(tool.required)},
        },
    }


def month_of(arguments: dict) -> dt.date:
    given = arguments.get("month")
    match = _MONTH.match(given) if isinstance(given, str) else None
    if match is None:
        raise BadInput("month must be YYYY-MM")
    return dt.date(int(match[1]), int(match[2]), 1)


def no_data(context: ToolContext, month: dt.date) -> dict | None:
    """What a tool says for a month that ends before his history starts: no data, which is not the same as $0."""
    starts = context.history_starts_on
    next_month = dt.date(month.year + month.month // 12, month.month % 12 + 1, 1)
    if starts is not None and next_month <= starts:
        return {"month": f"{month:%Y-%m}", "no_data": _starts_on(starts), **_likely_month(context.today, starts, month)}
    return None


def _likely_month(today: dt.date, starts: dt.date, month: dt.date) -> dict:
    """The same month in the latest year it has begun, when his history reaches it: the model sometimes gets the year
    wrong for "in November"."""
    latest = month.replace(year=today.year if month.month <= today.month else today.year - 1)
    if (latest.year, latest.month) < (starts.year, starts.month):
        return {}
    return {"if_he_named_no_year": f"He means {latest:%Y-%m}. Read that month."}


def part_month(context: ToolContext, month: dt.date) -> dict:
    """What a tool adds for the month his history starts in: set against a whole month, a week of it looks like he
    spent far less."""
    starts = context.history_starts_on
    if starts is not None and month < starts and (starts.year, starts.month) == (month.year, month.month):
        return {"only_part_of_the_month": f"{_starts_on(starts)} Say so before comparing this month with another."}
    return {}


def _starts_on(starts: dt.date) -> str:
    return f"His history starts on {starts:%B} {starts.day}, {starts.year}."
