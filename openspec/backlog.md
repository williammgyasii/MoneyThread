# Backlog

Ideas William has raised, in the order he wants them. Each becomes an OpenSpec change when it's next.

## 1. History starts on Nov 23, 2026 (built 12-05, change `history-start`)

Done on prod-copy (4,113 → 132 rows). Prod 12-05: migrated and the day set; the old rows go at the first sync.

## 2. Your own categories, grouped as income and expense (built 12-05, change `own-categories`; prod waits for two decisions and the release)

William wants to file transactions the way he thinks of them, not the way Plaid does, so a budget can track them.

- Plaid's words don't fit his money. Seen on prod-copy since Nov 23:
  - Cloudflare, Google Cloud, Google One, Google Workspace: `GENERAL_SERVICES_OTHER_GENERAL_SERVICES`. To him
    they're subscriptions, though some Cloudflare charges are one-off usage.
  - TapTap Send, under four different names ("PMNT SENT 1121 Tap…", "TAPTAP SEND", "Taptap Send", "PMNT SENT 12/04
    TA…"): `TRANSFER_OUT_WIRE`. To him it's money to friends and family. Plaid doesn't say who receives it, and
    that's fine.
- Categories sit in groups with financial meaning: income (salary, second job …), expenses (subscriptions,
  family support …), and the rest (moves between own accounts).
- Change a row's category in the transaction sheet. The account stays read-only.
- Feeds a budget later: what each category got this month.

Open questions:
- Change one row, or set a rule ("anything from TapTap Send is Family support") that files future rows too?
- Start from Plaid's categories and rename and group them, or start from a short list of his own?
- Does an edit survive Plaid changing the row later (the sync overwrites `category` today)?

## 3. Plaid webhooks (built 12-05, change `plaid-webhooks`; prod waits for the release)

`SYNC_UPDATES_AVAILABLE`, so new rows arrive without waiting for the 6-hour cron. Needs a public endpoint and
Plaid's signed-JWT check. Plaid checks each bank 1–4 times a day on its own schedule (Transactions overview,
"Transactions updates"), so no cron time lines up with it.

## Also open

- Plaid policy question, app icon, OpenSpec 2.3 and the page-cost decision (from transactions-table).
- Logo test: Plaid's CDN once took more than 5 s during a full Playwright run (data-freshness browser findings).
