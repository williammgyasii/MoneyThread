from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

from moneythread.adapters import recurring_store
from moneythread.adapters.database import Database
from moneythread.adapters.plaid_client import RecurringStreams
from moneythread.domain import Recurring, RecurringStreamRecord, StreamDirection, User

CENTS = Decimal("0.01")
ZERO = Decimal("0.00")
TIMES_A_YEAR = {"WEEKLY": 52, "BIWEEKLY": 26, "SEMI_MONTHLY": 24, "MONTHLY": 12, "ANNUALLY": 1}

# Plaid categories for money that stays yours, only moved: counting it would count it twice
# (the card's spending, then paying the card). Payment apps, wires and withdrawals leave you.
OWN_TRANSFERS = {
    "LOAN_PAYMENTS_CREDIT_CARD_PAYMENT",
    "TRANSFER_IN_ACCOUNT_TRANSFER",
    "TRANSFER_OUT_ACCOUNT_TRANSFER",
    "TRANSFER_IN_SAVINGS",
    "TRANSFER_OUT_SAVINGS",
    "TRANSFER_IN_INVESTMENT_AND_RETIREMENT_FUNDS",
    "TRANSFER_OUT_INVESTMENT_AND_RETIREMENT_FUNDS",
}


def to_recurring_stream_records(streams: RecurringStreams) -> list[RecurringStreamRecord]:
    return [_to_record("inflow", stream) for stream in streams.inflow] + [
        _to_record("outflow", stream) for stream in streams.outflow
    ]


def monthly_amount(frequency: str, amount: Decimal) -> Decimal | None:
    """What a stream comes to in an average month; None when Plaid can't say how often it repeats."""
    times = TIMES_A_YEAR.get(frequency)
    return None if times is None else (amount * times / 12).quantize(CENTS)


def is_own_transfer(category_detailed: str | None) -> bool:
    return category_detailed in OWN_TRANSFERS


def monthly_totals(amounts: list[Decimal | None]) -> tuple[Decimal, Decimal]:
    """Money in and money out per month, added up apart so a payslip can't hide the subscriptions."""
    known = [amount for amount in amounts if amount is not None]
    return sum((a for a in known if a > 0), ZERO), sum((a for a in known if a < 0), ZERO)


async def load_recurring(database: Database, user: User) -> Recurring:
    rows = await database.run(lambda connection: recurring_store.list_active_for_user(connection, user.id))
    streams = [
        replace(
            row,
            monthly_amount=monthly_amount(row.frequency, row.average_amount),
            is_transfer=is_own_transfer(row.category_detailed),
        )
        for row in rows
    ]
    monthly_in, monthly_out = monthly_totals([stream.monthly_amount for stream in streams if not stream.is_transfer])
    return Recurring(streams=streams, monthly_in=monthly_in, monthly_out=monthly_out)


def _to_record(direction: StreamDirection, plaid: dict[str, Any]) -> RecurringStreamRecord:
    category = plaid.get("personal_finance_category") or {}
    return RecurringStreamRecord(
        plaid_stream_id=plaid["stream_id"],
        plaid_account_id=plaid["account_id"],
        direction=direction,
        description=plaid["description"],
        # Plaid sometimes sends "" for no merchant.
        merchant_name=plaid.get("merchant_name") or None,
        frequency=plaid["frequency"],
        # Plaid reports money out as positive; we store money in as positive.
        average_amount=-_money(plaid["average_amount"]["amount"]),
        last_amount=-_money(plaid["last_amount"]["amount"]),
        iso_currency_code=plaid["average_amount"].get("iso_currency_code"),
        first_date=date.fromisoformat(plaid["first_date"]),
        last_date=date.fromisoformat(plaid["last_date"]),
        predicted_next_date=date.fromisoformat(plaid["predicted_next_date"]) if plaid.get("predicted_next_date") else None,
        is_active=plaid["is_active"],
        status=plaid["status"],
        category=category.get("primary"),
        category_detailed=category.get("detailed"),
    )


def _money(value: float | int) -> Decimal:
    return Decimal(str(value)).quantize(CENTS)
