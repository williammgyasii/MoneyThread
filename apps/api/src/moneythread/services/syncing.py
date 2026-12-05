import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from moneythread.adapters import ledger_store, liabilities_store, recurring_store, snapshots_store
from moneythread.adapters.database import Database
from moneythread.adapters.plaid_client import PlaidError
from moneythread.domain import (
    AccountRecord,
    BankLink,
    LiabilityRecord,
    RecurringStreamRecord,
    SyncChanges,
    TransactionRecord,
)
from moneythread.services.liabilities import to_liability_records
from moneythread.services.ports import Cipher, Plaid
from moneythread.services.recurring import to_recurring_stream_records

CENTS = Decimal("0.01")
OWED_ACCOUNT_TYPES = {"credit", "loan"}
MUTATION_DURING_PAGINATION = "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION"
SYNC_ATTEMPTS = 3
FIRST_SYNC_WAITS = 10
FIRST_SYNC_WAIT_SECONDS = 2.0


@dataclass(frozen=True)
class SyncSummary:
    accounts: int
    upserted: int
    removed: int


@dataclass(frozen=True)
class BankSync:
    summary: SyncSummary
    # Plaid products this bank refused, with Plaid's code: {"liabilities": "PRODUCTS_NOT_SUPPORTED"}.
    unavailable: dict[str, str]


def to_transaction_record(plaid: dict[str, Any]) -> TransactionRecord:
    category = plaid.get("personal_finance_category") or {}
    return TransactionRecord(
        plaid_transaction_id=plaid["transaction_id"],
        plaid_account_id=plaid["account_id"],
        date=date.fromisoformat(plaid["date"]),
        authorized_date=date.fromisoformat(plaid["authorized_date"]) if plaid.get("authorized_date") else None,
        name=plaid["name"],
        # Plaid sometimes sends "" for no merchant.
        merchant_name=plaid.get("merchant_name") or None,
        # Plaid reports money out as positive; we store money in as positive.
        amount=-_money(plaid["amount"]),
        iso_currency_code=plaid.get("iso_currency_code"),
        category=category.get("primary"),
        category_detailed=category.get("detailed"),
        pending=plaid["pending"],
    )


def to_account_record(plaid: dict[str, Any]) -> AccountRecord:
    balances = plaid["balances"]
    # Plaid reports what is owed on credit cards and loans as positive; we store it as negative.
    sign = -1 if plaid["type"] in OWED_ACCOUNT_TYPES else 1
    return AccountRecord(
        plaid_account_id=plaid["account_id"],
        name=plaid["name"],
        official_name=plaid.get("official_name"),
        mask=plaid.get("mask"),
        type=plaid["type"],
        subtype=plaid.get("subtype"),
        current_balance=_signed(balances.get("current"), sign),
        available_balance=_signed(balances.get("available"), sign),
        iso_currency_code=balances.get("iso_currency_code"),
    )


async def collect_changes(plaid: Plaid, access_token: str, *, cursor: str | None) -> tuple[SyncChanges, str | None]:
    """Pages through /transactions/sync from `cursor`; returns the changes and Plaid's update status."""
    for attempt in range(SYNC_ATTEMPTS):
        try:
            return await _collect_once(plaid, access_token, cursor)
        except PlaidError as error:
            if error.code != MUTATION_DURING_PAGINATION or attempt == SYNC_ATTEMPTS - 1:
                raise
    raise AssertionError("unreachable")


