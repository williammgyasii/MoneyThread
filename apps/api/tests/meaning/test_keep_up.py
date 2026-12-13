from types import SimpleNamespace
import json
import uuid

import pytest

from moneythread.config import settings_from_env
from moneythread.meaning import routes as meaning_routes
from moneythread.meaning.catching_up import CaughtUp
from moneythread.platform.vectorize import IndexUnavailable

pytestmark = pytest.mark.anyio

READER = uuid.uuid4()


def an_env(**vars) -> SimpleNamespace:
    return SimpleNamespace(AI=object(), VECTORIZE=object(), HYPERDRIVE=SimpleNamespace(connectionString="postgresql://x/y"), **vars)


@pytest.fixture
def caught_up(monkeypatch):
    seen = []

    async def catch_up(database, model, index, user_id):
        seen.append((index.name, user_id))
        return CaughtUp(embedded=2, dropped=1)

    monkeypatch.setattr(meaning_routes, "catch_up", catch_up)
    monkeypatch.setattr(meaning_routes.Database, "from_hyperdrive", staticmethod(lambda binding: None))
    return seen


async def test_when_search_by_meaning_is_on_then_the_reader_is_caught_up_into_the_configured_index(caught_up):
    await meaning_routes.keep_up(an_env(AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local"), READER)

    assert caught_up == [("moneythread-transactions-local", READER)]


async def test_when_rows_were_caught_up_then_one_line_says_how_many_went_in_and_out_and_how_long_it_took(caught_up, capsys):
    await meaning_routes.keep_up(an_env(AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local"), READER)

    [line] = [json.loads(line) for line in capsys.readouterr().out.splitlines() if "embeddings_caught_up" in line]
    assert (line["index"], line["embedded"], line["dropped"]) == ("moneythread-transactions-local", 2, 1)
    assert line["user_id"] == str(READER)
    assert isinstance(line["seconds"], float)


def test_when_the_worker_names_an_ai_gateway_then_the_model_goes_through_it():
    env = an_env(AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local", AI_GATEWAY="moneythread-local")

    tools = meaning_routes.meaning_tools(env, settings_from_env(env))
    assert tools is not None
    model, _ = tools

    assert model.gateway == "moneythread-local"


async def test_when_search_by_meaning_is_off_then_nothing_is_caught_up(caught_up):
    await meaning_routes.keep_up(an_env(VECTORIZE_INDEX="moneythread-transactions-local"), READER)

    assert caught_up == []


async def test_when_the_worker_has_no_index_binding_then_nothing_is_caught_up(caught_up):
    env = SimpleNamespace(AI=object(), AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local")

    await meaning_routes.keep_up(env, READER)

    assert caught_up == []


async def test_when_catch_up_fails_then_it_is_logged_and_nothing_is_raised(monkeypatch, capsys):
    async def catch_up(database, model, index, user_id):
        raise IndexUnavailable("VECTOR_UPSERT_ERROR")

    monkeypatch.setattr(meaning_routes, "catch_up", catch_up)
    monkeypatch.setattr(meaning_routes.Database, "from_hyperdrive", staticmethod(lambda binding: None))

    await meaning_routes.keep_up(an_env(AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local"), READER)

    assert "embeddings_catch_up_failed" in capsys.readouterr().out
