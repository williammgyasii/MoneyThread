from uuid import UUID

import pytest

from moneythread.platform.vectorize import IndexUnavailable, Vector, VectorIndex

pytestmark = pytest.mark.anyio

WILLIAM = UUID("11111111-1111-1111-1111-111111111111")
UBER_ROW = UUID("aaaaaaaa-0000-0000-0000-000000000001")
LYFT_ROW = UUID("aaaaaaaa-0000-0000-0000-000000000002")


class FakeVectorizeBinding:
    """Stands in for env.VECTORIZE: records upserts and queries, answers queries with queued matches, or raises."""

    def __init__(self, matches: list[dict] | None = None, error: Exception | None = None):
        self.matches = matches or []
        self.error = error
        self.upserts: list[list[dict]] = []
        self.queries: list[tuple[list[float], dict]] = []
        self.deletes: list[list[str]] = []

    async def deleteByIds(self, ids: list[str]):
        self.deletes.append(ids)
        return {"mutationId": "m-2"}

    async def upsert(self, vectors: list[dict]):
        if self.error is not None:
            raise self.error
        self.upserts.append(vectors)
        return {"mutationId": "m-1"}

    async def query(self, vector: list[float], options: dict):
        if self.error is not None:
            raise self.error
        self.queries.append((vector, options))
        return {"matches": self.matches, "count": len(self.matches)}


async def test_when_rows_are_upserted_then_each_goes_in_under_its_id_with_its_readers_id():
    binding = FakeVectorizeBinding()

    await VectorIndex(binding, "moneythread-transactions-local").upsert(
        [Vector(id=UBER_ROW, values=[0.1, 0.2], user_id=WILLIAM), Vector(id=LYFT_ROW, values=[0.3, 0.4], user_id=WILLIAM)]
    )

    assert binding.upserts == [
        [
            {"id": str(UBER_ROW), "values": [0.1, 0.2], "metadata": {"user_id": str(WILLIAM)}},
            {"id": str(LYFT_ROW), "values": [0.3, 0.4], "metadata": {"user_id": str(WILLIAM)}},
        ]
    ]


async def test_when_asking_for_the_nearest_then_only_the_readers_vectors_are_searched_and_ids_come_back_nearest_first():
    binding = FakeVectorizeBinding(matches=[{"id": str(LYFT_ROW), "score": 0.71}, {"id": str(UBER_ROW), "score": 0.69}])

    nearest = await VectorIndex(binding, "moneythread-transactions-local").nearest([0.9, 0.1], WILLIAM, top=20)

    assert binding.queries == [([0.9, 0.1], {"topK": 20, "filter": {"user_id": str(WILLIAM)}})]
    assert nearest == [LYFT_ROW, UBER_ROW]


async def test_when_the_index_holds_nothing_of_the_readers_then_there_are_no_ids():
    assert await VectorIndex(FakeVectorizeBinding(), "moneythread-transactions-local").nearest([0.9], WILLIAM, top=20) == []


async def test_when_rows_are_deleted_then_their_ids_go_to_vectorize_as_text():
    binding = FakeVectorizeBinding()

    await VectorIndex(binding, "moneythread-transactions-local").delete([UBER_ROW])

    assert binding.deletes == [[str(UBER_ROW)]]


async def test_when_there_is_nothing_to_delete_or_upsert_then_vectorize_is_not_called():
    binding = FakeVectorizeBinding()
    index = VectorIndex(binding, "moneythread-transactions-local")

    await index.delete([])
    await index.upsert([])

    assert binding.deletes == [] and binding.upserts == []


async def test_when_vectorize_fails_then_the_caller_gets_index_unavailable():
    index = VectorIndex(FakeVectorizeBinding(error=RuntimeError("VECTOR_QUERY_ERROR")), "moneythread-transactions-local")

    with pytest.raises(IndexUnavailable):
        await index.nearest([0.9], WILLIAM, top=20)
    with pytest.raises(IndexUnavailable):
        await index.upsert([Vector(id=UBER_ROW, values=[0.1], user_id=WILLIAM)])
