import datetime as dt
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from moneythread.deps import get_current_user, get_database
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money
from moneythread.transactions.cursor import decode_cursor, encode_cursor
from moneythread.transactions.listing import (
    MAX_PAGE_SIZE,
    load_transaction_detail,
    load_transaction_facets,
    load_transactions_page,
)
from moneythread.transactions.models import (
    Direction,
    TransactionDetail,
    TransactionFacets,
    TransactionQuery,
    TransactionSort,
    TransactionsPage,
    TransactionView,
    TransferSide,
)
from moneythread.transactions.visits import last_visit, record_visit

router = APIRouter(prefix="/api")


@router.get("/transactions")
async def get_transactions(
    sort: TransactionSort = TransactionSort.DATE,
    dir: Literal["asc", "desc"] = "desc",
    q: str | None = Query(None, max_length=200),
    page_size: int = Query(50, ge=1, le=MAX_PAGE_SIZE),
    cursor: str | None = None,
    account: list[UUID] = Query([]),
    category: list[str] = Query([]),
    direction: Direction | None = None,
    pending: bool | None = None,
    since: dt.date | None = Query(None, alias="from"),
    until: dt.date | None = Query(None, alias="to"),
    transfers: Literal["hide"] | None = None,
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """One page of the reader's transactions; `next_cursor` asks for the one after it, under the same sort and filters."""
    try:
        after = decode_cursor(cursor) if cursor else None
        query = TransactionQuery(
            sort=sort,
            descending=dir == "desc",
            search=q or None,
            page_size=page_size,
            after=after,
            account_ids=tuple(account),
            categories=tuple(category),
            direction=direction,
            pending=pending,
            since=since,
            until=until,
            hide_own_transfers=transfers == "hide",
        )
        page = await load_transactions_page(database, user, query)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return transactions_page_json(page)


@router.get("/transactions/facets")
async def get_transaction_facets(
    user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """What the filters can pick from."""
    return transaction_facets_json(await load_transaction_facets(database, user))


@router.get("/transactions/seen")
async def get_last_visit(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """The reader's previous visit, read before the page records this one."""
    seen_at = await last_visit(database, user)
    return {"seen_at": seen_at.isoformat() if seen_at else None}


@router.post("/transactions/seen", status_code=204)
async def post_visit(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> Response:
    await record_visit(database, user)
    return Response(status_code=204)


@router.get("/transactions/{transaction_id}")
async def get_transaction(
    transaction_id: UUID, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """One of the reader's transactions with everything kept about it; 404 for anyone else's, as if it didn't exist."""
    detail = await load_transaction_detail(database, user, transaction_id)
    if detail is None:
        raise HTTPException(404, "no such transaction")
    return transaction_detail_json(detail)


def transaction_detail_json(detail: TransactionDetail) -> dict:
    row = transaction_row_json(detail.row)
    return {
        **row,
        "account": {**row["account"], "type": detail.account_type, "subtype": detail.account_subtype},
        "balance_before": money(detail.balance_before),
        "datetime": detail.datetime.isoformat() if detail.datetime else None,
        "authorized_datetime": detail.authorized_datetime.isoformat() if detail.authorized_datetime else None,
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
        "categories": [{"category": c.category, "count": c.count} for c in facets.categories],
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
    return {
        "id": str(transaction.id),
        "date": transaction.date.isoformat(),
        "authorized_date": transaction.authorized_date.isoformat() if transaction.authorized_date else None,
        "name": transaction.name,
        "merchant_name": transaction.merchant_name,
        "amount": money(transaction.amount),
        "iso_currency_code": transaction.iso_currency_code,
        "category": transaction.category,
        "category_detailed": transaction.category_detailed,
        "pending": transaction.pending,
        "logo_url": transaction.logo_url,
        "payment_channel": transaction.payment_channel,
        "balance_after": money(transaction.balance_after),
        "first_seen_at": transaction.first_seen_at.isoformat() if transaction.first_seen_at else None,
        "account": {"id": str(transaction.account_id), "name": transaction.account_name, "mask": transaction.account_mask},
        "bank": bank_json(
            transaction.bank_link_id, transaction.institution_name, transaction.bank_has_logo, transaction.bank_primary_color
        ),
        "counterpart": counterpart_json(transaction.counterpart) if transaction.counterpart else None,
    }


def counterpart_json(side: TransferSide) -> dict:
    return {"id": str(side.id), "account": {"id": str(side.account_id), "name": side.account_name, "mask": side.account_mask}}
