# Prod plan: history-start

## Migrations, in order

- [x] `0007_history_starts_on.py`: one nullable `date` column on `users`. After 0005 and 0006. Run before the deploy
  with `DATABASE_URL=<prod> uv run alembic upgrade head`. Dev (prod-copy): done 12-05. Prod: 0003 → 0007, 12-05.

## Data

- [x] After the deploy, set William's start day (prod 12-05: UPDATE 1) (one user on prod; check the count first):
  `update users set history_starts_on = '2026-11-23' where (select count(*) from users) = 1;`
  By id, not by `DEV_USER_EMAIL`: on prod-copy that email didn't match the stored one (UPDATE 0).
- [ ] Refresh. This deletes the old rows on prod: prod-copy went 4,113 → 132. **William's OK before this step.**
  Size it first, read-only: `select count(*) filter (where date < '2026-11-23'), count(*) from transactions;`
  Prod 12-05: 3,981 of 4,111 before the day; William OK'd the delete. Waits on his Refresh or the 12:00 UTC cron.

## Config and infra

- [ ] None.

## Deploy order

1. Migrations 0005, 0006, 0007.
2. Deploy the Worker.
3. Set the start day, then Refresh.

## Checks after (read-only)

- [ ] `select count(*) filter (where date < '2026-11-23'), min(date) from transactions;` → 0 and 2026-11-23 or later.
- [ ] Transactions shows the same count as `select count(*) from transactions`.
- [ ] Accounts balances unchanged (they come from Plaid, not from the rows).

## Rollback

- Clear the day (`history_starts_on = null`) and bump `SYNC_VERSION`: the next sync re-walks Plaid's history and
  brings the rows back, as far as Plaid holds them (the Item's `days_requested`), while the banks stay linked.
- A bank unlinked after the delete can't bring its old rows back.

## Decisions for release

- None open.
