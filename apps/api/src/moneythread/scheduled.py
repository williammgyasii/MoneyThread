import json

from moneythread.adapters.database import Database
from moneythread.config import cipher_from_settings, plaid_from_settings, settings_from_env
from moneythread.services.scheduled_sync import sync_every_bank
from moneythread.services.syncing import SyncReport


def _log(event: str, **fields) -> None:
    # Workers Logs indexes JSON lines written to stdout.
    print(json.dumps({"event": event, **fields}))


async def run_scheduled_sync(env) -> SyncReport | None:
    """The cron trigger's entry point: sync every linked bank."""
    settings = settings_from_env(env)
    plaid, cipher = plaid_from_settings(settings), cipher_from_settings(settings)
    if plaid is None or cipher is None:
        _log("scheduled_sync_skipped", reason="Plaid or token encryption is not configured")
        return None
    report = await sync_every_bank(plaid, cipher, Database.from_hyperdrive(env.HYPERDRIVE))
    _log(
        "scheduled_sync_finished",
        synced=len(report.synced),
        failed=[{"bank_link_id": str(bank_link_id), "plaid_error": code} for bank_link_id, code in report.failed],
        unavailable=[
            {"bank_link_id": str(bank_link_id), "product": product, "plaid_error": code}
            for bank_link_id, product, code in report.unavailable
        ],
        upserted=report.total.upserted,
        removed=report.total.removed,
    )
    return report
