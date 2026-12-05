from fastapi import APIRouter, Depends

from moneythread.adapters.database import Database
from moneythread.domain import User
from moneythread.routes.deps import get_current_user, get_database
from moneythread.routes.serialize import dashboard_json
from moneythread.services.dashboard import load_dashboard

router = APIRouter(prefix="/api")


@router.get("/dashboard")
async def get_dashboard(user: User = Depends(get_current_user), database: Database = Depends(get_database)) -> dict:
    """Net worth and the buckets it comes from."""
    return dashboard_json(await load_dashboard(database, user))
