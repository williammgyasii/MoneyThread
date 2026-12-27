import datetime as dt
from dataclasses import replace
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.coin.tools import find_by_meaning
from moneythread.coin.tools.tool import BadInput, ToolContext
from moneythread.platform.models import User
from moneythread.transactions.models import FiledCategory, TransactionQuery, TransactionView

pytestmark = pytest.mark.anyio

TODAY = dt.date(2026, 12, 12)
READER = User(id=uuid4(), email="reader@example.com")
MEANING = (object(), object())
EATING_OUT = FiledCategory(id=uuid4(), name="Eating out", type="expense", color="#f00", icon="utensils")

DINNER = TransactionView(
    id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
    institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 12, 3),
    authorized_date=None, name="KALA RESTAURANT", merchant_name="Kala", shown_name="Kala", amount=Decimal("-42.10"), iso_currency_code="USD",
    category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="in store",
    balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=EATING_OUT, category_set_by="plaid", rule_clash=None,
)
REFUND = replace(DINNER, id=uuid4(), date=dt.date(2026, 12, 5), name="KALA REFUND", merchant_name=None, shown_name="KALA REFUND", amount=Decimal("5.00"), filed=None)
BY_WORDS = {"count": 7, "money_in": "0.00", "money_out": "115.03", "rows": [], "rows_not_shown": 0}


def a_context(**overrides) -> ToolContext:
    return ToolContext(database=object(), user=READER, today=TODAY, **({"meaning": MEANING} | overrides))  # type: ignore[arg-type]


@pytest.fixture
def searches(monkeypatch):
    """The two halves of the Transactions page's search: its letters, and the rows they missed that mean the same."""
    asked = {"letters": [], "meaning": []}

    async def matching(context, query):
        asked["letters"].append(query)
        return BY_WORDS

    async def find_similar(database, model, index, user, query):
        asked["meaning"].append((model, index, user, query))
        return [DINNER, REFUND]

    monkeypatch.setattr(find_by_meaning, "matching", matching)
    monkeypatch.setattr(find_by_meaning, "find_similar", find_similar)
    return asked


async def test_when_he_describes_rows_in_his_words_then_the_letters_finds_and_the_ones_that_mean_it_come_apart(searches):
    result = await find_by_meaning.TOOL.run(a_context(), {"words": "  dinner with Ama "})

    query = TransactionQuery(search="dinner with Ama")
    assert searches == {"letters": [query], "meaning": [(MEANING[0], MEANING[1], READER, query)]}
    assert result == {
        "by_words": BY_WORDS,
        "also_by_meaning": {
            "count": 2,
            "money_in": "5.00",
            "money_out": "42.10",
            "rows": [
                {"date": "Thursday, December 3, 2026", "name": "Kala", "category": "Eating out", "money": "out", "amount": "42.10"},
                {"date": "Saturday, December 5, 2026", "name": "KALA REFUND", "category": None, "money": "in", "amount": "5.00"},
            ],
        },
    }


async def test_when_a_month_is_given_then_both_halves_keep_to_that_month(searches):
    await find_by_meaning.TOOL.run(a_context(), {"words": "uber", "month": "2026-12"})

    december = TransactionQuery(search="uber", months=(dt.date(2026, 12, 1),))
    assert searches["letters"] == [december]
    assert searches["meaning"][0][3] == december


async def test_when_the_month_ends_before_his_history_starts_then_the_tool_says_no_data_instead_of_zero(searches):
    result = await find_by_meaning.TOOL.run(a_context(history_starts_on=dt.date(2026, 11, 23)), {"words": "uber", "month": "2026-10"})

    assert result == {"month": "2026-10", "no_data": "His history starts on November 23, 2026."}
    assert searches == {"letters": [], "meaning": []}


async def test_when_search_by_meaning_is_off_then_what_the_letters_find_still_answers(searches):
    result = await find_by_meaning.TOOL.run(a_context(meaning=None), {"words": "uber"})

    assert result == {"by_words": BY_WORDS}
    assert searches["meaning"] == []


@pytest.mark.parametrize("arguments", [{}, {"words": "  "}, {"words": 42}])
async def test_when_there_are_no_words_to_search_for_then_the_input_is_bad(searches, arguments):
    with pytest.raises(BadInput):
        await find_by_meaning.TOOL.run(a_context(), arguments)


def test_when_the_tool_is_on_the_menu_then_it_needs_words_and_names_the_transactions_search():
    assert find_by_meaning.TOOL.page == "Search"
    assert find_by_meaning.TOOL.required == ("words",)
