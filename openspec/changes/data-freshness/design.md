## Context

Built on the active `transactions-table` change (same working tree; nothing committed yet). Plaid checks a bank
1–4 times a day ([Plaid Transactions](https://plaid.com/docs/transactions/), "Transactions updates");
`/item/get` returns `status.transactions.last_successful_update` ([Items API](https://plaid.com/docs/api/items/#itemget)).

## Goals / Non-Goals

**Goals:** first seen, last changed, new since the last visit, bank freshness; category badges.

**Non-Goals:** webhooks and `/transactions/refresh` (see Decisions); editing categories (the next change).

## Every writer (find-every-writer)

| Path | Writes | Obeys |
|---|---|---|
| `banks/sync_store._upsert_transactions` | the only creator and updater of transactions | made to: `first_seen_at` on insert only, `updated_at` only when a field differs |
| migration `0003_blank_merchant_names` | merchant_name, once, already run | doesn't apply (history) |
| `banks/bank_links_store.add` | creates bank links | `plaid_checked_at` starts null |
| `banks/sync_store` bank-link update after a sync | `plaid_checked_at` | sets it only when Plaid sent one |
| `users_store` (new `record_transactions_visit`) | `users.transactions_seen_at` | the only writer |

## Decisions

- **`updated_at` becomes "changed"**, rather than a new `changed_at` column: the upsert's `ON CONFLICT DO UPDATE`
  gets `WHERE (stored fields) IS DISTINCT FROM (sent fields)`, so an unchanged row isn't touched at all. One
  column, one meaning. Old values (all "today") stay; they're only wrong for rows from before.
- **`first_seen_at` is added nullable, then given `DEFAULT now()`** in a second statement, so existing rows stay
  null instead of all reading "the migration's moment".
- **"New" = since the previous visit, on the server** (`users.transactions_seen_at`). The page reads the marker
  from `GET /api/transactions/seen` and then posts the visit (`/api/me` was the first plan, but its `User` is cached
  per process in `deps.get_current_user`, so the marker would go stale); the tag compares against the marker it read, so a second post (React's
  strict mode, a second tab) doesn't hide anything. Alternative was "last 24 hours": no storage, but it tags the
  same rows all day.
- **Posted after pending reads New again.** Plaid sends the posted row under a new id. Carrying the pending row's
  time over is possible (`pending_transaction_id`) but not needed yet.
- **Webhooks are their own change.** `SYNC_UPDATES_AVAILABLE` needs a public endpoint, Plaid's signed-JWT check
  and updating each Item's webhook; none of it can run on the laptop. It would cut our 6-hour schedule lag, not
  Plaid's own 1–4 checks a day.
- **Freshness is stored, not fetched per page:** `/item/get` runs once per bank per sync, alongside the others,
  and a failure is recorded as unavailable like the other products.

## Risks / Trade-offs

- The `IS DISTINCT FROM` list must cover every field Plaid updates; it's built from `UPDATED_FROM_PLAID`, the
  same list the `SET` uses, so they can't drift.
- One more Plaid call per bank per sync; it's free.
