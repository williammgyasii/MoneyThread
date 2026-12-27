from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import Connection

from moneythread.banks.models import RecurringStreamRecord, StreamDirection
from moneythread.banks.plaid_client import RecurringStreams
from moneythread.categories import refiling
from moneythread.categories.models import RowToFile
from moneythread.planning import marks, marks_store, recurring_store
from moneythread.planning.models import Recurring, RecurringStreamView
from moneythread.platform.database import Database
from moneythread.platform.models import User

CENTS = Decimal("0.01")
ZERO = Decimal("0.00")
# Plaid's word for a stream it has seen fewer than three times.
EARLY_DETECTION = "EARLY_DETECTION"
TIMES_A_YEAR = {"WEEKLY": 52, "BIWEEKLY": 26, "SEMI_MONTHLY": 24, "MONTHLY": 12, "ANNUALLY": 1}

def to_recurring_stream_records(streams: RecurringStreams) -> list[RecurringStreamRecord]:
    return [_to_record("inflow", stream) for stream in streams.inflow] + [
        _to_record("outflow", stream) for stream in streams.outflow
    ]


def monthly_amount(frequency: str, amount: Decimal) -> Decimal | None:
    """What a stream comes to in an average month; None when Plaid can't say how often it repeats."""
    times = TIMES_A_YEAR.get(frequency)
    return None if times is None else (amount * times / 12).quantize(CENTS)


def monthly_totals(amounts: list[Decimal | None]) -> tuple[Decimal, Decimal]:
    """Money in and money out per month, added up apart so a payslip can't hide the subscriptions."""
    known = [amount for amount in amounts if amount is not None]
    return sum((a for a in known if a > 0), ZERO), sum((a for a in known if a < 0), ZERO)


def with_policy(rows: list[RecurringStreamView], transfer_categories: frozenset[UUID]) -> list[RecurringStreamView]:
    """His recurring money: filed streams, less those filed as moves between his own accounts and the ones he said
    aren't recurring, with what each comes to per month and whether to ask him (Plaid has only just spotted it)."""
    return [
        replace(
            row,
            monthly_amount=monthly_amount(row.frequency, row.average_amount),
            ask=row.status == EARLY_DETECTION and row.answer is None,
        )
        for row in rows
        if row.answer is not False and row.category_id not in transfer_categories
    ]


def hidden_of(rows: list[RecurringStreamView], transfer_categories: frozenset[UUID]) -> list[RecurringStreamView]:
    """The streams he said aren't recurring; transfers were never shown, so they aren't hidden either."""
    return [row for row in rows if row.answer is False and row.category_id not in transfer_categories]


async def answer(database: Database, user: User, stream_id: UUID, recurring: bool, *, cancelled: bool = False) -> bool:
    """Takes Plaid's stream or his own mark; False when it isn't his. Only what isn't recurring can be cancelled."""
    cancelled = cancelled and not recurring
    return await database.run(
        lambda connection: marks_store.set_stopped(connection, user.id, stream_id, not recurring, cancelled=cancelled)
        or recurring_store.save_answer(connection, user.id, stream_id, recurring, cancelled=cancelled)
    )


async def mark(database: Database, user: User, transaction_id: UUID, frequency: str, purpose: str | None) -> UUID | None:
    """He says one of his transactions repeats; the mark's id, or None when the row isn't his."""
    return await database.run(lambda connection: marks_store.save(connection, user.id, transaction_id, frequency, purpose))


async def unmark(database: Database, user: User, mark_id: UUID) -> bool:
    """He takes back a mark he made by mistake; False when it isn't his."""
    return await database.run(lambda connection: marks_store.remove(connection, user.id, mark_id))


def _filed_streams(connection: Connection, user_id: UUID) -> tuple[list[RecurringStreamView], frozenset[UUID]]:
    """Every stream in the category its rows would be filed in, and which of his categories are transfers."""
    streams = recurring_store.list_active_for_user(connection, user_id)
    rows = [RowToFile(s.id, s.description, s.merchant_name, s.category, s.category_detailed, category_id=None, set_by=None) for s in streams]
    filed = refiling.category_ids_for(connection, user_id, rows)
    return [replace(stream, category_id=filed[stream.id]) for stream in streams], refiling.transfer_category_ids(connection, user_id)


def read_payments(connection: Connection, user_id: UUID, start: date, end: date) -> dict[UUID, list[tuple[date, Decimal, UUID]]]:
    """What each of his streams and marks already paid or brought in from `start` to `end`."""
    paid = recurring_store.payments_between(connection, user_id, start, end)
    for one, payments in marks_store.list_with_payments(connection, user_id):
        paid[one.id] = [(p.date, p.amount, p.id) for p in marks.counted(one, payments) if start <= p.date <= end]
    return paid


def _read_all(connection: Connection, user_id: UUID) -> tuple[list[RecurringStreamView], list[RecurringStreamView]]:
    """What is recurring and what he hid, Plaid's streams and his own marks together, biggest money first. A mark skips
    the transfer rule: he said so himself."""
    streams, transfers = _filed_streams(connection, user_id)
    his = [stream for one, payments in marks_store.list_with_payments(connection, user_id) if (stream := marks.to_stream(one, payments))]
    no_transfers: frozenset[UUID] = frozenset()

    def in_order(rows: list[RecurringStreamView]) -> list[RecurringStreamView]:
        return sorted(rows, key=lambda row: (row.direction, -abs(row.average_amount), row.id))

    return (
        in_order(with_policy(streams, transfers) + with_policy(his, no_transfers)),
        in_order(hidden_of(streams, transfers) + hidden_of(his, no_transfers)),
    )


def read_streams(connection: Connection, user_id: UUID) -> list[RecurringStreamView]:
    """His streams as every page shows them: with policy, each in the category its rows would be filed in."""
    return _read_all(connection, user_id)[0]


async def load_recurring(database: Database, user: User) -> Recurring:
    streams, hidden = await database.run(lambda connection: _read_all(connection, user.id))
    monthly_in, monthly_out = monthly_totals([stream.monthly_amount for stream in streams])
    return Recurring(streams=streams, hidden=hidden, monthly_in=monthly_in, monthly_out=monthly_out)


def _to_record(direction: StreamDirection, plaid: dict[str, Any]) -> RecurringStreamRecord:
    category = plaid.get("personal_finance_category") or {}
    return RecurringStreamRecord(
        plaid_stream_id=plaid["stream_id"],
        plaid_account_id=plaid["account_id"],
        direction=direction,
        description=plaid["description"],
        # Plaid sometimes sends "" for no merchant.
        merchant_name=plaid.get("merchant_name") or None,
        frequency=plaid["frequency"],
        # Plaid reports money out as positive; we store money in as positive.
        average_amount=-_money(plaid["average_amount"]["amount"]),
        last_amount=-_money(plaid["last_amount"]["amount"]),
        iso_currency_code=plaid["average_amount"].get("iso_currency_code"),
        first_date=date.fromisoformat(plaid["first_date"]),
        last_date=date.fromisoformat(plaid["last_date"]),
        predicted_next_date=date.fromisoformat(plaid["predicted_next_date"]) if plaid.get("predicted_next_date") else None,
        is_active=plaid["is_active"],
        status=plaid["status"],
        category=category.get("primary"),
        category_detailed=category.get("detailed"),
        transaction_ids=tuple(plaid.get("transaction_ids") or ()),
    )


def _money(value: float | int) -> Decimal:
    return Decimal(str(value)).quantize(CENTS)
