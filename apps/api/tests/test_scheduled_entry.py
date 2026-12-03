import json
from types import SimpleNamespace

import pytest

from moneythread.scheduled import run_scheduled_sync

pytestmark = pytest.mark.anyio


class NoDatabase:
    """An env whose HYPERDRIVE fails if anything tries to reach the database."""

    @property
    def connectionString(self):
        raise AssertionError("the database was reached")


async def test_when_plaid_is_not_configured_then_the_scheduled_sync_logs_it_and_stops(capsys):
    env = SimpleNamespace(PLAID_ENV="sandbox", HYPERDRIVE=NoDatabase())

    report = await run_scheduled_sync(env)

    assert report is None
    logged = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert logged == {"event": "scheduled_sync_skipped", "reason": "Plaid or token encryption is not configured"}
