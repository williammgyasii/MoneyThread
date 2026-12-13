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
    assert logged == {"level": "warning", "event": "scheduled_sync_skipped", "reason": "Plaid or token encryption is not configured"}


async def test_when_the_scheduled_sync_has_run_then_every_readers_rows_are_caught_up(monkeypatch):
    from moneythread import scheduled
    from moneythread.banks.syncing import SyncReport, SyncSummary

    kept_up = []

    async def sync_every_bank(plaid, cipher, database):
        return SyncReport(synced=[], failed=[], unavailable=[], total=SyncSummary(accounts=0, upserted=0, removed=0))

    async def keep_up(env, user_id):
        kept_up.append((env, user_id))

    monkeypatch.setattr(scheduled, "sync_every_bank", sync_every_bank)
    monkeypatch.setattr(scheduled, "keep_up", keep_up)
    monkeypatch.setattr(scheduled.Database, "from_hyperdrive", staticmethod(lambda binding: None))
    env = SimpleNamespace(PLAID_CLIENT_ID="c", PLAID_SECRET="s", TOKEN_ENCRYPTION_KEY="A" * 43 + "=", HYPERDRIVE=NoDatabase())

    await run_scheduled_sync(env)

    assert kept_up == [(env, None)]
