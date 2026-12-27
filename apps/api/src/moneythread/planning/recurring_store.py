from dataclasses import asdict
import datetime as dt
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Connection, and_, delete, exists, func, insert, select
from sqlalchemy.dialects.postgresql import insert as upsert

from moneythread.banks.models import RecurringStreamRecord
from moneythread.banks.sync_store import account_ids_for_bank
from moneythread.payers.cleaning import payer_key
from moneythread.payers.naming import match_name, shown_name
from moneythread.planning.models import RecurringStreamView
from moneythread.platform.tables import accounts, bank_links, recurring_answers, recurring_marks, recurring_stream_transactions, recurring_streams, transactions
from moneythread.transactions.transactions_store import not_deleted

# Plaid's word for a stream it guessed at and then stopped seeing.
TOMBSTONED = "TOMBSTONED"


def replace_for_bank(connection: Connection, bank_link_id: UUID, records: list[RecurringStreamRecord]) -> None:
    """Makes the bank's recurring streams exactly these, in the caller's transaction."""
    account_ids = account_ids_for_bank(connection, bank_link_id)
    if not account_ids:
        return
    connection.execute(delete(recurring_streams).where(recurring_streams.c.account_id.in_(account_ids.values())))
    rows, payments = [], {}
    for record in records:
        if record.plaid_account_id not in account_ids:
            continue
        row = asdict(record)
        row["account_id"] = account_ids[row.pop("plaid_account_id")]
        row["payer_key"] = payer_key(record.description)
        payments[record.plaid_stream_id] = row.pop("transaction_ids")
        rows.append(row)
    if not rows:
        return
    saved = connection.execute(insert(recurring_streams).values(rows).returning(recurring_streams.c.id, recurring_streams.c.plaid_stream_id))
    links = [{"stream_id": id, "plaid_transaction_id": t} for id, plaid_id in saved for t in payments[plaid_id]]
    if links:
        connection.execute(insert(recurring_stream_transactions).values(links))


def list_active_for_user(connection: Connection, user_id: UUID) -> list[RecurringStreamView]:
    """Streams still going, each with his answer if he gave one; monthly_amount and ask are left for the service. One
    with a name he marked himself is left out: his mark speaks for it."""
    marked = exists().where(
        recurring_marks.c.user_id == user_id,
        recurring_marks.c.direction == recurring_streams.c.direction,
        recurring_marks.c.match_name
        == match_name(recurring_streams.c.merchant_name, recurring_streams.c.description, recurring_streams.c.payer_key),
    )
    statement = (
        select(
            recurring_streams.c.id,
            accounts.c.name.label("account_name"),
            recurring_streams.c.direction,
            recurring_streams.c.description,
            recurring_streams.c.merchant_name,
            shown_name(
                recurring_streams.c.merchant_name, recurring_streams.c.description, recurring_streams.c.payer_key, bank_links.c.user_id
            ).label("shown_name"),
            recurring_streams.c.frequency,
            recurring_streams.c.average_amount,
            recurring_streams.c.iso_currency_code,
            recurring_streams.c.last_date,
            recurring_streams.c.predicted_next_date,
            recurring_streams.c.category,
            recurring_streams.c.category_detailed,
            recurring_streams.c.status,
            recurring_answers.c.recurring.label("answer"),
            func.coalesce(recurring_answers.c.cancelled, False).label("cancelled"),
        )
        .join(accounts, recurring_streams.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .outerjoin(
            recurring_answers,
            and_(recurring_answers.c.user_id == bank_links.c.user_id, recurring_answers.c.plaid_stream_id == recurring_streams.c.plaid_stream_id),
        )
        .where(
            bank_links.c.user_id == user_id,
            recurring_streams.c.is_active.is_(True),
            recurring_streams.c.status != TOMBSTONED,
            ~marked,
        )
    )
    return [
        RecurringStreamView(**row._mapping, monthly_amount=None) for row in connection.execute(statement)
    ]


def payments_between(
    connection: Connection, user_id: UUID, start: dt.date, end: dt.date
) -> dict[UUID, list[tuple[dt.date, Decimal, UUID]]]:
    """The payments Plaid counted in each of his streams from `start` to `end` (both included): each one's day, amount
    and our transaction id, by stream, oldest first."""
    statement = (
        select(recurring_stream_transactions.c.stream_id, transactions.c.date, transactions.c.amount, transactions.c.id)
        .join(transactions, transactions.c.plaid_transaction_id == recurring_stream_transactions.c.plaid_transaction_id)
        .join(accounts, transactions.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id, transactions.c.date >= start, transactions.c.date <= end, not_deleted())
        .order_by(transactions.c.date)
    )
    paid: dict[UUID, list[tuple[dt.date, Decimal, UUID]]] = {}
    for stream_id, day, amount, transaction_id in connection.execute(statement):
        paid.setdefault(stream_id, []).append((day, amount, transaction_id))
    return paid


def save_answer(connection: Connection, user_id: UUID, stream_id: UUID, recurring: bool, *, cancelled: bool) -> bool:
    """Keeps his answer for one of his streams, replacing an earlier one; False when the stream isn't his."""
    plaid_stream_id = connection.execute(
        select(recurring_streams.c.plaid_stream_id)
        .join(accounts, recurring_streams.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(recurring_streams.c.id == stream_id, bank_links.c.user_id == user_id)
    ).scalar()
    if plaid_stream_id is None:
        return False
    statement = upsert(recurring_answers).values(user_id=user_id, plaid_stream_id=plaid_stream_id, recurring=recurring, cancelled=cancelled)
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[recurring_answers.c.user_id, recurring_answers.c.plaid_stream_id],
            set_={"recurring": statement.excluded.recurring, "cancelled": statement.excluded.cancelled, "answered_at": func.now()},
        )
    )
    return True
