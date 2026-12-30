import datetime as dt
from uuid import uuid4

import pytest

from moneythread.categories.models import Category
from moneythread.coin.tools import category_rows
from moneythread.coin.tools.tool import BadInput, ToolContext
from moneythread.platform.models import User
from moneythread.transactions.models import TransactionQuery, TransactionSort

pytestmark = pytest.mark.anyio

READER = User(id=uuid4(), email="reader@example.com")
DECEMBER = dt.date(2026, 12, 1)
NONE = {"count": 0, "money_in": "0.00", "money_out": "0.00", "rows": [], "rows_not_shown": 0, "by_name": []}
PENDING = {"count": 2, "money_in": "0.00", "money_out": "31.50", "rows": [], "rows_not_shown": 0, "by_name": []}
FOUND = {"count": 1, "money_in": "0.00", "money_out": "400.00", "rows": [], "rows_not_shown": 1}


def a_category(name: str, kind: str = "expense") -> Category:
    return Category(id=uuid4(), type=kind, name=name, color="slate", icon="tag", position=0, archived_at=None)  # type: ignore[arg-type]


OTHER, GIFTS, PAY = a_category("Other"), a_category("Family and gifts"), a_category("Paycheck", "income")


def a_context(**overrides) -> ToolContext:
    return ToolContext(database=object(), user=READER, today=dt.date(2026, 12, 12), **overrides)  # type: ignore[arg-type]


@pytest.fixture
def pending() -> dict:
    return dict(NONE)


@pytest.fixture
def asked(monkeypatch, pending):
    """The filters the Transactions page's rows were asked for with."""
    queries: list[TransactionQuery] = []

    async def matching(context, query):
        queries.append(query)
        return dict(pending if query.pending else FOUND)

    async def load_categories(database, user):
        return [OTHER, GIFTS, PAY]

    monkeypatch.setattr(category_rows, "matching", matching)
    monkeypatch.setattr(category_rows, "load_categories", load_categories)
    return queries


async def test_when_a_category_is_opened_for_a_month_then_its_rows_are_transactions_filtered_by_both(asked):
    """Settled rows only, as the Categories page counts them: its total and this one must be the same number."""
    result = await category_rows.TOOL.run(a_context(), {"category": "Other", "month": "2026-12"})

    assert [(query.category_ids, query.months, query.pending) for query in asked] == [
        ((OTHER.id,), (DECEMBER,), False),
        ((OTHER.id,), (DECEMBER,), True),
    ]
    assert result == {"month": "2026-12", "category": "Other"} | FOUND


async def test_when_some_charges_are_still_pending_then_they_come_apart_from_the_total(asked, pending):
    pending.update(PENDING)

    result = await category_rows.TOOL.run(a_context(), {"category": "Other", "month": "2026-12"})

    assert result == {"month": "2026-12", "category": "Other"} | FOUND | {"still_pending": PENDING}


@pytest.mark.parametrize(("name", "descending"), [("Other", False), ("Paycheck", True)])
async def test_when_a_category_is_opened_then_its_largest_payments_come_first(asked, name, descending):
    """Only 20 are named, and the largest is the one that matters; money out is negative, so it sorts the other way."""
    await category_rows.TOOL.run(a_context(), {"category": name, "month": "2026-12"})

    assert (asked[0].sort, asked[0].descending) == (TransactionSort.AMOUNT, descending)


@pytest.mark.parametrize("given", ["family and gifts", "FAMILY AND GIFTS", " Family and gifts "])
async def test_when_the_name_is_written_in_another_case_then_it_is_still_that_category(asked, given):
    result = await category_rows.TOOL.run(a_context(), {"category": given, "month": "2026-12"})

    assert asked[0].category_ids == (GIFTS.id,)
    assert result["category"] == "Family and gifts"


@pytest.mark.parametrize("arguments", [{"category": "Fun"}, {"category": ""}, {"category": 7}, {}])
async def test_when_the_name_is_none_of_his_categories_then_the_model_is_told_the_names_he_has_and_nothing_is_read(asked, arguments):
    with pytest.raises(BadInput, match="Other, Family and gifts"):
        await category_rows.TOOL.run(a_context(), arguments | {"month": "2026-12"})

    assert asked == []


async def test_when_the_month_ends_before_his_history_then_it_says_no_data_and_nothing_is_read(asked):
    result = await category_rows.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"category": "Other", "month": "2026-03"})

    assert result == {"month": "2026-03", "no_data": "His history starts on November 23, 2026."}
    assert asked == []


async def test_when_his_history_starts_partway_through_the_month_then_it_says_so(asked):
    result = await category_rows.TOOL.run(a_context(history_starts_on=dt.date(2026, 12, 9)), {"category": "Other", "month": "2026-12"})

    assert result["only_part_of_the_month"].startswith("His history starts on December 9, 2026.")


async def test_when_the_month_is_not_a_month_then_the_input_is_bad(asked):
    with pytest.raises(BadInput):
        await category_rows.TOOL.run(a_context(), {"category": "Other", "month": "December"})
