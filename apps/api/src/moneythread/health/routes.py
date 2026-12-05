from dataclasses import asdict

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from moneythread.deps import get_database
from moneythread.health.service import check_health
from moneythread.platform.database import Database

router = APIRouter()


@router.get("/api/health")
async def health(database: Database = Depends(get_database)) -> JSONResponse:
    report = await check_health(database)
    return JSONResponse(asdict(report), status_code=200 if report.ok else 503)
