from datetime import date
from decimal import Decimal
from typing import Any

from moneythread.banks.models import LiabilityKind, LiabilityRecord
from moneythread.planning import liabilities_store
from moneythread.planning.models import LiabilityView
from moneythread.platform.database import Database
from moneythread.platform.models import User

CENTS = Decimal("0.01")
PURCHASE_APR = "purchase_apr"

KINDS: tuple[LiabilityKind, ...] = ("credit", "student", "mortgage")

# Plaid fields copied into a column as they are; everything else Plaid sends stays in `details`.
_SHARED_COLUMNS = {"account_id", "next_payment_due_date", "last_payment_amount", "last_payment_date"}
_COLUMNS: dict[LiabilityKind, set[str]] = {
    "credit": _SHARED_COLUMNS | {"minimum_payment_amount", "last_statement_balance", "is_overdue"},
    "student": _SHARED_COLUMNS
    | {"minimum_payment_amount", "last_statement_balance", "is_overdue", "interest_rate_percentage"},
    "mortgage": _SHARED_COLUMNS | {"next_monthly_payment"},
}


def to_liability_records(liabilities: dict[str, Any]) -> list[LiabilityRecord]:
    """Plaid's /liabilities/get block, one record per credit card or loan account."""
    return [_to_record(kind, liability) for kind in KINDS for liability in liabilities.get(kind) or []]


async def load_liabilities(database: Database, user: User) -> list[LiabilityView]:
    return await database.run(lambda connection: liabilities_store.list_for_user(connection, user.id))


def _to_record(kind: LiabilityKind, plaid: dict[str, Any]) -> LiabilityRecord:
    return LiabilityRecord(
        plaid_account_id=plaid["account_id"],
        kind=kind,
        minimum_payment=_money(plaid.get("next_monthly_payment" if kind == "mortgage" else "minimum_payment_amount")),
        next_payment_due_date=_date(plaid.get("next_payment_due_date")),
        last_statement_balance=_money(plaid.get("last_statement_balance")),
        last_payment_amount=_money(plaid.get("last_payment_amount")),
        last_payment_date=_date(plaid.get("last_payment_date")),
        interest_rate_percent=_interest_rate(kind, plaid),
        is_overdue=_is_overdue(kind, plaid),
        details={key: value for key, value in plaid.items() if key not in _COLUMNS[kind]},
    )


def _interest_rate(kind: LiabilityKind, plaid: dict[str, Any]) -> Decimal | None:
    if kind == "credit":
        purchase = next((apr for apr in plaid.get("aprs") or [] if apr.get("apr_type") == PURCHASE_APR), None)
        return _percent(purchase.get("apr_percentage") if purchase else None)
    if kind == "mortgage":
        return _percent((plaid.get("interest_rate") or {}).get("percentage"))
    return _percent(plaid.get("interest_rate_percentage"))


def _is_overdue(kind: LiabilityKind, plaid: dict[str, Any]) -> bool | None:
    if kind == "mortgage":
        # Plaid has no overdue flag for mortgages, only the amount past due.
        past_due = plaid.get("past_due_amount")
        return None if past_due is None else past_due > 0
    return plaid.get("is_overdue")


def _money(value: float | int | None) -> Decimal | None:
    return None if value is None else Decimal(str(value)).quantize(CENTS)


def _percent(value: float | int | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None
