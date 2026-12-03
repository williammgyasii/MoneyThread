from fastapi import APIRouter, Depends, Query

from moneythread.adapters.database import Database
from moneythread.domain import User
from moneythread.routes.deps import get_current_user, get_database
from moneythread.routes.serialize import account_json, bank_link_json, transaction_json
from moneythread.services import ledger

router = APIRouter(prefix="/api")


@router.get("/ledger")
async def get_ledger(
    limit: int = Query(200, ge=1, le=ledger.MAX_TRANSACTIONS),
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    loaded = await ledger.load_ledger(database, user, limit=limit)
    return {
        "bank_links": [bank_link_json(bank_link) for bank_link in loaded.bank_links],
        "accounts": [account_json(account) for account in loaded.accounts],
        "transactions": [transaction_json(transaction) for transaction in loaded.transactions],
    }
