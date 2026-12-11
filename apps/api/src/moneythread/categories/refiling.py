"""Files each of a reader's rows again: after a sync, a rule change, or a pick handed back."""

from uuid import UUID

from sqlalchemy import Connection, func, select

from moneythread.categories import categories_store
from moneythread.categories.filing import file_row
from moneythread.categories.models import Filing, RowToFile
from moneythread.categories.starter import FALLBACK_CODE, STARTER
from moneythread.transactions import transactions_store


def refile(connection: Connection, user_id: UUID) -> int:
    """Files every row the reader hasn't filed themselves; returns how many moved. Gives a new reader the starter list."""
    # One refile per reader at a time, until this transaction ends: a webhook's sync and a Refresh can overlap.
    connection.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(f"refile:{user_id}", 0))))
    ensure_starter(connection, user_id)
    rules = categories_store.list_rules(connection, user_id)
    plaid_map = categories_store.plaid_map(connection, user_id)
    fallback = plaid_map[FALLBACK_CODE]
    archived = frozenset(category.id for category in categories_store.list_categories(connection, user_id) if category.archived_at is not None)
    moved: dict[UUID, Filing] = {}
    for row in transactions_store.list_rows_to_file(connection, user_id):
        filing = file_row(row, rules, plaid_map, fallback=fallback, archived=archived)
        if (filing.category_id, filing.set_by, filing.rule_clash) != (row.category_id, row.set_by, row.rule_clash):
            moved[row.id] = filing
    transactions_store.save_filings(connection, moved)
    return len(moved)


def category_ids_for(connection: Connection, user_id: UUID, rows: list[RowToFile]) -> dict[UUID, UUID]:
    """Where each row would be filed by his rules and Plaid's codes, without saving it: for things that aren't rows,
    like a recurring stream, so they show in the same category as their rows."""
    ensure_starter(connection, user_id)
    rules = categories_store.list_rules(connection, user_id)
    plaid_map = categories_store.plaid_map(connection, user_id)
    archived = frozenset(category.id for category in categories_store.list_categories(connection, user_id) if category.archived_at is not None)
    return {row.id: file_row(row, rules, plaid_map, fallback=plaid_map[FALLBACK_CODE], archived=archived).category_id for row in rows}


def transfer_category_ids(connection: Connection, user_id: UUID) -> frozenset[UUID]:
    """His categories for moves between his own accounts, which aren't money in or out."""
    return frozenset(category.id for category in categories_store.list_categories(connection, user_id) if category.type == "transfer")


def ensure_starter(connection: Connection, user_id: UUID) -> None:
    """A reader with no categories yet starts with the short list."""
    if not categories_store.has_categories(connection, user_id):
        categories_store.add_starter(connection, user_id, STARTER)
