# Prod plan: transactions-table

## Migrations, in order

- [ ] `0005_transaction_details.py`: adds nullable columns, and `sync_version integer not null default 0` (no table
  rewrite on Postgres 11+). Run before the deploy with `DATABASE_URL=<prod> uv run alembic upgrade head`; the old Worker
  ignores the new columns. Dev (prod-copy): done 12-04.

## Data

- [ ] None by hand. After deploy, the next sync per bank re-pulls history (sync_version) and fetches branding.
  Trigger it with Refresh rather than waiting for the schedule.
  On prod-copy (12-04) a full re-pull of 7 banks took about 40 s for 4,111 rows.
- [ ] Make sure the deploy that runs the re-pull has the JSONB `none_as_null` fix (it shipped in the same change).
  Check: `select count(*) from transactions where jsonb_typeof(location) = 'null'` should be 0.

## Config and infra

- [ ] None.

## Deploy order

1. Migration 0005 on prod.
2. Deploy the Worker (API and web together; `/ledger` drops `transactions` in the same deploy).

## Checks after (read-only)

- [ ] `select count(*) filter (where sync_version < 1) from bank_links` → 0 after Refresh.
- [ ] `select count(*) filter (where payment_channel is null) from transactions` → 0.
- [ ] `select count(*) filter (where branding_checked_at is null) from bank_links` → 0.
- [ ] `GET /api/transactions/<random uuid>` → 404; a real row's `balance_before + amount = balance_after`.
- [ ] Walk every page: each `counterpart` points back, none is claimed twice (prod-copy 12-04: 692 rows, 0 twice).

## Rollback

- Redeploy the previous Worker. Migration 0005 only adds columns; it can stay.
- An old PWA bundle still reading `ledger.transactions` shows an empty Recent card until it updates.

## Decisions for release

- [ ] Page cost: each page reads all the user's rows twice (balance window, transfer candidates), 25 ms of database
  time at 4,111 rows. Fine now; if history grows past ~50k rows, store the pairs at sync instead. William to decide
  whether that's a later change.
