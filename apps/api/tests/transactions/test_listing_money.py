import datetime as dt
from decimal import Decimal
from uuid import uuid4

import pytest

from moneythread.platform.models import User
from moneythread.transactions import listing
from moneythread.transactions.models import DayMoney, MoneyInOut, TransactionQuery

pytestmark = pytest.mark.anyio

READER = User(id=uuid4(), email="reader@example.com")
CONNECTION = object()


class OneConnection:
    async def run(self, work):
        return work(CONNECTION)


async def test_when_money_in_and_out_is_asked_for_some_filters_then_every_row_they_keep_is_added_up(monkeypatch):
    asked = []

    def money_by_day(connection, user_id, query):
        asked.append((connection, user_id, query))
        return [
            DayMoney(dt.date(2026, 12, 3), money_in=Decimal("0.00"), money_out=Decimal("-26.94"), count=1),
            DayMoney(dt.date(2026, 12, 9), money_in=Decimal("0.00"), money_out=Decimal("-88.09"), count=6),
        ]

    monkeypatch.setattr(listing.transactions_store, "money_by_day", money_by_day)
    query = TransactionQuery(search="uber", months=(dt.date(2026, 12, 1),))

    total = await listing.load_money_in_out(OneConnection(), READER, query)  # type: ignore[arg-type]

    assert asked == [(CONNECTION, READER.id, query)]
    assert total == MoneyInOut(money_in=Decimal("0.00"), money_out=Decimal("-115.03"), count=7)
