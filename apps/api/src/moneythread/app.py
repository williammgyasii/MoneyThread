import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from moneythread.accounts import routes as accounts_routes
from moneythread.banks import routes as banks_routes
from moneythread.budgets import routes as budgets_routes
from moneythread.categories import routes as categories_routes
from moneythread.coin import routes as coin_routes
from moneythread.banks.plaid_client import PlaidError
from moneythread.health import routes as health_routes
from moneythread.home import routes as home_routes
from moneythread.meaning import routes as meaning_routes
from moneythread.payers import routes as payers_routes
from moneythread.planning import routes as planning_routes
from moneythread.platform import logs
from moneythread.transactions import routes as transactions_routes

logger = logging.getLogger(__name__)


async def plaid_failed(_request: Request, error: Exception) -> JSONResponse:
    code = error.code if isinstance(error, PlaidError) else "UNKNOWN"
    logger.warning("Plaid call failed: %s", code)
    return JSONResponse({"detail": "The bank connection failed", "plaid_error": code}, status_code=502)


def create_app() -> FastAPI:
    app = FastAPI(title="MoneyThread", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_exception_handler(PlaidError, plaid_failed)
    app.middleware("http")(meaning_routes.catch_up_after_writes)
    # Added last, so it wraps the others and their lines carry the request too.
    app.middleware("http")(logs.fields_per_request)
    app.include_router(health_routes.router)
    app.include_router(banks_routes.router)
    app.include_router(accounts_routes.router)
    app.include_router(planning_routes.router)
    app.include_router(home_routes.router)
    # Before transactions: /transactions/similar would otherwise be read as a transaction's id.
    app.include_router(meaning_routes.router)
    app.include_router(transactions_routes.router)
    app.include_router(categories_routes.router)
    app.include_router(budgets_routes.router)
    app.include_router(coin_routes.router)
    app.include_router(payers_routes.router)
    return app
