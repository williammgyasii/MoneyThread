"""What a tool is: a sentence the model chooses by, its inputs, and the page function it runs."""

import datetime as dt
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from moneythread.meaning.ports import Index, Model
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.transactions.models import TransactionQuery

MONTH_INPUT = {"type": "string", "description": "The calendar month, as YYYY-MM (2026-11 is November 2026)."}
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
        return {"month": f"{month:%Y-%m}", "no_data": f"His history starts on {starts:%B} {starts.day}, {starts.year}."}
    return None
