# weekly-view: prod plan

## Migrations

- None. Weeks are worked out from each row's `date`; no new table or column.

## Config and infra

- None.

## Deploy order

1. The release (`npm run deploy` in `apps/api`; the web ships with it). The new `week` filter and
   `/api/transactions/weeks` are additions; the old page never sends them.

## Checks after

- [x] Smoke check passes (12-12, Worker 4b1bd805).
- [ ] On the live site, Transactions with December tagged shows the week tags Dec 1–6 … Dec 28–31 and a header per week.
- [ ] Opening a category with December tagged draws five bars labelled by week.

## Rollback

- The previous Worker version (`npx wrangler rollback` in `apps/api`); nothing to undo in the data.
