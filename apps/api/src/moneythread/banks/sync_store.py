from dataclasses import asdict, fields
import datetime as dt
from uuid import UUID

from sqlalchemy import Connection, and_, case, delete, func, or_, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert

from moneythread.banks.models import AccountRecord, SyncChanges, TransactionRecord
from moneythread.payers.cleaning import payer_key
from moneythread.platform.tables import accounts, bank_links, transactions

# Rows per insert: Postgres takes at most 65,535 parameters in one statement, and a row has about 22.
UPSERT_BATCH = 1000
UPDATED_FROM_PLAID = [field.name for field in fields(TransactionRecord) if field.name not in ("plaid_transaction_id", "plaid_account_id")]


def account_ids_for_bank(connection: Connection, bank_link_id: UUID) -> dict[str, UUID]:
    """Our account ids by Plaid's, for one bank."""
    return {
        row.plaid_account_id: row.id
        for row in connection.execute(
            select(accounts.c.plaid_account_id, accounts.c.id).where(accounts.c.bank_link_id == bank_link_id)
        )
    }


def apply_sync(
    connection: Connection,
    bank_link_id: UUID,
    changes: SyncChanges,
    *,
    sync_version: int | None = None,
    keep_from: dt.date | None = None,
) -> None:
    """Applies one sync's changes and moves the link's cursor, in the caller's transaction.

    `sync_version` is recorded when the sync walked from where that version needs it to. With `keep_from`, rows posted
    before it are neither stored nor kept: Plaid can't be asked to start later, so a full re-walk sends them again.
    """
    save_accounts(connection, bank_link_id, changes.accounts, live=False)
    account_ids = account_ids_for_bank(connection, bank_link_id)
    upserts = changes.upserts if keep_from is None else [record for record in changes.upserts if record.date >= keep_from]
    _upsert_transactions(connection, account_ids, upserts)
    if keep_from is not None and account_ids:
        connection.execute(
            delete(transactions).where(transactions.c.account_id.in_(account_ids.values()), transactions.c.date < keep_from)
        )
    if account_ids:
        _carry_over_from_pending(connection, list(account_ids.values()))
    if changes.removed_ids and account_ids:
        connection.execute(
            delete(transactions).where(
                transactions.c.plaid_transaction_id.in_(changes.removed_ids),
                transactions.c.account_id.in_(account_ids.values()),
            )
        )
    connection.execute(
        update(bank_links)
        .where(bank_links.c.id == bank_link_id)
        .values(
            sync_cursor=changes.next_cursor,
            last_synced_at=func.now(),
            **({} if sync_version is None else {"sync_version": sync_version}),
        )
    )


def _carry_over_from_pending(connection: Connection, account_ids: list[UUID]) -> None:
    """A posted row takes his note, his own category and his delete from the pending row it replaces, while that row
    still exists."""
    pending = transactions.alias("pending")
    his_pick = and_(pending.c.category_set_by == "you", transactions.c.category_set_by.is_distinct_from("you"))
    connection.execute(
        update(transactions)
        .where(
            transactions.c.pending_transaction_id == pending.c.plaid_transaction_id,
            transactions.c.account_id.in_(account_ids),
            pending.c.account_id.in_(account_ids),
            or_(pending.c.note.is_not(None), pending.c.category_set_by == "you", pending.c.deleted_at.is_not(None)),
        )
        .values(
            note=func.coalesce(transactions.c.note, pending.c.note),
            deleted_at=func.coalesce(transactions.c.deleted_at, pending.c.deleted_at),
            category_id=case((his_pick, pending.c.category_id), else_=transactions.c.category_id),
            category_set_by=case((his_pick, "you"), else_=transactions.c.category_set_by),
        )
    )


def save_accounts(connection: Connection, bank_link_id: UUID, records: list[AccountRecord], *, live: bool) -> None:
    """Adds or updates the bank's accounts; `live` balances were asked of the bank just now and get the time."""
    if not records:
        return
    balance_as_of = func.now() if live else None
    statement = insert(accounts).values(
        [{**asdict(account), "bank_link_id": bank_link_id, "balance_as_of": balance_as_of} for account in records]
    )
    excluded = statement.excluded
    connection.execute(
        statement.on_conflict_do_update(
            index_elements=[accounts.c.plaid_account_id],
            set_={
                "name": excluded.name,
                "official_name": excluded.official_name,
                "mask": excluded.mask,
                "type": excluded.type,
                "subtype": excluded.subtype,
                "current_balance": excluded.current_balance,
                "available_balance": excluded.available_balance,
                "iso_currency_code": excluded.iso_currency_code,
                "balance_as_of": excluded.balance_as_of,
                "updated_at": func.now(),
            },
            where=accounts.c.bank_link_id == excluded.bank_link_id,
        )
    )


def _upsert_transactions(connection: Connection, account_ids: dict[str, UUID], upserts: list[TransactionRecord]) -> None:
    rows = []
    for record in upserts:
        if record.plaid_account_id not in account_ids:
            continue
        row = asdict(record)
        row["account_id"] = account_ids[row.pop("plaid_account_id")]
        row["payer_key"] = payer_key(record.name)
        rows.append(row)
    for start in range(0, len(rows), UPSERT_BATCH):
        statement = insert(transactions).values(rows[start : start + UPSERT_BATCH])
        excluded = statement.excluded
        connection.execute(
            statement.on_conflict_do_update(
                index_elements=[transactions.c.plaid_transaction_id],
                set_={**{name: excluded[name] for name in UPDATED_FROM_PLAID}, "payer_key": excluded.payer_key, "updated_at": func.now()},
                where=and_(
                    transactions.c.account_id == excluded.account_id,
                    tuple_(*(transactions.c[name] for name in UPDATED_FROM_PLAID)).is_distinct_from(
                        tuple_(*(excluded[name] for name in UPDATED_FROM_PLAID))
                    ),
                ),
            )
        )
