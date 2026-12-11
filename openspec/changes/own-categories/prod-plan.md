# Prod plan: own-categories

## Migrations, in order

- [x] `0008_own_categories`: three category tables (`categories` with its type, `plaid_category_map`,
      `category_rules`), and `transactions.category_id`, `category_set_by`, `rule_clash` (all nullable, no rewrite of
      the table). **Before** the API: the new API selects the new columns.
      Run before the deploy with `DATABASE_URL=<prod> uv run alembic upgrade head` in `apps/api`.
      Dev and prod-copy: applied 12-05; rewritten the same day for the short list without groups (downgrade to 0007,
      upgrade, `category_groups` dropped by hand since the new downgrade no longer knows it). Prod never had groups.
      Prod: applied by `release.yml` in v0.5.0, 12-10 (second run; the first failed on a Neon test-branch clash
      before touching prod).

## Data

- [x] `scripts/file_categories.py` after the migration, before or right after the API deploy: dry run first (expect
      1 user and about the prod row count, ~133), then `--apply`, then a dry run again says 0. Until it runs, rows
      show no category of his and "hide own transfers" falls back to Plaid's codes, so nothing breaks meanwhile.
      Dev: 772 rows filed 12-05. prod-copy: 132 rows filed 12-05, second run 0. Both re-filed onto the short list
      12-05 (772 and 132, second run 0; prod-copy: TapTap in Family and gifts, Google One in Bills and subscriptions).
      Prod 12-10, run from the v0.5.0 code: dry run 1 user, 183 rows (prod had grown from 133); `--apply` filed 183;
      the second dry run 0.

## Config and infra

- None.

## Deploy order

1. Migration 0008 (old API ignores the new columns).
2. API and web together (`npm run deploy` in `apps/api` serves both). Row JSON renames Plaid's `category` and
   `category_detailed` to `plaid_category` and `plaid_category_detailed`, and `category` becomes his category;
   `/api/transactions` takes `month=` instead of `from`/`to`, and `/api/spending` answers category ids instead of
   Plaid codes. The web from this release reads the new shapes, so they must ship in the same deploy.
3. `scripts/file_categories.py --apply` (above). Every sync after it files new rows itself.

## Contract, in a later release

- [ ] Drop `users.transactions_seen_at` (written by the removed visit endpoints; nothing reads it). A numbered
      migration, after this release has been live on prod.

## Checks after

- [x] `GET /api/transactions?page_size=50` rows carry `time`; on prod 19 of 133 rows had a bank time (12-05).
      12-10: 19 of 183 rows hold a bank time in the table.
- [ ] (needs his session on the live site) The table tags rows stored in the last 24 hours New.
- [x] `select count(*) from transactions where category_id is null` is 0 after the script. 12-10: 0 (183 filed by plaid).
- [x] `select count(*) from categories` is 17 per user, and `to_regclass('category_groups')` is null. 12-10: 17, null.
- [ ] (needs his session on the live site) `GET /api/categories/totals?month=<this month>`: the expense total equals `GET /api/spending`'s total, and
      the Categories page and Home's Spending card show the same amount.
- [ ] (needs his session on the live site) `GET /api/transactions?month=<last month>&page_size=200` holds only that month's rows.
- [ ] (needs his session on the live site) `GET /api/category-rules` answers `{"rules": []}`, and a preview (`POST /api/category-rules/preview`) answers a
      count without saving anything (the rule list is still empty after).
- [ ] (needs his session on the live site) `GET /api/categories/<id>/summary?month=<this month>` answers, and its `total` equals that category's amount
      on the Categories page; a stranger's category id answers 404. No migration or config for this route; it ships
      in the same deploy as the web that opens the sheet.

## Rollback

- Redeploy the previous Worker version (`wrangler rollback`). The old API never reads the new columns, so 0008 can stay;
  `alembic downgrade 0007` drops them if wanted (loses hand picks and rules made since).

## Decisions for release

- [x] **Home's Spending card now nets refunds** (decision 10, as built): it is the Categories page's expense total, so
      a refund lowers it; before, it counted money out only. Cash flow still shows money out. William, 12-10: keep
      netting (YNAB and Monarch file a return under the purchase's category). Nothing to migrate.

- [x] **An archived category still received new rows from its Plaid codes.** William, 12-10: a rule or code pointing
      at an archived category passes to the next match, rows already in it stay, and Other can't be archived
      (decision 14, group 14). No migration; no category is archived on prod.
