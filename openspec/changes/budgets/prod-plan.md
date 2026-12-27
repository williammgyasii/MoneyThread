# Budgets: prod plan

## Migrations, in order

- [x] `0009_monthly_budget`: adds `categories.monthly_budget numeric(14,2)` null with check `ck_categories_monthly_budget`
      (`> 0`). Runs in `release.yml` (`alembic upgrade head`) before the Worker deploys. Adding a nullable column with
      no default is a catalog change only: no rewrite, no backfill. Applied to dev and prod-copy 12-10.
- [x] `0010_recurring_answers`: creates `recurring_answers` (user, Plaid stream id, yes or no, when), empty. A new
      table only; nothing existing is touched. Same `alembic upgrade head` step. Applied to dev and prod-copy 12-10.
- [x] `0011_stream_payments_and_cancelled`: creates `recurring_stream_transactions` (stream, Plaid transaction id),
      empty, and adds `recurring_answers.cancelled boolean not null default false`. A constant default is a catalog
      change on Postgres 11+, no rewrite. Same step. Applied to dev and prod-copy 12-11.
- [x] `0012_transaction_notes`: adds `transactions.note text` (check `ck_transactions_note_length`, at most 500
      characters) and `transactions.pending_transaction_id text`, both null. Nullable columns with no default: no
      rewrite. The check scans the table once under a lock (prod-copy: instant at today's size). Same step. Applied to
      dev and prod-copy 12-11.
- [x] `0013_transaction_deleted`: adds `transactions.deleted_at timestamptz`, null (not deleted). Nullable, no default:
      no rewrite, no backfill. Same step. Applied to dev and prod-copy 12-11.

## Data

- [ ] The stream payments table fills at the next sync. Trigger the daily sync after the API deploys rather than
      waiting for 11:00 UTC. Prod-copy 12-11: Disney+ had 1 payment linked after one sync.

Every category starts with no budget; the page lists them all under Not budgeted.

- [x] Split Rent and utilities, add Church and Tithe (`scripts/split_rent_and_giving.py`), after the API deploys.
      Run from the released code with prod's `DATABASE_URL`: dry run (expect `1 users, 1 would be split`), `--apply`,
      then the dry run again (expect `0 would be split`). Rent keeps the old category's id, rules and budget; Plaid's
      `RENT_AND_UTILITIES` and `HOME_IMPROVEMENT` move to Utilities, `RENT_AND_UTILITIES_RENT` to Rent, donations to
      Church; the rows are filed again. Dev and prod-copy 12-10: 1 split each, second run 0.

## Config and infra

No secrets, no queues, no Terraform. No feature flag; MoneyThread has one reader and no flag system.

- Sync schedule (`apps/api/wrangler.jsonc`): once a day at 11:00 UTC instead of every 6 hours. It takes effect when
  the API Worker deploys. The schedule and Plaid's webhook now keep Plaid's cached balances; only linking a bank and
  Refresh ask for live balances, the one product charged per call.

## Deploy order

1. Migrations 0009 to 0013 (the release does them first). The API reads `note` and `deleted_at` on every list and
   total, so 0012 and 0013 must be in before it deploys. The new API reads `recurring_answers` on every
   `/api/recurring` and `/api/calendar`, so the table must exist before it deploys.
2. API Worker. The old web doesn't call `/api/budget`, and the new column is only read by the new code.
3. Web (same release).

## Checks after (read-only)

Released v0.6.0 by hand on 12-11 (Worker version 575c8350): migrations 0008 → 0013, split 1 user, smoke check passed.

- [x] `select column_name, data_type, numeric_precision, numeric_scale, is_nullable from information_schema.columns
      where table_name = 'categories' and column_name = 'monthly_budget';` → `numeric`, 14, 2, `YES`
- [x] `select count(*) from categories where monthly_budget is not null;` → 0 right after the release
- [x] `select count(*) from categories where name in ('Rent', 'Utilities', 'Church', 'Tithe');` → 4, and none named
      `Rent and utilities`
- [x] `select count(*) from recurring_answers;` → 0 right after the release
- [ ] `select count(*) > 0 from recurring_stream_transactions;` → true after the first sync
- [x] `select count(*) from transactions where note is not null;` → 0 right after the release
- [x] `select count(*) from transactions where deleted_at is not null;` → 0 right after the release
- [ ] After a sync, `select count(*) > 0 from transactions where pending_transaction_id is not null;` → true once a
      pending row has posted (banks without pending rows, like Capital One, never set it)
- [x] Cloudflare dashboard → Worker → Settings → Triggers shows one cron, `0 11 * * *`
- [ ] The next morning's log has `scheduled_sync_finished`, and Plaid's dashboard shows no Balance calls from it
- [ ] Smoke: `GET /api/recurring` → 200, each stream has `ask` and `category_id`
- [ ] Smoke: `GET /api/budget` with his session → 200, `budgeted` empty, `not_budgeted` lists his income and expense
      categories

## Rollback

- Code: redeploy the previous tag. The column stays and nothing else reads it. The old tag brings back the 6-hourly
  sync with live balances.
- Split: no script back. By hand: rename Rent back, point the four Plaid codes at it and at Family and gifts,
  archive Utilities, Church and Tithe, refile. Nothing is deleted by the split, so nothing is lost.
- Stream payments and Cancelled: `alembic downgrade 0010` drops the table and the column; a Cancelled answer stays as
  plain Not recurring.
- Notes: `alembic downgrade 0011` drops both columns and every note he wrote. Export them first
  (`select id, note from transactions where note is not null`) if any exist.
- Deleted: `alembic downgrade 0012` drops the column, and every row he deleted comes back into his list and totals.
  Note them first (`select id from transactions where deleted_at is not null`) to delete them again after.
- Answers table: `alembic downgrade 0009` drops it, losing his answers; streams he said No to show again.
- Column: `alembic downgrade 0008` drops it, losing any budgets set since. Only if the column itself is wrong.

## Decisions for release

None open.
