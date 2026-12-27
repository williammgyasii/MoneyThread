from dataclasses import replace
import datetime as dt
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from moneythread.categories.picking import NotFound, pick_category

from moneythread.deps import get_current_user, get_database
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money
from moneythread.platform.months import Months, first_days
from moneythread.platform.weeks import Week, week_span
from moneythread.transactions.cursor import decode_cursor, encode_cursor
from moneythread.transactions.listing import (
    MAX_PAGE_SIZE,
    load_transaction_detail,
    load_transaction_facets,
    load_transactions_page,
    load_week_totals,
)
from moneythread.transactions.models import (
    Direction,
    TransactionDetail,
    TransactionFacets,
    TransactionQuery,
    TransactionSort,
    TransactionsPage,
    FiledCategory,
    TransactionView,
    TransferSide,
    WeekTotal,
)
from moneythread.transactions.notes import save_deleted, save_note
from moneythread.transactions.times import bank_time

router = APIRouter(prefix="/api")


def page_query(
    sort: TransactionSort = TransactionSort.DATE,
    dir: Literal["asc", "desc"] = "desc",
    q: str | None = Query(None, max_length=200),
    page_size: int = Query(50, ge=1, le=MAX_PAGE_SIZE),
    cursor: str | None = None,
    account: list[UUID] = Query([]),
    category: list[UUID] = Query([]),
    direction: Direction | None = None,
    pending: bool | None = None,
    month: Months = None,
    week: dt.date | None = None,
    transfers: Literal["hide"] | None = None,
    stream: UUID | None = None,
    deleted: bool = False,
) -> TransactionQuery:
    """The Transactions page's sort, search and filters, as its address carries them."""
    try:
        after = decode_cursor(cursor) if cursor else None
        months = first_days(month)
        return TransactionQuery(
            sort=sort,
            descending=dir == "desc",
            search=q or None,
            page_size=page_size,
            after=after,
            account_ids=tuple(account),
            category_ids=tuple(category),
            direction=direction,
            pending=pending,
            months=months,
            week=_week_in(week, months) if week else None,
            hide_own_transfers=transfers == "hide",
            stream_id=stream,
            deleted=deleted,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/transactions")
async def get_transactions(
    query: TransactionQuery = Depends(page_query),
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """One page of the reader's transactions; `next_cursor` asks for the one after it, under the same sort and filters."""
    try:
        page = await load_transactions_page(database, user, query)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return transactions_page_json(page)


def _week_in(start: dt.date, months: tuple[dt.date, ...]) -> Week:
    """A week is one of the one tagged month's; across two months its days would belong to neither."""
    if len(months) != 1 or (start.year, start.month) != (months[0].year, months[0].month):
        raise ValueError("a week needs exactly its own month tagged")
    return week_span(start)


@router.get("/transactions/weeks")
async def get_transaction_weeks(
    query: TransactionQuery = Depends(page_query),
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """The one tagged month's weeks, each with the money in and out of every row the filters keep. Search and a
    picked week are left out: search also finds rows by meaning, which no total can count."""
    if len(query.months) != 1:
        raise HTTPException(422, "weeks need exactly one month")
    filters = replace(query, search=None, week=None, after=None)
    return {"weeks": [week_total_json(total) for total in await load_week_totals(database, user, filters, query.months[0])]}


def week_total_json(total: WeekTotal) -> dict:
    return {
        "start": total.week.start.isoformat(),
        "end": total.week.end.isoformat(),
        "money_in": money(total.money_in),
        "money_out": money(total.money_out),
        "count": total.count,
    }


@router.get("/transactions/facets")
async def get_transaction_facets(
    month: Months = None, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """What the filters can pick from, counted in the months asked for (none: every month)."""
    return transaction_facets_json(await load_transaction_facets(database, user, first_days(month)))


@router.get("/transactions/{transaction_id}")
async def get_transaction(
    transaction_id: UUID, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """One of the reader's transactions with everything kept about it; 404 for anyone else's, as if it didn't exist."""
    detail = await load_transaction_detail(database, user, transaction_id)
    if detail is None:
        raise HTTPException(404, "no such transaction")
    return transaction_detail_json(detail)


class Note(BaseModel):
    # Empty, or only spaces, takes the note off.
    note: str


@router.put("/transactions/{transaction_id}/note")
async def put_transaction_note(
    transaction_id: UUID, body: Note, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """His own words about one of his rows; 404 for anyone else's row, 422 past 500 characters."""
    try:
        saved = await save_note(database, user, transaction_id, body.note)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    detail = await load_transaction_detail(database, user, transaction_id) if saved else None
    if detail is None:
        raise HTTPException(404, "no such transaction")
    return transaction_detail_json(detail)


class Deleted(BaseModel):
    deleted: bool


@router.put("/transactions/{transaction_id}/deleted")
async def put_transaction_deleted(
    transaction_id: UUID, body: Deleted, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """Deletes one of his rows (hidden, in no total) or restores it; 404 for anyone else's row."""
    saved = await save_deleted(database, user, transaction_id, body.deleted)
    detail = await load_transaction_detail(database, user, transaction_id) if saved else None
    if detail is None:
        raise HTTPException(404, "no such transaction")
    return transaction_detail_json(detail)


class CategoryPick(BaseModel):
    # None hands the row back to the reader's rules and Plaid.
    category_id: UUID | None


@router.patch("/transactions/{transaction_id}")
async def patch_transaction(
    transaction_id: UUID,
    pick: CategoryPick,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Files the row in one of the reader's categories; 404 for anyone else's row or category."""
    try:
        await pick_category(database, user, transaction_id, pick.category_id)
    except NotFound as error:
        raise HTTPException(404, "no such transaction or category") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    detail = await load_transaction_detail(database, user, transaction_id)
    if detail is None:
        raise HTTPException(404, "no such transaction")
    return transaction_row_json(detail.row)


def transaction_detail_json(detail: TransactionDetail) -> dict:
    row = transaction_row_json(detail.row)
    return {
        **row,
        "account": {**row["account"], "type": detail.account_type, "subtype": detail.account_subtype},
        "balance_before": money(detail.balance_before),
        "datetime": detail.row.datetime.isoformat() if detail.row.datetime else None,
        "authorized_datetime": detail.row.authorized_datetime.isoformat() if detail.row.authorized_datetime else None,
        "website": detail.website,
        "category_confidence": detail.category_confidence,
        "original_description": detail.original_description,
        "location": detail.location,
        "payment_meta": detail.payment_meta,
        "counterparties": detail.counterparties,
        "changed_at": detail.changed_at.isoformat(),
    }


def transaction_facets_json(facets: TransactionFacets) -> dict:
    return {
        "accounts": [
            {
                "id": str(account.id),
                "name": account.name,
                "mask": account.mask,
                "bank": bank_json(account.bank_link_id, account.institution_name, account.bank_has_logo, account.bank_primary_color),
            }
            for account in facets.accounts
        ],
        "categories": [{"id": str(c.category_id), "count": c.count} for c in facets.categories],
    }


def bank_json(bank_link_id: UUID, name: str, has_logo: bool, primary_color: str | None) -> dict:
    return {
        "id": str(bank_link_id),
        "name": name,
        "logo_url": f"/api/bank-links/{bank_link_id}/logo" if has_logo else None,
        "primary_color": primary_color,
    }


def transactions_page_json(page: TransactionsPage) -> dict:
    return {
        "transactions": [transaction_row_json(transaction) for transaction in page.transactions],
        "total": page.total,
        "next_cursor": encode_cursor(page.next_cursor) if page.next_cursor else None,
    }


def transaction_row_json(transaction: TransactionView) -> dict:
    time = bank_time(authorized_datetime=transaction.authorized_datetime, datetime=transaction.datetime)
    return {
        "id": str(transaction.id),
        "date": transaction.date.isoformat(),
        "authorized_date": transaction.authorized_date.isoformat() if transaction.authorized_date else None,
        "name": transaction.name,
        "merchant_name": transaction.merchant_name,
        "shown_name": transaction.shown_name,
        "amount": money(transaction.amount),
        "iso_currency_code": transaction.iso_currency_code,
        "category": filed_json(transaction.filed) if transaction.filed else None,
        "category_set_by": transaction.category_set_by,
        "rule_clash": [str(rule_id) for rule_id in transaction.rule_clash or ()],
        "note": transaction.note,
        "deleted": transaction.deleted,
        "plaid_category": transaction.category,
        "plaid_category_detailed": transaction.category_detailed,
        "pending": transaction.pending,
        "logo_url": transaction.logo_url,
        "payment_channel": transaction.payment_channel,
        "balance_after": money(transaction.balance_after),
        "first_seen_at": transaction.first_seen_at.isoformat() if transaction.first_seen_at else None,
        "time": time.isoformat() if time else None,
        "account": {"id": str(transaction.account_id), "name": transaction.account_name, "mask": transaction.account_mask},
        "bank": bank_json(
            transaction.bank_link_id, transaction.institution_name, transaction.bank_has_logo, transaction.bank_primary_color
        ),
        "counterpart": counterpart_json(transaction.counterpart) if transaction.counterpart else None,
    }


def filed_json(filed: FiledCategory) -> dict:
    return {
        "id": str(filed.id),
        "name": filed.name,
        "type": filed.type,
        "color": filed.color,
        "icon": filed.icon,
    }


def counterpart_json(side: TransferSide) -> dict:
    return {"id": str(side.id), "account": {"id": str(side.account_id), "name": side.account_name, "mask": side.account_mask}}
