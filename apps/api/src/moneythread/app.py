import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from moneythread.adapters.plaid_client import PlaidError
from moneythread.routes import bank_links, dashboard, health, insights, ledger, money_details

logger = logging.getLogger(__name__)


async def plaid_failed(_request: Request, error: Exception) -> JSONResponse:
    code = error.code if isinstance(error, PlaidError) else "UNKNOWN"
    logger.warning("Plaid call failed: %s", code)
    return JSONResponse({"detail": "The bank connection failed", "plaid_error": code}, status_code=502)


def create_app() -> FastAPI:
    app = FastAPI(title="MoneyThread", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_exception_handler(PlaidError, plaid_failed)
    app.include_router(health.router)
    app.include_router(bank_links.router)
    app.include_router(ledger.router)
    app.include_router(money_details.router)
    app.include_router(dashboard.router)
    app.include_router(insights.router)
    return app
