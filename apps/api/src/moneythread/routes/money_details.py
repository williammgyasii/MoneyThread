from fastapi import APIRouter, Depends

from moneythread.adapters.database import Database
from moneythread.domain import User
from moneythread.routes.deps import get_current_user, get_database
from moneythread.routes.serialize import liability_json, recurring_json
from moneythread.services import liabilities, recurring

router = APIRouter(prefix="/api")


@router.get("/liabilities")
async def get_liabilities(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Credit card and loan bills, soonest due first."""
    bills = await liabilities.load_liabilities(database, user)
    return {"liabilities": [liability_json(bill) for bill in bills]}


@router.get("/recurring")
async def get_recurring(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Money that comes in and goes out on a schedule, with what it adds up to per month."""
    return recurring_json(await recurring.load_recurring(database, user))
