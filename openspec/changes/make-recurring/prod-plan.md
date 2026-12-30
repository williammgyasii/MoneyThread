# Make recurring: prod plan

Prod is untouched while building. Ships after `payers` (migration 0016).

## Migrations, in order

- [x] `0017_recurring_marks`: creates one empty table. Run by `release.yml` before the Worker deploys.

## Data, config and infra

None.

## Deploy order

Migration, then the Worker (API and web together). The old Worker never reads the new table.

- [x] If `payers` ships in the same release: its backfill (`fill_payer_keys.py --apply`) runs before anyone marks a payment.
      A row with no merchant is matched by its payer key; marked before the backfill, it keeps the raw bank text and stops
      matching once the key is filled in.

## Checks after

- [x] `alembic current` reads `0017 (head)`.
- [x] Read-only: `select count(*) from recurring_marks` answers 0.
- [x] The smoke check passes (`release.yml`).
- [ ] In the app: ⋯ on Learnhub, **Make recurring**, Monthly; it shows on Recurring with its next date.

## Rollback

Re-tag the previous release, then `uv run alembic downgrade 0016`. His marks are lost with the table.

## Decisions for release

- A mark made on prod-copy doesn't carry over to prod.
