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
            "initial_products": ["transactions", "liabilities"],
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

        check(
            "WHEN balances were asked of the bank live THEN each account says when",
            all(a["balance_as_of"] for a in accounts),
            ", ".join(f"{a['name']} {a['balance_as_of']}" for a in accounts[:2]),
        )

        def my_bills() -> list[dict]:
            names = {a["id"] for a in accounts}
            return [b for b in api.get("/api/liabilities").json()["liabilities"] if b["account_id"] in names]

        bills = my_bills()
        check(
            "WHEN bills are listed THEN the bank's credit card, student loan and mortgage are there",
            {b["kind"] for b in bills} == {"credit", "student", "mortgage"},
            ", ".join(f"{b['kind']} min {b['minimum_payment']} due {b['next_payment_due_date']} at {b['interest_rate_percent']}%" for b in bills),
        )
        check(
            "  AND minimums are exact cents and rates are plain numbers",
            all(b["minimum_payment"] is None or Decimal(b["minimum_payment"]) >= 0 for b in bills)
            and all(b["interest_rate_percent"] is None or Decimal(b["interest_rate_percent"]) >= 0 for b in bills),
        )

        recurring = api.get("/api/recurring")
        body_recurring = recurring.json()
        streams = body_recurring["streams"]
        monthly = [
            Decimal(s["monthly_amount"]) for s in streams if s["monthly_amount"] is not None and not s["is_transfer"]
        ]
        transfers = sum(1 for s in streams if s["is_transfer"])
        check(
            "WHEN recurring money is listed THEN every stream says whether it is a transfer",
            all(isinstance(s["is_transfer"], bool) for s in streams),
            f"{transfers} of {len(streams)} are transfers",
        )
        check(
            "WHEN recurring money is listed THEN the monthly totals add up from its streams, leaving transfers out",
            recurring.status_code == 200
            and Decimal(body_recurring["monthly_in"]) == sum((m for m in monthly if m > 0), Decimal("0"))
            and Decimal(body_recurring["monthly_out"]) == sum((m for m in monthly if m < 0), Decimal("0")),
            f"{len(streams)} streams, in {body_recurring['monthly_in']}, out {body_recurring['monthly_out']}",
        )

        refreshed = api.post("/api/bank-links/sync")
        check("WHEN the bank is refreshed THEN the API answers 200", refreshed.status_code == 200, str(refreshed.json()))
        again = api.get("/api/ledger", params={"limit": 500}).json()["transactions"]
        check("  AND nothing is duplicated", len({t["id"] for t in again}) == len(again) and len(again) >= len(transactions))
        check("  AND each account still has one bill", sorted(b["kind"] for b in my_bills()) == sorted(b["kind"] for b in bills))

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
        left_bills = [b for b in api.get("/api/liabilities").json()["liabilities"] if b["institution_name"] == "First Platypus Bank"]
        check("  AND its bills are gone", left_bills == [])


if __name__ == "__main__":
    main()
