from typing import Protocol
from uuid import UUID

from moneythread.platform.vectorize import Vector


class Model(Protocol):
    """platform.workers_ai.WorkersAi, or a fake in tests."""

    async def embed(self, texts: list[str]) -> list[list[float]]: ...

    async def chat(
        self,
        model: str,
        messages: list[dict],
        *,
        max_tokens: int,
        reasoning_effort: str | None = None,
        timeout_seconds: float = ...,
    ) -> dict: ...


class Index(Protocol):
    """platform.vectorize.VectorIndex, or a fake in tests."""

    name: str

    async def upsert(self, vectors: list[Vector]) -> None: ...

    async def nearest(self, vector: list[float], user_id: UUID, *, top: int) -> list[UUID]: ...

    async def delete(self, ids: list[UUID]) -> None: ...