async def sync_bank_link(
    plaid: Plaid,
    cipher: Cipher,
    database: Database,
    link: BankLink,
    *,
    wait_for_first_data: bool = False,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> BankSync:
    access_token = cipher.decrypt(link.access_token_encrypted)
    changes, status = await collect_changes(plaid, access_token, cursor=link.sync_cursor)
    waits = FIRST_SYNC_WAITS if wait_for_first_data else 0
    while waits and _first_data_pending(changes, status):
        waits -= 1
        await sleep(FIRST_SYNC_WAIT_SECONDS)
        changes, status = await collect_changes(plaid, access_token, cursor=link.sync_cursor)
    details = await fetch_bank_details(plaid, access_token)

    def save(connection) -> None:
        ledger_store.apply_sync(connection, link.id, changes)
        ledger_store.save_accounts(connection, link.id, details.other_accounts, live=False)
        # Last, so the live balances win over the cached ones just written.
        if details.live_balances is not None:
            ledger_store.save_accounts(connection, link.id, details.live_balances, live=True)
        snapshots_store.keep_todays_balances(connection, link.id)
        if details.liabilities is not None:
            liabilities_store.replace_for_bank(connection, link.id, details.liabilities)
        if details.recurring is not None:
            recurring_store.replace_for_bank(connection, link.id, details.recurring)

    await database.run(save)
    summary = SyncSummary(accounts=len(changes.accounts), upserted=len(changes.upserts), removed=len(changes.removed_ids))
    return BankSync(summary=summary, unavailable=details.unavailable)


@dataclass(frozen=True)
class BankDetails:
    """What Plaid knows beyond transactions; None where Plaid refused it, so what we have is kept."""

    live_balances: list[AccountRecord] | None
    # Accounts the transaction sync leaves out (loans have no transactions), with their cached balances.
    other_accounts: list[AccountRecord]
    liabilities: list[LiabilityRecord] | None
    recurring: list[RecurringStreamRecord] | None
    unavailable: dict[str, str]


async def fetch_bank_details(plaid: Plaid, access_token: str) -> BankDetails:
    """Asks for each on its own: a bank with no loans still gets its balances and subscriptions."""
    unavailable: dict[str, str] = {}

    async def attempt(product: str, call: Callable[[], Awaitable[Any]]) -> Any:
        try:
            return await call()
        except PlaidError as error:
            unavailable[product] = error.code
            return None

    balances, liabilities, recurring = await asyncio.gather(
        attempt("balance", lambda: plaid.get_balances(access_token)),
        attempt("liabilities", lambda: plaid.get_liabilities(access_token)),
        attempt("recurring", lambda: plaid.get_recurring_transactions(access_token)),
    )
    return BankDetails(
        live_balances=None if balances is None else [to_account_record(account) for account in balances],
        other_accounts=[] if liabilities is None else [to_account_record(account) for account in liabilities.accounts],
        liabilities=None if liabilities is None else to_liability_records(liabilities.liabilities),
        recurring=None if recurring is None else to_recurring_stream_records(recurring),
        unavailable=unavailable,
    )


@dataclass(frozen=True)
class SyncReport:
    synced: list[UUID]
    failed: list[tuple[UUID, str]]
    unavailable: list[tuple[UUID, str, str]]
    total: SyncSummary


async def sync_bank_links(plaid: Plaid, cipher: Cipher, database: Database, links: list[BankLink]) -> SyncReport:
    """Syncs each bank on its own: one bank Plaid refuses doesn't keep the others stale."""
    synced: list[UUID] = []
    failed: list[tuple[UUID, str]] = []
    unavailable: list[tuple[UUID, str, str]] = []
    total = SyncSummary(accounts=0, upserted=0, removed=0)
    for link in links:
        try:
            bank_sync = await sync_bank_link(plaid, cipher, database, link)
        except PlaidError as error:
            failed.append((link.id, error.code))
            continue
        synced.append(link.id)
        unavailable.extend((link.id, product, code) for product, code in bank_sync.unavailable.items())
        summary = bank_sync.summary
        total = SyncSummary(
            accounts=total.accounts + summary.accounts,
            upserted=total.upserted + summary.upserted,
            removed=total.removed + summary.removed,
        )
    return SyncReport(synced=synced, failed=failed, unavailable=unavailable, total=total)


async def _collect_once(plaid: Plaid, access_token: str, cursor: str | None) -> tuple[SyncChanges, str | None]:
    upserts: dict[str, TransactionRecord] = {}
    removed: list[str] = []
    accounts: list[AccountRecord] = []
    status = None
    next_cursor = cursor
    while True:
        page = await plaid.sync_transactions(access_token, cursor=next_cursor)
        for transaction in page.added + page.modified:
            record = to_transaction_record(transaction)
            upserts[record.plaid_transaction_id] = record
        for transaction_id in page.removed_ids:
            upserts.pop(transaction_id, None)
            removed.append(transaction_id)
        if page.accounts:
            accounts = [to_account_record(account) for account in page.accounts]
        status = page.update_status
        next_cursor = page.next_cursor
        if not page.has_more:
            break
    changes = SyncChanges(accounts=accounts, upserts=list(upserts.values()), removed_ids=removed, next_cursor=next_cursor or "")
    return changes, status


def _first_data_pending(changes: SyncChanges, status: str | None) -> bool:
    return status == "NOT_READY" or (status == "INITIAL_UPDATE_COMPLETE" and not changes.upserts)


def _money(value: float | int) -> Decimal:
    return Decimal(str(value)).quantize(CENTS)


def _signed(value: float | int | None, sign: int) -> Decimal | None:
    return None if value is None else _money(value) * sign
