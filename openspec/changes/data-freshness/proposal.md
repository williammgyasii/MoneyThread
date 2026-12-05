## Why

**Story.** As William, I want to see which transactions are new since I last looked, when MoneyThread first saw
each one, and how fresh each bank's data is, so that I know what to trust today, and so that the AI advisor
later has "when did we learn this" as context, not just "when did it happen".

Today a row only has `updated_at`, which every sync rewrites even when nothing changed, so it can't say
"new" or "changed". The balance shows when we last asked, not when Plaid last reached the bank (1–4 times a
day, per Plaid's docs). On 12-05 three accounts were behind their bank apps by $42, $237 and $385 straight
after a live Refresh.

**Cast**

- **Uber, $26.94, first seen Dec 5, 12:10 AM.** The sheet says "Seen by MoneyThread Dec 5, 12:10 AM".
- **William opens Transactions on Saturday morning.** The four rows that arrived since Friday night carry a
  **New** tag; Friday's don't.
- **Amazon pending yesterday, posted today.** Plaid sends the posted one as a new row, so it reads New again:
  the money really did move.
- **Bank of America, Plaid last reached the bank 9 hours ago.** Accounts says "Plaid checked 9 h ago", so a
  $385 gap from the bank app has an explanation.
- **A row Plaid re-sends unchanged.** Its "changed" time stays where it was.
- **A row from before this change.** No made-up time: "Seen by MoneyThread: Not recorded".

**Rules**

- `first_seen_at` is set once, when the row first arrives, and never written again.
- `updated_at` moves only when Plaid changes something about the row.
- "New" means first seen after the reader's previous visit to Transactions, kept on the server so the phone
  and the laptop agree.
- A bank's freshness is Plaid's own `last_successful_update` (`/item/get`, free), stored at each sync.

**Questions:** none open. Decided (William can overrule): "new" is since the last visit, not the last 24
hours; webhooks are a separate change (design.md, Decisions).

## What Changes

- Migration 0006: `transactions.first_seen_at`, `bank_links.plaid_checked_at`, `users.transactions_seen_at`.
- Sync: `first_seen_at` on insert only; `updated_at` only on a real change; `/item/get` for Plaid's last update.
- API: rows carry `first_seen_at` and `changed_at`; `/ledger` bank links carry `plaid_checked_at`;
  `/api/me` carries `transactions_seen_at`; `POST /api/transactions/seen` records a visit.
- Web: category cells use the shadcn `Badge`; a **New** tag; the sheet's "Seen by MoneyThread" and
  "Changed"; Accounts shows when Plaid last checked each bank.

## Capabilities

### New Capabilities

- `data-freshness`: when each transaction was first seen and last changed, what's new since the last visit,
  and how fresh each bank's data is.

### Modified Capabilities

- None (`transactions-table` is still an active change; this builds on it).

## Impact

- API: `banks/` (sync, store, Plaid client), `transactions/` (rows, routes), `platform/` (users, me).
- Web: transactions table and sheet, Accounts, the me schema.
- One more free Plaid call per bank per sync (`/item/get`).
