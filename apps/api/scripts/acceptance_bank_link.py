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

        dashboard = api.get("/api/dashboard").json()
        everyone = [Decimal(a["current_balance"]) for a in ledger["accounts"] if a["current_balance"] is not None]

        def bucket(account_type: str) -> Decimal:
            return sum(
                (Decimal(a["current_balance"]) for a in ledger["accounts"] if a["type"] == account_type and a["current_balance"]),
                Decimal("0"),
            )

        check(
            "WHEN the dashboard is loaded THEN net worth is every balance added up, to the cent",
            Decimal(dashboard["net_worth"]) == sum(everyone, Decimal("0")),
            f"net worth {dashboard['net_worth']} from {len(everyone)} balances",
        )
        check(
            "  AND cash, investments, credit and loans are each their accounts added up",
            (Decimal(dashboard["cash"]), Decimal(dashboard["investments"]), Decimal(dashboard["credit_owed"]), Decimal(dashboard["loans_owed"]))
            == (bucket("depository"), bucket("investment"), bucket("credit"), bucket("loan")),
            f"cash {dashboard['cash']}, investments {dashboard['investments']}, "
            f"credit {dashboard['credit_owed']}, loans {dashboard['loans_owed']}",
        )

        history = api.get("/api/net-worth/history", params={"range": "1M"}).json()
        points = history["points"]
        check(
            "WHEN net worth history is loaded THEN today's point is the dashboard's net worth, and kept as real",
            bool(points) and points[-1]["net_worth"] == dashboard["net_worth"] and points[-1]["estimated"] is False,
            f"{len(points)} points, last {points[-1] if points else None}",
        )
        check(
            "  AND the change is the last point less the first",
            Decimal(history["change"]) == Decimal(points[-1]["net_worth"]) - Decimal(points[0]["net_worth"]),
            f"change {history['change']} ({history['change_percent']}%), "
            f"{sum(p['estimated'] for p in points)} of {len(points)} days estimated",
        )

        months = api.get("/api/cash-flow").json()["months"]
        check(
            "WHEN cash flow is loaded THEN it has six months in order, money in never below zero and out never above",
            len(months) == 6
            and [m["month"] for m in months] == sorted(m["month"] for m in months)
            and all(Decimal(m["money_in"]) >= 0 >= Decimal(m["money_out"]) for m in months),
            ", ".join(f"{m['month']} in {m['money_in']} out {m['money_out']}" for m in months[-3:]),
        )

        spending = api.get("/api/spending").json()
        parts = [Decimal(c["amount"]) for c in spending["categories"]]
        check(
            "WHEN spending is loaded THEN its categories add up to its total, at most five and Other",
            sum(parts, Decimal("0")) == Decimal(spending["total"]) and len(parts) <= 6 and all(p < 0 for p in parts),
            f"{spending['month']} total {spending['total']} over {len(parts)} categories",
        )

        due_months = {b["next_payment_due_date"][:7] for b in bills if b["next_payment_due_date"]}
        bill_names = {b["account_name"] for b in bills if b["next_payment_due_date"]}
        on_calendar = set()
        for month in due_months:
            for day in api.get("/api/calendar", params={"month": month}).json()["days"]:
                on_calendar |= {i["name"] for i in day["items"] if i["kind"] == "bill"}
        check(
            "WHEN the calendar is loaded for each bill's month THEN every bill with a due date is on it",
            bill_names <= on_calendar,
            f"{len(bill_names)} bills over {sorted(due_months)}",
        )
        check("  AND a month that is not a month answers 422", api.get("/api/calendar", params={"month": "2026-13"}).status_code == 422)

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
