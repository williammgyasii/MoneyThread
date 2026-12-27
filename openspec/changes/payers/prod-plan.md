# Payers: prod plan

Prod is untouched while building. Each line is ticked at the release, in order.

## Migrations, in order

- [ ] `0016_payers`: adds `transactions.payer_key` and `recurring_streams.payer_key` (nullable text, no rewrite of
      existing rows) and creates `payer_answers`. Run by `release.yml` ("Migrate the database") before the Worker
      deploys. Dev: done 12-13. prod-copy: done 12-13.

## Data

- [ ] Backfill, by hand, right after the release's deploy, from `apps/api`, with prod's `DATABASE_URL`
      (`terraform -chdir=infra output -raw database_url`, never printed):
      1. `PYTHONPATH=src uv run python scripts/fill_payer_keys.py` (dry run; counts only)
      2. `PYTHONPATH=src uv run python scripts/fill_payer_keys.py --apply`
      3. the dry run again: `0 rows and 0 streams would be keyed`
      Until it runs, an old row has no key: it shows its name as today and is never suggested. Sizes seen: dev 772
      rows and 16 streams; prod-copy 204 rows and 60 streams (12-13).

## Config and infra

- None: no secrets, no flags, no Terraform change.

## Deploy order

1. Tag the release; `release.yml` migrates 0016, then deploys the Worker (API and web together).
2. The backfill above.

The old Worker on the new schema is fine (it never reads the new column), so a failed deploy after the migration
leaves prod working.

## Checks after

- [ ] `alembic current` reads `0016 (head)`.
- [ ] The backfill's second dry run writes 0.
- [ ] Read-only, counts only: `select count(*) from transactions where payer_key is null` is 0 (rows synced since
      the deploy already carry it).
- [ ] The smoke check passes (`release.yml`).
- [ ] In the app: the bar asks about North Harbor (on prod-copy it was the one suggestion, with four spellings);
      Transactions, search and Recurring show the names as before until he answers.

## Rollback

- The web and API: re-tag the previous release.
- The schema: after the old Worker is live, `uv run alembic downgrade 0015` drops the two columns and
  `payer_answers`. His answers are lost with it; there is no other copy.

## Decisions for release

- None open. William's answer for North Harbor on prod-copy (Yes) doesn't carry over: prod asks again.

## Coin (task 4.3)

When Coin picks up on `feature/coin`: its tools read `shown_name` from the transaction and stream views (not
`merchant_name ?? name`), and its daily cap's migration becomes `0018`, with `down_revision = "0017"` (0017 is `recurring_marks`).
