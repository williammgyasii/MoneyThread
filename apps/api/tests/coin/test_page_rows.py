import datetime as dt
from uuid import uuid4

import pytest

from moneythread.coin.tools import page_rows
from moneythread.coin.tools.tool import ToolContext
from moneythread.platform.models import User
from moneythread.transactions.models import TransactionQuery

pytestmark = pytest.mark.anyio

READER = User(id=uuid4(), email="reader@example.com")
UBER_IN_DECEMBER = TransactionQuery(search="uber", months=(dt.date(2026, 12, 1),))
FOUND = {"count": 7, "money_in": "0.00", "money_out": "115.03", "rows": [], "rows_not_shown": 0, "by_name": []}


def a_context(**overrides) -> ToolContext:
    return ToolContext(database=object(), user=READER, today=dt.date(2026, 12, 12), **overrides)  # type: ignore[arg-type]


@pytest.fixture
def matched(monkeypatch):
    asked = []

    async def matching(context, query):
        asked.append(query)
        return FOUND

    monkeypatch.setattr(page_rows, "matching", matching)
    return asked


async def test_when_he_asks_about_these_on_a_filtered_transactions_page_then_the_rows_under_its_filters_come(matched):
    result = await page_rows.TOOL.run(a_context(page_query=UBER_IN_DECEMBER), {})

    assert matched == [UBER_IN_DECEMBER]
    assert result == FOUND


async def test_when_he_is_not_on_the_transactions_page_then_the_tool_says_there_are_no_rows_on_his_page(matched):
    result = await page_rows.TOOL.run(a_context(), {})

    assert result == {"no_data": "He isn't looking at the Transactions page, so there are no rows on his page."}
    assert matched == []


def test_when_the_tool_is_on_the_menu_then_it_needs_no_inputs_and_names_the_transactions_page():
    assert page_rows.TOOL.page == "Transactions"
    assert page_rows.TOOL.required == ()
