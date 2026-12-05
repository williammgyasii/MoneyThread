from dataclasses import asdict
from uuid import UUID

from sqlalchemy import Connection, delete, insert, select

from moneythread.banks.models import LiabilityRecord
from moneythread.banks.sync_store import account_ids_for_bank
from moneythread.planning.models import LiabilityView
from moneythread.platform.tables import accounts, bank_links, liabilities


def replace_for_bank(connection: Connection, bank_link_id: UUID, records: list[LiabilityRecord]) -> None:
    """Makes the bank's liabilities exactly these, in the caller's transaction."""
    account_ids = account_ids_for_bank(connection, bank_link_id)
    if not account_ids:
        return
    connection.execute(delete(liabilities).where(liabilities.c.account_id.in_(account_ids.values())))
    rows = []
    for record in records:
        if record.plaid_account_id not in account_ids:
            continue
        row = asdict(record)
        row["account_id"] = account_ids[row.pop("plaid_account_id")]
        rows.append(row)
    if rows:
        connection.execute(insert(liabilities).values(rows))


def list_for_user(connection: Connection, user_id: UUID) -> list[LiabilityView]:
    statement = (
        select(
            liabilities.c.account_id,
            accounts.c.name.label("account_name"),
            accounts.c.mask,
            bank_links.c.institution_name,
            liabilities.c.kind,
            liabilities.c.minimum_payment,
            liabilities.c.next_payment_due_date,
            liabilities.c.last_statement_balance,
            liabilities.c.interest_rate_percent,
            liabilities.c.is_overdue,
            accounts.c.iso_currency_code,
        )
        .join(accounts, liabilities.c.account_id == accounts.c.id)
        .join(bank_links, accounts.c.bank_link_id == bank_links.c.id)
        .where(bank_links.c.user_id == user_id)
        .order_by(liabilities.c.next_payment_due_date.asc().nulls_last(), accounts.c.name)
    )
    return [LiabilityView(**row._mapping) for row in connection.execute(statement)]
