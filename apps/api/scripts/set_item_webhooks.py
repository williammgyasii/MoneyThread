"""Gives every linked bank Plaid's webhook address (banks linked before webhooks have none). Run once per environment.

Dry run (default) counts the banks; --apply calls /item/webhook/update for each. Prints counts and Plaid's codes only.

Usage: DATABASE_URL=… PLAID_CLIENT_ID=… PLAID_SECRET=… PLAID_ENV=production TOKEN_ENCRYPTION_KEY=… \
       PLAID_WEBHOOK_URL=https://app.moneythread.org/api/plaid/webhook PYTHONPATH=src uv run python scripts/set_item_webhooks.py [--apply]
"""

import argparse
import asyncio
import os
from typing import Any

import httpx

from moneythread.banks import bank_links_store
from moneythread.banks.plaid_client import PlaidClient
from moneythread.banks.webhooks import point_banks_at
from moneythread.platform.database import Database
from moneythread.platform.http import HttpResponse
from moneythread.platform.token_cipher import TokenCipher


class LaptopHttp:
    """The Http port over httpx: this runs on the laptop, not in the Worker."""

    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def get_json(self, url: str) -> HttpResponse:
        response = await self._client.get(url)
        return HttpResponse(status=response.status_code, body=response.json())

    async def post_json(self, url: str, payload: dict[str, Any]) -> HttpResponse:
        response = await self._client.post(url, json=payload)
        return HttpResponse(status=response.status_code, body=response.json())


async def main(apply: bool) -> None:
    webhook_url = os.environ["PLAID_WEBHOOK_URL"]
    database = Database.from_url(os.environ["DATABASE_URL"], ssl=True)
    links = await database.run(bank_links_store.list_all)
    print(f"{len(links)} bank links; address {webhook_url}")
    if not apply:
        print("Dry run: nothing sent. Run again with --apply.")
        return
    async with httpx.AsyncClient(timeout=60) as client:
        plaid = PlaidClient(
            client_id=os.environ["PLAID_CLIENT_ID"],
            secret=os.environ["PLAID_SECRET"],
            environment=os.environ["PLAID_ENV"],
            http=LaptopHttp(client),
        )
        report = await point_banks_at(plaid, TokenCipher.from_base64(os.environ["TOKEN_ENCRYPTION_KEY"]), links, webhook_url)
    print(f"updated {report.updated}, failed {len(report.failed)}")
    for bank_link_id, code in report.failed:
        print(f"  {bank_link_id}: {code}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="send the address to Plaid (default: count only)")
    asyncio.run(main(parser.parse_args().apply))
