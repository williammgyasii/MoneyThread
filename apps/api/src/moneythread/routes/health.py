from dataclasses import asdict

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from moneythread.adapters.database import Database
from moneythread.routes.deps import get_database
from moneythread.services.health import check_health

router = APIRouter()


@router.get("/api/health")
async def health(database: Database = Depends(get_database)) -> JSONResponse:
    report = await check_health(database)
    return JSONResponse(asdict(report), status_code=200 if report.ok else 503)
