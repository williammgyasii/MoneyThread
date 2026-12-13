"""Brings an index up to date with Postgres: rows whose text changed are embedded again, rows that are gone leave."""

from dataclasses import dataclass
from uuid import UUID

from moneythread.meaning import embeddings_store, wording
from moneythread.meaning.ports import Index, Model
from moneythread.platform.database import Database
from moneythread.platform.vectorize import Vector

# Texts per call to the embedding model.
BATCH = 50
# So one run stays a few seconds: a first run on a big history finishes over the next few.
MOST_PER_RUN = 200


@dataclass(frozen=True)
class CaughtUp:
    embedded: int
    # Vectors of rows gone from Postgres.
    dropped: int


async def catch_up(database: Database, model: Model, index: Index, user_id: UUID | None) -> CaughtUp:
    """The reader's rows (every reader's when None). Raises ModelUnavailable or IndexUnavailable, after which the rows
    not yet saved are simply still stale."""
    stale = await database.run(lambda connection: embeddings_store.stale_rows(connection, user_id, index.name, limit=MOST_PER_RUN))
    for start in range(0, len(stale), BATCH):
        batch = stale[start : start + BATCH]
        vectors = await model.embed([wording.document(row) for row in batch])
        await index.upsert([Vector(id=row.id, values=values, user_id=row.user_id) for row, values in zip(batch, vectors)])
        # Only after Vectorize has them: a failure above leaves these rows stale for the next run.
        await database.run(lambda connection: embeddings_store.save_embedded(connection, batch, index.name))
    gone = await database.run(lambda connection: embeddings_store.left_behind(connection, index.name, limit=MOST_PER_RUN))
    if gone:
        await index.delete(gone)
        await database.run(lambda connection: embeddings_store.forget(connection, gone, index.name))
    return CaughtUp(embedded=len(stale), dropped=len(gone))
