from decimal import Decimal

from moneythread.domain import AccountView, BankLink, TransactionView


def money(value: Decimal | None) -> str | None:
    """Money leaves as a string: JSON numbers are floats, and floats can't hold cents exactly."""
    return None if value is None else f"{value:.2f}"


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
