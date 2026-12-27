import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.background import BackgroundTask

from moneythread.config import Settings, settings_from_env
from moneythread.deps import get_current_user, get_database, get_settings
from moneythread.meaning.catching_up import catch_up
from moneythread.meaning.finding import find_similar
from moneythread.platform.database import Database
from moneythread.platform.logs import log
from moneythread.platform.models import User
from moneythread.platform.vectorize import VectorIndex
from moneythread.platform.workers_ai import WorkersAi
from moneythread.transactions.models import TransactionQuery
from moneythread.transactions.routes import page_query, transaction_row_json

router = APIRouter(prefix="/api")

READS = {"GET", "HEAD", "OPTIONS"}
# Posts that change nothing: a question to Coin only reads.
READ_ONLY_POSTS = {"/api/coin"}


def meaning_tools(env, settings: Settings) -> tuple[WorkersAi, VectorIndex] | None:
    """The model and the index, when search by meaning is on and this Worker has both bindings."""
    ai, vectorize = getattr(env, "AI", None), getattr(env, "VECTORIZE", None)
    if not settings.ai_search_enabled or not settings.vectorize_index or ai is None or vectorize is None:
        return None
    return WorkersAi(ai, gateway=settings.ai_gateway), VectorIndex(vectorize, settings.vectorize_index)


@router.get("/transactions/similar")
async def get_similar_transactions(
    request: Request,
    query: TransactionQuery = Depends(page_query),
    settings: Settings = Depends(get_settings),
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> dict:
    """Rows that mean what the search says but that its letters didn't find, inside the same filters; 404 when off."""
    if not settings.ai_search_enabled:
        raise HTTPException(404, "Not Found")
    tools = meaning_tools(request.scope.get("env"), settings)
    if tools is None:
        return {"rows": []}
    model, index = tools
    return {"rows": [transaction_row_json(row) for row in await find_similar(database, model, index, user, query)]}


async def keep_up(env, user_id: UUID | None) -> None:
    """Catches the index up with the reader's rows (every reader's when None). Never raises: it runs after the answer
    has gone, and the next run picks up whatever this one missed."""
    tools = meaning_tools(env, settings_from_env(env))
    if tools is None:
        return
    model, index = tools
    started = time.monotonic()
    try:
        caught_up = await catch_up(Database.from_hyperdrive(env.HYPERDRIVE), model, index, user_id)
    except Exception as error:
        log("embeddings_catch_up_failed", level="error", index=index.name, reason=f"{type(error).__name__}: {error}")
        return
    if caught_up.embedded or caught_up.dropped:
        seconds = round(time.monotonic() - started, 3)
        log(
            "embeddings_caught_up",
            index=index.name,
            # Named here: this runs after the request, so the request's own fields are gone.
            user_id=str(user_id) if user_id else None,
            embedded=caught_up.embedded,
            dropped=caught_up.dropped,
            seconds=seconds,
        )


async def catch_up_after_writes(request: Request, call_next):
    """After any change a reader makes through the API, the rows it touched are embedded again: whichever writer
    changed them (a note, a category, a rename, a Refresh), the fingerprint check finds them."""
    response = await call_next(request)
    user = getattr(request.state, "user", None)
    writes = request.method not in READS and request.url.path not in READ_ONLY_POSTS
    if writes and response.status_code < 400 and user is not None:
        response.background = BackgroundTask(keep_up, request.scope.get("env"), user.id)
    return response
