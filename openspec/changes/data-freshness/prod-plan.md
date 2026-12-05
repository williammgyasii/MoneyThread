# Prod plan: data-freshness

## Migrations, in order

- [x] `0006_data_freshness.py`: adds `transactions.first_seen_at` bare, then gives it `DEFAULT now()` (two statements,
  so rows already stored stay null and no table rewrite); adds `bank_links.plaid_checked_at` and
  `users.transactions_seen_at`, both nullable. Run before the deploy with `DATABASE_URL=<prod> uv run alembic upgrade head`.
  The old Worker never names these columns. Dev (prod-copy): done 12-05; 4,111 rows, all `first_seen_at` null.
- [x] Goes after `0005` (transactions-table). Both can run in the same release, in order. Prod 12-05: 0003 → 0007,
  Worker `ac461961` deployed by hand, smoke check passed.

## Data

- [ ] None by hand. Old rows keep `first_seen_at` null on purpose: the sheet says "Not recorded" for them.
- [ ] Old rows' `updated_at` is the last sync before the release, not a real change; the sheet hides "Changed" for
  any row with no `first_seen_at`, so nothing reads it wrongly.
- [ ] Trigger a sync after the deploy (Refresh) so each bank gets `plaid_checked_at` without waiting for the 6-hour cron.

## Config and infra

- [ ] None. `/item/get` is free and needs no product; one more Plaid call per bank per sync.

## Deploy order

1. Migration 0006 on prod.
2. Deploy the Worker (API and web together). The new web needs `first_seen_at`, `changed_at` and `plaid_checked_at`
   in the answers, so it must not reach a Worker without the migration.

## Checks after (read-only)

- [ ] `select count(*) filter (where first_seen_at is not null) from transactions` → only rows added since the
  deploy (0 right after it).
- [ ] After a sync, run it again: `select count(*) from transactions where updated_at > <time of the second sync's start>`
  → 0 when Plaid sent nothing new (prod-copy 12-05: 0 and 0 over two syncs).
- [ ] `select count(*) filter (where plaid_checked_at is null) from bank_links` → 0 after Refresh
  (prod-copy 12-05: 7 of 7 set, from 1 h to 23 h before the sync).
- [ ] Open Transactions once, then `select transactions_seen_at is not null from users` for William → true.
- [ ] Accounts shows "Plaid checked … ago" under every bank.

## Rollback

- Redeploy the previous Worker; the three columns can stay (nothing old reads them).
- `alembic downgrade 0005` drops them if needed; lost: only first-seen times, Plaid's check times and the last visit.

## Decisions for release

- None open. The visit marker moved from `/api/me` to `GET`/`POST /api/transactions/seen` (design.md); William
  to confirm at review.
