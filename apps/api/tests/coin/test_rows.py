import datetime as dt
from dataclasses import replace
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.coin.tools import rows
from moneythread.coin.tools.tool import ToolContext
from moneythread.platform.models import User
from moneythread.transactions.models import FiledCategory, MoneyInOut, TransactionQuery, TransactionsPage, TransactionView

pytestmark = pytest.mark.anyio

READER = User(id=uuid4(), email="reader@example.com")
TRANSPORT = FiledCategory(id=uuid4(), name="Transport", type="expense", color="#00f", icon="car")
UBER = TransactionView(
    id=uuid4(), account_id=uuid4(), account_name="Checking", account_mask="1111", bank_link_id=uuid4(),
    institution_name="SoFi", bank_has_logo=False, bank_primary_color=None, date=dt.date(2026, 12, 9),
    authorized_date=None, name="UBER *TRIP", merchant_name="Uber", shown_name="Uber", amount=Decimal("-26.94"), iso_currency_code="USD",
    category=None, category_detailed=None, pending=False, logo_url=None, payment_channel="online",
    balance_after=None, first_seen_at=None, datetime=None, authorized_datetime=None, filed=TRANSPORT, category_set_by="plaid", rule_clash=None,
)
REFUND = replace(UBER, id=uuid4(), date=dt.date(2026, 12, 3), name="UBER REFUND", merchant_name=None, shown_name="UBER REFUND", amount=Decimal("5.00"), filed=None)
DECEMBER_UBER = TransactionQuery(search="uber", months=(dt.date(2026, 12, 1),))


def a_context() -> ToolContext:
    return ToolContext(database=object(), user=READER, today=dt.date(2026, 12, 12))  # type: ignore[arg-type]


@pytest.fixture
def loaders(monkeypatch):
    """What the Transactions page's own loaders give: the first page of rows, and the money of every row."""
    asked = {"page": [], "money": []}

    async def load_transactions_page(database, user, query):
        asked["page"].append(query)
        return TransactionsPage(transactions=[UBER, REFUND], total=7, next_cursor=None)

    async def load_money_in_out(database, user, query):
        asked["money"].append(query)
        return MoneyInOut(money_in=Decimal("5.00"), money_out=Decimal("-120.03"), count=7)

    monkeypatch.setattr(rows, "load_transactions_page", load_transactions_page)
    monkeypatch.setattr(rows, "load_money_in_out", load_money_in_out)
    return asked


async def test_when_rows_are_asked_for_some_filters_then_every_matching_rows_money_comes_with_the_first_rows(loaders):
    result = await rows.matching(a_context(), DECEMBER_UBER)

    assert loaders == {"page": [replace(DECEMBER_UBER, page_size=rows.SHOWN)], "money": [DECEMBER_UBER]}
    assert result == {
        "count": 7,
        "money_in": "5.00",
        "money_out": "120.03",
        "rows": [
            {"date": "Wednesday, December 9, 2026", "name": "Uber", "category": "Transport", "money": "out", "amount": "26.94"},
            {"date": "Thursday, December 3, 2026", "name": "UBER REFUND", "category": None, "money": "in", "amount": "5.00"},
        ],
        "rows_not_shown": 5,
    }


async def test_when_every_matching_row_is_in_hand_then_they_come_added_up_by_name_too(monkeypatch):
    uber_eats = replace(UBER, id=uuid4(), merchant_name="Uber Eats", shown_name="Uber Eats", amount=Decimal("-38.74"))

    async def load_transactions_page(database, user, query):
        return TransactionsPage(transactions=[UBER, uber_eats, replace(UBER, id=uuid4(), amount=Decimal("-10.00")), REFUND], total=4, next_cursor=None)

    async def load_money_in_out(database, user, query):
        return MoneyInOut(money_in=Decimal("5.00"), money_out=Decimal("-75.68"), count=4)

    monkeypatch.setattr(rows, "load_transactions_page", load_transactions_page)
    monkeypatch.setattr(rows, "load_money_in_out", load_money_in_out)

    result = await rows.matching(a_context(), DECEMBER_UBER)

    assert result["rows_not_shown"] == 0
    assert result["by_name"] == [
        {"name": "Uber Eats", "count": 1, "money_in": "0.00", "money_out": "38.74"},
        {"name": "Uber", "count": 2, "money_in": "0.00", "money_out": "36.94"},
        {"name": "UBER REFUND", "count": 1, "money_in": "5.00", "money_out": "0.00"},
    ]


async def test_when_some_matching_rows_are_not_in_hand_then_there_is_no_by_name_to_mislead(loaders):
    result = await rows.matching(a_context(), DECEMBER_UBER)

    assert "by_name" not in result


def test_when_a_few_rows_are_added_up_then_money_in_and_out_stay_apart_and_out_has_no_minus():
    assert rows.added_up([UBER, REFUND]) == {"count": 2, "money_in": "5.00", "money_out": "26.94"}
    assert rows.added_up([]) == {"count": 0, "money_in": "0.00", "money_out": "0.00"}


def test_when_he_said_a_payers_names_are_the_same_then_coin_uses_the_name_his_pages_show():
    pay = replace(UBER, name="NORTH HARBOR HEA DES:PAYROLL", merchant_name=None, shown_name="NORTH HARBOR HEA")

    assert rows.row_json(pay)["name"] == "NORTH HARBOR HEA"
