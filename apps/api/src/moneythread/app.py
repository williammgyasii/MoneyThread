from fastapi import FastAPI

from moneythread.routes import health


def create_app() -> FastAPI:
    app = FastAPI(title="MoneyThread", docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(health.router)
    return app
