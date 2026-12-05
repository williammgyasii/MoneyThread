"""plaid-webhooks acceptance: Plaid's Sandbox posts a real webhook through a tunnel, and the laptop syncs that bank.

Needs a Sandbox API (env dev) reachable at TUNNEL_URL, started with PLAID_WEBHOOK_URL=$TUNNEL_URL/api/plaid/webhook,
and the dev branch's DATABASE_URL (to read the test bank's token, never printed).

Usage: cd apps/api && set -a && source .env && set +a && \
       API_URL=http://localhost:8788 TUNNEL_URL=https://….trycloudflare.com DATABASE_URL=… \
       PYTHONPATH=src uv run python scripts/acceptance_webhooks.py
"""

import asyncio
import datetime as dt
import os
import sys
import time
import uuid

import httpx

from moneythread.banks import bank_links_store
from moneythread.banks.plaid_client import PlaidClient
from moneythread.banks.webhooks import point_banks_at
from moneythread.platform.database import Database
from moneythread.platform.token_cipher import TokenCipher
from set_item_webhooks import LaptopHttp

API = os.environ.get("API_URL", "http://localhost:8788")
TUNNEL = os.environ["TUNNEL_URL"].rstrip("/")
PLAID = "https://sandbox.plaid.com"
FIRST_PLATYPUS = "ins_109508"
CREDENTIALS = {"client_id": os.environ["PLAID_CLIENT_ID"], "secret": os.environ["PLAID_SECRET"]}


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}{f'  ({detail})' if detail else ''}")
    if not condition:
        sys.exit(1)


def sandbox(path: str, payload: dict) -> dict:
    response = httpx.post(f"{PLAID}{path}", json={**CREDENTIALS, **payload}, timeout=60)
    response.raise_for_status()
    return response.json()


def wait_for(condition, *, seconds: int) -> float | None:
    started = time.monotonic()
    while time.monotonic() - started < seconds:
        if condition():
            return time.monotonic() - started
        time.sleep(3)
    return None


async def access_token_of(bank_link_id: str) -> tuple[str, list]:
    database = Database.from_url(os.environ["DATABASE_URL"], ssl=True)
    links = [link for link in await database.run(bank_links_store.list_all) if str(link.id) == bank_link_id]
    cipher = TokenCipher.from_base64(os.environ["TOKEN_ENCRYPTION_KEY"])
    return cipher.decrypt(links[0].access_token_encrypted), links


async def point_at_tunnel(links: list) -> int:
    async with httpx.AsyncClient(timeout=60) as client:
        plaid = PlaidClient(environment="sandbox", http=LaptopHttp(client), **CREDENTIALS)
        cipher = TokenCipher.from_base64(os.environ["TOKEN_ENCRYPTION_KEY"])
        report = await point_banks_at(plaid, cipher, links, f"{TUNNEL}/api/plaid/webhook")
    return report.updated


def main() -> None:
    api = httpx.Client(base_url=API, timeout=120)
    hook = httpx.Client(base_url=TUNNEL, timeout=30)

    unsigned = hook.post("/api/plaid/webhook", json={"webhook_type": "TRANSACTIONS", "webhook_code": "SYNC_UPDATES_AVAILABLE", "item_id": "x"})
    check("WHEN someone posts to the address with no signature THEN it is refused with 401", unsigned.status_code == 401)
    forged = hook.post("/api/plaid/webhook", content=b"{}", headers={"plaid-verification": "e30.e30.c2ln"})
    check("WHEN the signature is made up THEN it is refused with 401", forged.status_code == 401)

    # Linked with no webhook, like the 7 prod banks: the address comes from /item/webhook/update.
    public_token = sandbox("/sandbox/public_token/create", {"institution_id": FIRST_PLATYPUS, "initial_products": ["transactions"]})["public_token"]
    linked = api.post("/api/bank-links", json={"public_token": public_token, "institution_id": FIRST_PLATYPUS, "institution_name": "First Platypus Bank"})
    check("WHEN a Sandbox bank is linked THEN the API answers 201", linked.status_code == 201, linked.text[:200])
    bank_link_id = linked.json()["bank_link"]["id"]
    try:
        access_token, links = asyncio.run(access_token_of(bank_link_id))
        check("WHEN the bank is pointed at the address THEN Plaid takes it", asyncio.run(point_at_tunnel(links)) == 1)

        def last_synced() -> str | None:
            banks = api.get("/api/ledger", params={"limit": 1}).json()["bank_links"]
            return next(b["last_synced_at"] for b in banks if b["id"] == bank_link_id)

        before = last_synced()
        description = f"Webhook coffee {uuid.uuid4().hex[:6]}"
        today = dt.date.today().isoformat()
        sandbox("/sandbox/transactions/create", {
            "access_token": access_token,
            "transactions": [{"amount": 4.75, "date_posted": today, "date_transacted": today, "description": description}],
        })

        def arrived() -> bool:
            rows = api.get("/api/transactions", params={"q": description}).json()["transactions"]
            return len(rows) == 1

        took = wait_for(arrived, seconds=120)
        check("WHEN Plaid announces new data THEN the new transaction is stored without a Refresh", took is not None, f"{took:.0f}s" if took else "timed out")
        check("  AND the bank's last sync moved", last_synced() != before)
    finally:
        removed = api.delete(f"/api/bank-links/{bank_link_id}")
        check("WHEN the test bank is unlinked THEN it is gone", removed.status_code == 204)


if __name__ == "__main__":
    main()
