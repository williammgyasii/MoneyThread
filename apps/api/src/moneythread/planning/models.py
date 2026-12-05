from dataclasses import dataclass
import datetime as dt
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class LiabilityView:
    account_id: UUID
    account_name: str
    mask: str | None
    institution_name: str
    kind: str
    minimum_payment: Decimal | None
    next_payment_due_date: dt.date | None
    last_statement_balance: Decimal | None
    interest_rate_percent: Decimal | None
    is_overdue: bool | None
    iso_currency_code: str | None


@dataclass(frozen=True)
class RecurringStreamView:
    id: UUID
    account_name: str
    direction: str
    description: str
    merchant_name: str | None
    frequency: str
    average_amount: Decimal
    monthly_amount: Decimal | None
    iso_currency_code: str | None
    last_date: dt.date
    predicted_next_date: dt.date | None
    category: str | None
    category_detailed: str | None
    # Money moving between your own accounts (a card payment, savings): listed, but not in the totals.
    is_transfer: bool


@dataclass(frozen=True)
class Recurring:
    streams: list[RecurringStreamView]
    monthly_in: Decimal
    monthly_out: Decimal
