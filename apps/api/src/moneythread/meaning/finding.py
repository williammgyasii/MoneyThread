"""The Similar group: rows that mean what he searched for, which the letters didn't find."""

from dataclasses import replace

from moneythread.meaning import embeddings_store, wording
from moneythread.meaning.ports import Index, Model
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.vectorize import IndexUnavailable
from moneythread.platform.workers_ai import ModelUnavailable, reply_text
from moneythread.transactions.listing import load_by_ids
from moneythread.transactions.models import TransactionQuery, TransactionView

JUDGE_MODEL = "@cf/openai/gpt-oss-120b"
# The spike: with less room to think, 3 of 12 replies came back empty.
JUDGE_MAX_TOKENS = 4000
JUDGE_TIMEOUT_SECONDS = 10
NEAREST = 20
SHORTEST_SEARCH = 3


async def find_similar(database: Database, model: Model, index: Index, user: User, query: TransactionQuery) -> list[TransactionView]:
    """Empty, never an error, when the search is too short or a model or the index is down: the letters still answer."""
    search = (query.search or "").strip()
    if len(search) < SHORTEST_SEARCH:
        return []
    try:
        [vector] = await model.embed([wording.query(search)])
        nearest = await index.nearest(vector, user.id, top=NEAREST)
        rows = await load_by_ids(database, user, replace(query, search=search), nearest)
        if not rows:
            return []
        texts = await database.run(lambda connection: embeddings_store.texts_of(connection, user.id, [row.id for row in rows]))
        candidates = [row for row in rows if row.id in texts]
        reply = await model.chat(
            JUDGE_MODEL,
            wording.judge_messages(search, [texts[row.id].text for row in candidates]),
            max_tokens=JUDGE_MAX_TOKENS,
            reasoning_effort="low",
            timeout_seconds=JUDGE_TIMEOUT_SECONDS,
        )
    except (ModelUnavailable, IndexUnavailable):
        return []
    picked = wording.picked(reply_text(reply), count=len(candidates))
    return [] if picked is None else [candidates[position] for position in picked]
