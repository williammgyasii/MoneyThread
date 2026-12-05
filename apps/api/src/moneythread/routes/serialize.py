import datetime as dt
from decimal import Decimal

from moneythread.domain import (
    AccountView,
    BankLink,
    CalendarDay,
    LiabilityView,
    MonthFlow,
    NetWorth,
    NetWorthHistory,
    Recurring,
    RecurringStreamView,
    Spending,
    TransactionView,
)


def money(value: Decimal | None) -> str | None:
    """Money leaves as a string: JSON numbers are floats, and floats can't hold cents exactly."""
    return None if value is None else f"{value:.2f}"


def percent(value: Decimal | None) -> str | None:
    """29.990 → "29.99", 6.100 → "6.1": as precise as the bank gave it, without padding."""
    return None if value is None else format(value.normalize(), "f")


def bank_link_json(bank_link: BankLink) -> dict:
    return {
        "id": str(bank_link.id),
        "institution_name": bank_link.institution_name,
        "last_synced_at": bank_link.last_synced_at.isoformat() if bank_link.last_synced_at else None,
    }


def account_json(account: AccountView) -> dict:
    return {
        "id": str(account.id),
        "bank_link_id": str(account.bank_link_id),
        "institution_name": account.institution_name,
        "name": account.name,
        "mask": account.mask,
        "type": account.type,
        "subtype": account.subtype,
        "current_balance": money(account.current_balance),
        "available_balance": money(account.available_balance),
        "iso_currency_code": account.iso_currency_code,
        "balance_as_of": account.balance_as_of.isoformat() if account.balance_as_of else None,
    }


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
        "monthly_in": money(recurring.monthly_in),
        "monthly_out": money(recurring.monthly_out),
    }


def dashboard_json(worth: NetWorth) -> dict:
    return {
        "net_worth": money(worth.net_worth),
        "cash": money(worth.cash),
        "investments": money(worth.investments),
        "credit_owed": money(worth.credit_owed),
        "loans_owed": money(worth.loans_owed),
        "as_of": worth.as_of.isoformat() if worth.as_of else None,
    }


def cash_flow_json(months: list[MonthFlow]) -> dict:
    return {
        "months": [
            {"month": _month(m.month), "money_in": money(m.money_in), "money_out": money(m.money_out)} for m in months
        ]
    }


def spending_json(spending: Spending) -> dict:
    return {
        "month": _month(spending.month),
        "total": money(spending.total),
        "categories": [{"category": c.category, "amount": money(c.amount)} for c in spending.categories],
    }


def calendar_json(month: dt.date, days: list[CalendarDay]) -> dict:
    return {
        "month": _month(month),
        "days": [
            {
                "date": day.date.isoformat(),
                "spent": money(day.spent),
                "items": [
                    {"kind": i.kind, "name": i.name, "amount": money(i.amount), "is_transfer": i.is_transfer}
                    for i in day.items
                ],
            }
            for day in days
        ],
    }


def net_worth_history_json(range_name: str, history: NetWorthHistory) -> dict:
    return {
        "range": range_name,
        "points": [
            {"date": p.date.isoformat(), "net_worth": money(p.net_worth), "estimated": p.estimated} for p in history.points
        ],
        "change": money(history.change),
        "change_percent": None if history.change_percent is None else str(history.change_percent),
    }


def _month(first_day: dt.date) -> str:
    return first_day.strftime("%Y-%m")


def _stream_json(stream: RecurringStreamView) -> dict:
    return {
        "id": str(stream.id),
        "account_name": stream.account_name,
        "direction": stream.direction,
        "description": stream.description,
        "merchant_name": stream.merchant_name,
        "frequency": stream.frequency,
        "average_amount": money(stream.average_amount),
        "monthly_amount": money(stream.monthly_amount),
        "iso_currency_code": stream.iso_currency_code,
        "last_date": stream.last_date.isoformat(),
        "predicted_next_date": stream.predicted_next_date.isoformat() if stream.predicted_next_date else None,
        "category": stream.category,
        "is_transfer": stream.is_transfer,
    }


def transaction_json(transaction: TransactionView) -> dict:
    return {
        "id": str(transaction.id),
        "account_id": str(transaction.account_id),
        "account_name": transaction.account_name,
        "date": transaction.date.isoformat(),
        "name": transaction.name,
        "merchant_name": transaction.merchant_name,
        "amount": money(transaction.amount),
        "iso_currency_code": transaction.iso_currency_code,
        "category": transaction.category,
        "pending": transaction.pending,
    }
