import dataclasses
import datetime as dt
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator

from moneythread.categories.listing import load_categories
from moneythread.coin import asks_store
from moneythread.coin.asking import ask
from moneythread.coin.models import Done, Earlier, Event, Step, Text
from moneythread.coin.page import Page, page_words, read_page
from moneythread.coin.tools.tool import ToolContext
from moneythread.config import Settings
from moneythread.deps import get_current_user, get_database, get_settings
from moneythread.meaning.routes import meaning_tools
from moneythread.platform import users_store
from moneythread.platform.database import Database
from moneythread.platform.logs import log
from moneythread.platform.models import User
from moneythread.platform.months import reader_today
from moneythread.platform.workers_ai import ModelUnavailable, WorkersAi

router = APIRouter(prefix="/api")


class PageAddress(BaseModel):
    """The page he's on: its path, and the parameters it sends to its own API, each name with all its values."""

    path: str = Field(max_length=100)
    params: dict[str, list[str]] = {}


class EarlierTurn(BaseModel):
    """A question he asked earlier in this conversation and the answer's words; the browser holds them, nothing is
    stored."""

    question: str = Field(max_length=500)
    answer: str = Field(max_length=2000)
    # The amounts that answer was warned about.
    unmatched: list[Annotated[str, Field(max_length=40)]] = Field(default=[], max_length=50)


class Question(BaseModel):
    question: str = Field(max_length=500)
    today: dt.date | None = None
    page: PageAddress | None = None
    earlier: list[EarlierTurn] = Field(default=[], max_length=6)

    @field_validator("question")
    @classmethod
    def not_blank(cls, question: str) -> str:
        if not question.strip():
            raise ValueError("Ask a question")
        return question.strip()


def coin_chat(env, settings: Settings) -> WorkersAi | None:
    ai = getattr(env, "AI", None)
    return WorkersAi(ai, gateway=settings.ai_gateway) if ai is not None else None


async def history_starts_on(database: Database, user: User) -> dt.date | None:
    return await database.run(lambda connection: users_store.history_starts_on(connection, user.id))


async def counted(database: Database, user: User, today: dt.date, limit: int) -> bool:
    return await database.run(lambda connection: asks_store.count_question(connection, user.id, today, limit))


@router.post("/coin")
async def post_coin(
    body: Question,
    request: Request,
    settings: Settings = Depends(get_settings),
    user: User = Depends(get_current_user),
    database: Database = Depends(get_database),
) -> StreamingResponse:
    """The answer as it's written, one `data:` line per event (Server-Sent Events); 404 when Coin is off, 429
    once the day's questions are used up. A question counts when it's asked: a model that fails may have cost already."""
    if not settings.ai_coin_enabled:
        raise HTTPException(404, "Not Found")
    env = request.scope.get("env")
    chat = coin_chat(env, settings)
    if chat is None:
        raise HTTPException(503, "Coin isn't answering right now")
    today = reader_today(body.today)
    if not await counted(database, user, today, settings.ai_coin_daily_questions):
        raise HTTPException(429, f"That's today's {settings.ai_coin_daily_questions} questions. Coin is back tomorrow.")
    page = read_page(body.page.path, body.page.params, today) if body.page else None
    context = ToolContext(
        database=database,
        user=user,
        today=today,
        history_starts_on=await history_starts_on(database, user),
        page_query=page.transactions if page else None,
        meaning=meaning_tools(env, settings),
    )
    words = page_words(page, await _category_names(database, user, page)) if page else None
    earlier = [Earlier(turn.question, turn.answer, tuple(turn.unmatched)) for turn in body.earlier]
    events = ask(
        context, chat, settings.ai_coin_model, body.question, page=page, page_words=words, earlier=earlier, thinking=settings.ai_coin_thinking
    )
    # The first event is waited for here, so a model that's down is still a 503 and not a broken stream.
    try:
        first = await anext(events)
    except ModelUnavailable as error:
        raise HTTPException(503, "Coin isn't answering right now") from error
    return StreamingResponse(_lines(first, events), media_type="text/event-stream", headers={"cache-control": "no-store"})


async def _category_names(database: Database, user: User, page: Page) -> dict:
    """Names for the categories the page filters by or has open; none looked up when it has neither."""
    if page.category_id is None and not (page.transactions and page.transactions.category_ids):
        return {}
    return {category.id: category.name for category in await load_categories(database, user)}


async def _lines(first: Event, rest: AsyncIterator[Event]) -> AsyncIterator[str]:
    yield _line(first)
    try:
        async for event in rest:
            yield _line(event)
    except ModelUnavailable:
        yield _data({"type": "error", "message": "cut_off"})
    except Exception as error:
        log("coin_failed", level="error", reason=f"{type(error).__name__}: {error}")
        yield _data({"type": "error", "message": "cut_off"})


def _line(event: Event) -> str:
    match event:
        case Step(page, month):
            return _data({"type": "step", "page": page, "month": _month(month)})
        case Text(text):
            return _data({"type": "text", "text": text})
        case Done(answer):
            used = [{"page": use.page, "month": _month(use.month)} for use in answer.used]
            return _data({"type": "done", "answer": {**dataclasses.asdict(answer), "used": used}})


def _month(month: dt.date | None) -> str | None:
    return f"{month:%Y-%m}" if month else None


def _data(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"
