from dataclasses import dataclass
from typing import Any
from uuid import UUID


class IndexUnavailable(Exception):
    """Vectorize answered with an error or not at all."""


@dataclass(frozen=True)
class Vector:
    id: UUID
    values: list[float]
    user_id: UUID


class VectorIndex:
    """The one reach to a Vectorize index (env.VECTORIZE). Vectors are labelled with their reader's id, and every
    search is filtered to it."""

    def __init__(self, binding: Any, name: str):
        self._binding = binding
        self.name = name

    async def upsert(self, vectors: list[Vector]) -> None:
        if not vectors:
            return
        items = [{"id": str(v.id), "values": v.values, "metadata": {"user_id": str(v.user_id)}} for v in vectors]
        await self._call(self._binding.upsert, items)

    async def nearest(self, vector: list[float], user_id: UUID, *, top: int) -> list[UUID]:
        """The reader's ids nearest to `vector`, nearest first."""
        found = await self._call(self._binding.query, vector, {"topK": top, "filter": {"user_id": str(user_id)}})
        return [UUID(match["id"]) for match in found["matches"]]

    async def delete(self, ids: list[UUID]) -> None:
        if ids:
            await self._call(self._binding.deleteByIds, [str(row_id) for row_id in ids])

    async def _call(self, method, *arguments) -> Any:
        try:
            return await method(*arguments)
        except Exception as error:
            raise IndexUnavailable(str(error)) from error
