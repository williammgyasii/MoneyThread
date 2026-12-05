from fastapi import APIRouter, Depends

from moneythread.accounts import ledger
from moneythread.accounts.models import AccountView
from moneythread.banks.routes import bank_link_json
from moneythread.deps import get_current_user, get_database
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.money_json import money

router = APIRouter(prefix="/api")


@router.get("/ledger")
async def get_ledger(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    loaded = await ledger.load_ledger(database, user)
    return {
        "bank_links": [bank_link_json(bank_link) for bank_link in loaded.bank_links],
        "accounts": [account_json(account) for account in loaded.accounts],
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
