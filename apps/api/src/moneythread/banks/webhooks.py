from dataclasses import dataclass
import datetime as dt
from enum import StrEnum
import json
from typing import Any
from uuid import UUID

from moneythread.banks import bank_links_store
from moneythread.banks.models import BankLink
from moneythread.banks.plaid_client import PlaidError
from moneythread.banks.ports import Cipher, Plaid
from moneythread.banks.syncing import sync_bank_links
from moneythread.banks.webhook_verification import WebhookRejected, key_id, verify
from moneythread.platform.database import Database
from moneythread.platform.logs import log

# Plaid signs with few keys and rotates them by key id, so each Worker asks for a key once.
_keys: dict[str, dict[str, Any]] = {}


@dataclass(frozen=True)
class Webhook:
    type: str
    code: str
    item_id: str | None


class WebhookOutcome(StrEnum):
    SYNCED = "synced"
    FAILED = "failed"
    UNKNOWN_ITEM = "unknown_item"
    IGNORED = "ignored"


async def accept(plaid: Plaid, *, body: bytes, verification: str | None, now: dt.datetime) -> Webhook:
    """What a webhook says, once its signature proves Plaid sent this body.

    Raises WebhookRejected for anything not from Plaid, and PlaidError when Plaid can't hand over its key.
    """
    if not verification:
        raise WebhookRejected("no Plaid-Verification header")
    key = await _key(plaid, key_id(verification), now)
    verify(verification, body, key, now)
    try:
        fields = json.loads(body)
        return Webhook(type=fields["webhook_type"], code=fields["webhook_code"], item_id=fields.get("item_id"))
    except (ValueError, KeyError, TypeError) as error:
        raise WebhookRejected("the body is not a webhook") from error


async def act(plaid: Plaid, cipher: Cipher, database: Database, webhook: Webhook) -> WebhookOutcome:
    """New transaction data runs the full sync, for that one bank; every other webhook is only logged."""
    if (webhook.type, webhook.code) != ("TRANSACTIONS", "SYNC_UPDATES_AVAILABLE") or webhook.item_id is None:
        log("plaid_webhook_ignored", webhook_type=webhook.type, webhook_code=webhook.code)
        return WebhookOutcome.IGNORED
    item_id = webhook.item_id
    link = await database.run(lambda connection: bank_links_store.by_item_id(connection, item_id))
    if link is None:
        log("plaid_webhook_unknown_item", level="warning", webhook_code=webhook.code)
        return WebhookOutcome.UNKNOWN_ITEM
    report = await sync_bank_links(plaid, cipher, database, [link], live_balances=False)
    if report.failed:
        _, code = report.failed[0]
        log("plaid_webhook_sync_failed", level="error", bank_link_id=str(link.id), plaid_error=code)
        return WebhookOutcome.FAILED
    log("plaid_webhook_synced", bank_link_id=str(link.id), upserted=report.total.upserted, removed=report.total.removed)
    return WebhookOutcome.SYNCED


@dataclass(frozen=True)
class AddressReport:
    updated: int
    failed: list[tuple[UUID, str]]


async def point_banks_at(plaid: Plaid, cipher: Cipher, links: list[BankLink], webhook_url: str) -> AddressReport:
    """Gives banks linked before webhooks existed the address; one bank Plaid refuses doesn't stop the rest."""
    updated, failed = 0, []
    for link in links:
        try:
            await plaid.update_item_webhook(cipher.decrypt(link.access_token_encrypted), webhook_url)
        except PlaidError as error:
            failed.append((link.id, error.code))
            continue
        updated += 1
    return AddressReport(updated=updated, failed=failed)


async def _key(plaid: Plaid, kid: str, now: dt.datetime) -> dict[str, Any]:
    if kid not in _keys or _expired(_keys[kid], now):
        try:
            _keys[kid] = await plaid.get_webhook_verification_key(kid)
        except PlaidError as error:
            if error.code == "INVALID_WEBHOOK_VERIFICATION_KEY_ID":
                raise WebhookRejected("signed by a key Plaid doesn't know") from error
            raise
    if _expired(_keys[kid], now):
        raise WebhookRejected("signed by an expired key")
    return _keys[kid]


def _expired(key: dict[str, Any], now: dt.datetime) -> bool:
    expired_at = key.get("expired_at")
    return expired_at is not None and expired_at <= now.timestamp()
