"""Slice 2 acceptance: link a Plaid sandbox bank through the running API, list it, refresh it, unlink it.

Usage (local stack running): cd apps/api && set -a && source .env && set +a && uv run python scripts/acceptance_bank_link.py
"""

import os
import sys
import time
from decimal import Decimal

import httpx

API = os.environ.get("API_URL", "http://localhost:8787")
PLAID = "https://sandbox.plaid.com"
FIRST_PLATYPUS = "ins_109508"


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"{'PASS' if condition else 'FAIL'}  {label}{f'  ({detail})' if detail else ''}")
    if not condition:
        sys.exit(1)


def sandbox_public_token() -> str:
    response = httpx.post(
        f"{PLAID}/sandbox/public_token/create",
        json={
            "client_id": os.environ["PLAID_CLIENT_ID"],
            "secret": os.environ["PLAID_SECRET"],
            "institution_id": FIRST_PLATYPUS,
            "initial_products": ["transactions"],
        },
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["public_token"]


def main() -> None:
    api = httpx.Client(base_url=API, timeout=120)
    started = time.monotonic()

    linked = api.post(
        "/api/bank-links",
        json={
            "public_token": sandbox_public_token(),
            "institution_id": FIRST_PLATYPUS,
            "institution_name": "First Platypus Bank",
        },
    )
    check("WHEN a sandbox bank is linked THEN the API answers 201", linked.status_code == 201, linked.text[:200])
    body = linked.json()
    bank_link_id = body["bank_link"]["id"]
    try:
        check(
            "  AND the first sync brought accounts and transactions",
            body["sync"]["accounts"] > 0 and body["sync"]["upserted"] > 0,
            f"{body['sync']} in {time.monotonic() - started:.1f}s",
        )

        ledger = api.get("/api/ledger", params={"limit": 500}).json()
        accounts = [a for a in ledger["accounts"] if a["bank_link_id"] == bank_link_id]
        check("WHEN accounts are listed THEN the linked bank's accounts are there", len(accounts) > 0, f"{len(accounts)} accounts")
        credit = [a for a in accounts if a["type"] in ("credit", "loan") and a["current_balance"]]
        check(
            "  AND what is owed on credit cards and loans is negative",
            all(Decimal(a["current_balance"]) <= 0 for a in credit) and len(credit) > 0,
            ", ".join(f"{a['name']} {a['current_balance']}" for a in credit[:3]),
        )

        transactions = ledger["transactions"]
        dates = [t["date"] for t in transactions]
        check("WHEN transactions are listed THEN they come newest first", dates == sorted(dates, reverse=True), f"{len(transactions)} rows")
        amounts = [Decimal(t["amount"]) for t in transactions]
        check(
            "  AND spending is negative and income positive",
            any(a < 0 for a in amounts) and any(a > 0 for a in amounts),
            f"out {sum(a for a in amounts if a < 0)}, in {sum(a for a in amounts if a > 0)}",
        )
        check("  AND every amount is exact cents", all(t["amount"].count(".") == 1 and len(t["amount"].split(".")[1]) == 2 for t in transactions))

        refreshed = api.post("/api/bank-links/sync")
        check("WHEN the bank is refreshed THEN the API answers 200", refreshed.status_code == 200, str(refreshed.json()))
        again = api.get("/api/ledger", params={"limit": 500}).json()["transactions"]
        check("  AND nothing is duplicated", len({t["id"] for t in again}) == len(again) and len(again) >= len(transactions))

        check(
            "  AND the link shows when it last synced",
            body["bank_link"]["last_synced_at"] is not None,
            str(body["bank_link"]["last_synced_at"]),
        )
        def last_synced() -> str:
            bank_links = api.get("/api/ledger", params={"limit": 1}).json()["bank_links"]
            return next(b["last_synced_at"] for b in bank_links if b["id"] == bank_link_id)

        before = last_synced()
        scheduled = api.get("/cdn-cgi/handler/scheduled", params={"cron": "0 */6 * * *"})
        check("WHEN the 6-hourly schedule fires THEN the Worker runs it", scheduled.status_code == 200, scheduled.text[:80])
        after = last_synced()
        check("  AND the bank's last sync moves forward", after > before, f"{before} -> {after}")

        check("WHEN the API is asked again afterwards THEN it is still healthy", api.get("/api/health").status_code == 200)
    finally:
        unlinked = api.delete(f"/api/bank-links/{bank_link_id}")
        check("WHEN the bank is unlinked THEN the API answers 204", unlinked.status_code == 204, str(unlinked.status_code))
        left = [a for a in api.get("/api/ledger").json()["accounts"] if a["bank_link_id"] == bank_link_id]
        check("  AND its accounts are gone", left == [])


if __name__ == "__main__":
    main()
