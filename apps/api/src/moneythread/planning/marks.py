"""What he said is recurring: which of his payments belong to a mark, and when the next one is due."""
import datetime as dt
from decimal import Decimal
from itertools import islice

from moneythread.planning.models import Mark, Payment, RecurringStreamView
from moneythread.planning.schedule import dates_from

CENTS = Decimal("0.01")
# How far from its due date a payment may land and still be that period's: under half a period, so none fits two.
DAYS_OFF = {"WEEKLY": 2, "BIWEEKLY": 4, "SEMI_MONTHLY": 4, "MONTHLY": 7, "ANNUALLY": 15}


def counted(mark: Mark, payments: list[Payment]) -> list[Payment]:
    """The mark's payments among all those with its name, oldest first: the one he marked, then the closest to each due
    date, stepping on from the last one counted. Anything between is an extra purchase."""
    if not payments:
        return []
    last = min(payments, key=lambda p: (abs(p.date - mark.started_on), abs(p.amount - mark.started_amount)))
    kept = [last]
    while (following := _next_payment(last, mark.frequency, payments)) is not None:
        kept.append(following)
        last = following
    return kept


def to_stream(mark: Mark, payments: list[Payment]) -> RecurringStreamView | None:
    """The mark as every page shows recurring money; None when none of its payments are left."""
    kept = counted(mark, payments)
    if not kept:
        return None
    last = kept[-1]
    return RecurringStreamView(
        id=mark.id,
        account_name=last.account_name,
        direction=mark.direction,
        description=last.description,
        merchant_name=last.merchant_name,
        shown_name=last.shown_name,
        frequency=mark.frequency,
        average_amount=(sum((p.amount for p in kept), Decimal(0)) / len(kept)).quantize(CENTS),
        monthly_amount=None,
        iso_currency_code=last.iso_currency_code,
        last_date=last.date,
        predicted_next_date=_due_after(last.date, mark.frequency),
        category=last.category,
        category_detailed=last.category_detailed,
        answer=False if mark.stopped else None,
        cancelled=mark.cancelled,
        category_id=last.category_id,
        yours=True,
        purpose=mark.purpose,
    )


def _next_payment(last: Payment, frequency: str, payments: list[Payment]) -> Payment | None:
    """The first later due date with a payment near it, and the payment closest to it; a missed one is stepped over."""
    later = [p for p in payments if p.date > last.date]
    if not later:
        return None
    reach = dt.timedelta(days=DAYS_OFF[frequency])
    newest = max(p.date for p in later)
    for due in islice(dates_from(last.date, frequency), 1, None):
        near = [p for p in later if abs(p.date - due) <= reach]
        if near:
            return min(near, key=lambda p: (abs(p.date - due), abs(p.amount - last.amount)))
        if due - reach > newest:
            return None
    return None


def _due_after(day: dt.date, frequency: str) -> dt.date:
    return next(islice(dates_from(day, frequency), 1, None))
