import base64
import binascii
import datetime as dt
from decimal import Decimal, InvalidOperation
import json
from uuid import UUID

from moneythread.transactions.models import TransactionCursor, TransactionSort


def encode_cursor(cursor: TransactionCursor) -> str:
    value = cursor.value.isoformat() if isinstance(cursor.value, dt.date) else str(cursor.value)
    fields = {"s": cursor.sort.value, "d": cursor.descending, "v": value, "i": str(cursor.id)}
    return base64.urlsafe_b64encode(json.dumps(fields).encode()).decode().rstrip("=")


def decode_cursor(text: str) -> TransactionCursor:
    """Raises ValueError for anything encode_cursor didn't make."""
    try:
        fields = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
        sort = TransactionSort(fields["s"])
        descending = fields["d"]
        if not isinstance(descending, bool):
            raise ValueError("direction is not true or false")
        return TransactionCursor(sort, descending, _sort_value(sort, fields["v"]), UUID(fields["i"]))
    except (binascii.Error, UnicodeDecodeError, KeyError, TypeError, InvalidOperation) as error:
        raise ValueError("not a transactions cursor") from error


def _sort_value(sort: TransactionSort, text: str) -> dt.date | Decimal | str:
    if not isinstance(text, str):
        raise TypeError("the value is not text")
    if sort is TransactionSort.DATE:
        return dt.date.fromisoformat(text)
    if sort is TransactionSort.AMOUNT:
        return Decimal(text)
    return text
