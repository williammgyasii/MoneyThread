"""The Transactions page's sort, search and filters, read from its address: by the route, and by Coin for "these"."""

import datetime as dt
from collections.abc import Mapping
from typing import Literal, get_origin
from uuid import UUID

from pydantic import BaseModel, Field

from moneythread.platform.months import Month, first_days
from moneythread.platform.weeks import Week, week_span
from moneythread.transactions.cursor import decode_cursor
from moneythread.transactions.listing import MAX_PAGE_SIZE
from moneythread.transactions.models import Direction, TransactionQuery, TransactionSort


class PageFilters(BaseModel):
    """The address's parameters as the page writes them. FastAPI reads a request's query string into it."""

    sort: TransactionSort = TransactionSort.DATE
    dir: Literal["asc", "desc"] = "desc"
    q: str | None = Field(None, max_length=200)
    page_size: int = Field(50, ge=1, le=MAX_PAGE_SIZE)
    cursor: str | None = None
    account: list[UUID] = []
    category: list[UUID] = []
    direction: Direction | None = None
    pending: bool | None = None
    month: list[Month] = []
    week: dt.date | None = None
    transfers: Literal["hide"] | None = None
    stream: UUID | None = None
    deleted: bool = False


def read_query(params: Mapping[str, list[str]]) -> TransactionQuery:
    """An address's parameters, each name with all its values (`parse_qs`); raises ValueError for any the page
    wouldn't send."""
    repeated = {name for name, field in PageFilters.model_fields.items() if get_origin(field.annotation) is list}
    given = {name: values if name in repeated else values[-1] for name, values in params.items() if name in PageFilters.model_fields and values}
    return to_query(PageFilters.model_validate(given))


def to_query(filters: PageFilters) -> TransactionQuery:
    """Raises ValueError for a cursor the API didn't make, or a week outside the one tagged month."""
    months = first_days(filters.month)
    return TransactionQuery(
        sort=filters.sort,
        descending=filters.dir == "desc",
        search=filters.q or None,
        page_size=filters.page_size,
        after=decode_cursor(filters.cursor) if filters.cursor else None,
        account_ids=tuple(filters.account),
        category_ids=tuple(filters.category),
        direction=filters.direction,
        pending=filters.pending,
        months=months,
        week=_week_in(filters.week, months) if filters.week else None,
        hide_own_transfers=filters.transfers == "hide",
        stream_id=filters.stream,
        deleted=filters.deleted,
    )


def _week_in(start: dt.date, months: tuple[dt.date, ...]) -> Week:
    """A week is one of the one tagged month's; across two months its days would belong to neither."""
    if len(months) != 1 or (start.year, start.month) != (months[0].year, months[0].month):
        raise ValueError("a week needs exactly its own month tagged")
    return week_span(start)
