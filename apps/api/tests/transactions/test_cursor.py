import datetime as dt
from decimal import Decimal
import uuid

import pytest

from moneythread.transactions.cursor import decode_cursor, encode_cursor
from moneythread.transactions.models import TransactionCursor, TransactionSort

ROW_ID = uuid.UUID("6f1c2a43-0000-4000-8000-000000000001")


@pytest.mark.parametrize(
    "cursor",
    [
        TransactionCursor(TransactionSort.DATE, True, dt.date(2026, 11, 30), ROW_ID),
        TransactionCursor(TransactionSort.AMOUNT, False, Decimal("-5.40"), ROW_ID),
        TransactionCursor(TransactionSort.NAME, True, "uber", ROW_ID),
    ],
)
def test_when_a_cursor_is_sent_back_then_it_reads_as_the_same_place(cursor):
    assert decode_cursor(encode_cursor(cursor)) == cursor


@pytest.mark.parametrize("text", ["", "not-a-cursor", "eyJ9", "eyJzb3J0IjogImRhdGUifQ"])
def test_when_a_cursor_is_not_one_we_made_then_it_is_refused(text):
    with pytest.raises(ValueError):
        decode_cursor(text)


def test_when_a_cursor_is_read_then_its_amount_is_exact():
    cursor = TransactionCursor(TransactionSort.AMOUNT, True, Decimal("1234.56"), ROW_ID)

    assert decode_cursor(encode_cursor(cursor)).value == Decimal("1234.56")
