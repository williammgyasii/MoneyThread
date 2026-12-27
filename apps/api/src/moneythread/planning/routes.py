from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, StringConstraints

from moneythread.deps import get_current_user, get_database
from moneythread.planning import liabilities, recurring
from moneythread.planning.models import LiabilityView, Recurring, RecurringStreamView
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money, percent

router = APIRouter(prefix="/api")


@router.get("/liabilities")
async def get_liabilities(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Credit card and loan bills, soonest due first."""
    bills = await liabilities.load_liabilities(database, user)
    return {"liabilities": [liability_json(bill) for bill in bills]}


@router.get("/recurring")
async def get_recurring(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Money that comes in and goes out on a schedule, with what it adds up to per month."""
    return recurring_json(await recurring.load_recurring(database, user))


class RecurringMark(BaseModel):
    transaction_id: UUID
    frequency: Literal["WEEKLY", "BIWEEKLY", "SEMI_MONTHLY", "MONTHLY", "ANNUALLY"]
    # What it's for, in his words.
    purpose: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


@router.post("/recurring", status_code=201)
async def post_recurring(
    body: RecurringMark, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> dict:
    """He says a transaction repeats; the same name again changes how often and what it's for."""
    mark_id = await recurring.mark(database, user, body.transaction_id, body.frequency, body.purpose or None)
    if mark_id is None:
        raise HTTPException(status_code=404, detail="No such transaction.")
    return {"id": str(mark_id)}


@router.delete("/recurring/{mark_id}", status_code=204)
async def delete_recurring(
    mark_id: UUID, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> Response:
    """Takes back a mark he made; Plaid's own streams can only be answered."""
    if not await recurring.unmark(database, user, mark_id):
        raise HTTPException(status_code=404, detail="No such mark.")
    return Response(status_code=204)


class RecurringAnswer(BaseModel):
    recurring: bool
    # Not recurring because he stopped it.
    cancelled: bool = False


@router.put("/recurring/{stream_id}/answer", status_code=204)
async def put_recurring_answer(
    stream_id: UUID, body: RecurringAnswer, user: User = Depends(get_current_user), database: Database = Depends(get_database)
) -> Response:
    """His answer to "is this recurring?": yes keeps it and stops the question, no takes it off every list."""
    if not await recurring.answer(database, user, stream_id, body.recurring, cancelled=body.cancelled):
        raise HTTPException(status_code=404, detail="No such recurring stream.")
    return Response(status_code=204)


def liability_json(liability: LiabilityView) -> dict:
    return {
        "account_id": str(liability.account_id),
        "account_name": liability.account_name,
        "mask": liability.mask,
        "institution_name": liability.institution_name,
        "kind": liability.kind,
        "minimum_payment": money(liability.minimum_payment),
        "next_payment_due_date": liability.next_payment_due_date.isoformat() if liability.next_payment_due_date else None,
        "last_statement_balance": money(liability.last_statement_balance),
        "interest_rate_percent": percent(liability.interest_rate_percent),
        "is_overdue": liability.is_overdue,
        "iso_currency_code": liability.iso_currency_code,
    }


def recurring_json(recurring: Recurring) -> dict:
    return {
        "streams": [_stream_json(stream) for stream in recurring.streams],
        "hidden": [_stream_json(stream) for stream in recurring.hidden],
        "monthly_in": money(recurring.monthly_in),
        "monthly_out": money(recurring.monthly_out),
    }


def _stream_json(stream: RecurringStreamView) -> dict:
    return {
        "id": str(stream.id),
        "account_name": stream.account_name,
        "direction": stream.direction,
        "description": stream.description,
        "merchant_name": stream.merchant_name,
        "shown_name": stream.shown_name,
        "frequency": stream.frequency,
        "average_amount": money(stream.average_amount),
        "monthly_amount": money(stream.monthly_amount),
        "iso_currency_code": stream.iso_currency_code,
        "last_date": stream.last_date.isoformat(),
        "predicted_next_date": stream.predicted_next_date.isoformat() if stream.predicted_next_date else None,
        "category": stream.category,
        "ask": stream.ask,
        "cancelled": stream.cancelled,
        "category_id": str(stream.category_id) if stream.category_id else None,
        "yours": stream.yours,
        "purpose": stream.purpose,
    }
