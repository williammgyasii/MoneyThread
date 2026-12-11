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
    status: str = "MATURE"
    # His "is this recurring?" answer; None until he gives one.
    answer: bool | None = None
    # He said it isn't recurring because he stopped it.
    cancelled: bool = False
    ask: bool = False
    # His category its rows would be filed in.
    category_id: UUID | None = None


@dataclass(frozen=True)
class Recurring:
    streams: list[RecurringStreamView]
    # The ones he said aren't recurring, so he can bring one back.
    hidden: list[RecurringStreamView]
    monthly_in: Decimal
    monthly_out: Decimal
