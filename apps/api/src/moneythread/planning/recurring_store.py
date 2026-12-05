from dataclasses import asdict
from uuid import UUID

from sqlalchemy import Connection, delete, func, insert, select

from moneythread.banks.models import RecurringStreamRecord
from moneythread.banks.sync_store import account_ids_for_bank
from moneythread.planning.models import RecurringStreamView
from moneythread.platform.tables import accounts, bank_links, recurring_streams

# Plaid's word for a stream it guessed at and then stopped seeing.
TOMBSTONED = "TOMBSTONED"


def replace_for_bank(connection: Connection, bank_link_id: UUID, records: list[RecurringStreamRecord]) -> None:
    """Makes the bank's recurring streams exactly these, in the caller's transaction."""
    account_ids = account_ids_for_bank(connection, bank_link_id)
    if not account_ids:
        return
    connection.execute(delete(recurring_streams).where(recurring_streams.c.account_id.in_(account_ids.values())))
    rows = []
    for record in records:
        if record.plaid_account_id not in account_ids:
            continue
        row = asdict(record)
        row["account_id"] = account_ids[row.pop("plaid_account_id")]
        rows.append(row)
    if rows:
        connection.execute(insert(recurring_streams).values(rows))


def list_active_for_user(connection: Connection, user_id: UUID) -> list[RecurringStreamView]:
    """Streams still going, biggest money first; monthly_amount and is_transfer are left for the service."""
    statement = (
        select(
            recurring_streams.c.id,
            accounts.c.name.label("account_name"),
            recurring_streams.c.direction,
            recurring_streams.c.description,
            recurring_streams.c.merchant_name,
            recurring_streams.c.frequency,
            recurring_streams.c.average_amount,
            recurring_streams.c.iso_currency_code,
            recurring_streams.c.last_date,
            recurring_streams.c.predicted_next_date,
            recurring_streams.c.category,
            recurring_streams.c.category_detailed,
        )
        .join(accounts, recurring_streams.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(
            bank_links.c.user_id == user_id,
            recurring_streams.c.is_active.is_(True),
            recurring_streams.c.status != TOMBSTONED,
        )
        .order_by(recurring_streams.c.direction, func.abs(recurring_streams.c.average_amount).desc(), recurring_streams.c.id)
    )
    return [
        RecurringStreamView(**row._mapping, monthly_amount=None, is_transfer=False) for row in connection.execute(statement)
    ]
