"""Stand-ins for Workers AI and Vectorize in use-case tests: no network, no cost, and they record what they were sent."""

import math
from uuid import UUID

from moneythread.platform.chat_stream import ToolCalls, Words
from moneythread.platform.vectorize import IndexUnavailable, Vector
from moneythread.platform.workers_ai import ModelUnavailable


class FakeModel:
    """Embeds by keyword: a text holding a key of `meanings` gets that key's vector, anything else [0, 0, 1].
    Chats with the queued `replies` in turn (the last one repeats). Streams the queued `streams` in turn, one per
    call; an exception in a stream is raised when its turn comes, as a stream that breaks halfway."""

    def __init__(
        self,
        meanings: dict[str, list[float]] | None = None,
        replies: list[str] | None = None,
        streams: list[list[Words | ToolCalls | Exception]] | None = None,
        down: bool = False,
    ):
        self.meanings = meanings or {}
        self.replies = replies or []
        self.streams = streams or []
        self.down = down
        self.embedded: list[list[str]] = []
        self.chats: list[list[dict]] = []
        self.streamed: list[dict] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self.down:
            raise ModelUnavailable("down")
        self.embedded.append(texts)
        return [next((v for key, v in self.meanings.items() if key in text), [0.0, 0.0, 1.0]) for text in texts]

    async def chat(self, model: str, messages: list[dict], **options) -> dict:
        if self.down:
            raise ModelUnavailable("down")
        self.chats.append(messages)
        reply = self.replies[min(len(self.chats), len(self.replies)) - 1]
        return {"choices": [{"message": {"role": "assistant", "content": reply}}]}

    async def chat_stream(self, model: str, messages: list[dict], *, tools: list[dict], **options):
        if self.down:
            raise ModelUnavailable("down")
        # A copy: the caller keeps adding to its list after the call.
        self.streamed.append({"model": model, "messages": [dict(m) for m in messages], "tools": tools, **options})
        for piece in self.streams[min(len(self.streamed), len(self.streams)) - 1]:
            if isinstance(piece, Exception):
                raise piece
            yield piece


class FakeIndex:
    """An in-memory Vectorize index: cosine nearness, filtered to the reader."""

    def __init__(self, name: str = "moneythread-transactions-local", down: bool = False):
        self.name = name
        self.down = down
        self.vectors: dict[UUID, Vector] = {}
        self.upserts = 0
        self.deleted: list[UUID] = []

    async def upsert(self, vectors: list[Vector]) -> None:
        if self.down:
            raise IndexUnavailable("down")
        self.upserts += 1
        self.vectors.update({vector.id: vector for vector in vectors})

    async def nearest(self, vector: list[float], user_id: UUID, *, top: int) -> list[UUID]:
        if self.down:
            raise IndexUnavailable("down")
        theirs = [v for v in self.vectors.values() if v.user_id == user_id]
        theirs.sort(key=lambda v: -_cosine(vector, v.values))
        return [v.id for v in theirs[:top]]

    async def delete(self, ids: list[UUID]) -> None:
        if self.down:
            raise IndexUnavailable("down")
        self.deleted.extend(ids)
        for row_id in ids:
            self.vectors.pop(row_id, None)


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1)
