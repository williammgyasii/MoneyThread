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
    # The merchant, else the bank's text: what every page calls the stream.
    shown_name: str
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
    # He marked it himself, as against Plaid spotting it.
    yours: bool = False
    # What it's for, in his words.
    purpose: str | None = None


@dataclass(frozen=True)
class Mark:
    """A name he said is recurring, from the payment he marked."""

    id: UUID
    direction: str
    frequency: str
    started_on: dt.date
    started_amount: Decimal
    purpose: str | None
    stopped: bool
    cancelled: bool


@dataclass(frozen=True)
class Payment:
    """One of his rows with a mark's name."""

    id: UUID
    date: dt.date
    amount: Decimal
    account_name: str
    description: str
    merchant_name: str | None
    shown_name: str
    iso_currency_code: str | None
    category: str | None
    category_detailed: str | None
    category_id: UUID | None


@dataclass(frozen=True)
class Recurring:
    streams: list[RecurringStreamView]
    # The ones he said aren't recurring, so he can bring one back.
    hidden: list[RecurringStreamView]
    monthly_in: Decimal
    monthly_out: Decimal
