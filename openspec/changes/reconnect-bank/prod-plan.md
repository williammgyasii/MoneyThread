# reconnect-bank: prod plan

A bank that wants a fresh sign-in (Plaid `ITEM_LOGIN_REQUIRED`) is named with a **Reconnect** button, which opens
Plaid Link in update mode. Refresh no longer fails as a whole when one bank is refused; it names the bank.

## Migrations, in order

- [x] `0015_bank_login_needed.py`: one nullable column, `bank_links.login_needed_at`. Before the deploy:
      `DATABASE_URL=<prod> uv run alembic upgrade head` in `apps/api`. Dev and prod-copy: done 12-12.
      Prod 12-12: 0014 → 0015; Terraform plan beforehand showed no changes.

## Config and infra

- None. Update mode uses the same Plaid keys, redirect URI and webhook as linking.

## Deploy order

1. Migration 0015 (the old API ignores the column).
2. The release (`npm run deploy` in `apps/api`; the web ships with it).

## Checks after

- [x] Smoke check passes (12-12, Worker 4b1bd805).
- [ ] Refresh answers 200 on prod even while Lafayette is refused (Workers Logs: no 5xx on `POST /api/bank-links/sync`).
- [ ] The first Refresh marks Lafayette: `select count(*) from bank_links where login_needed_at is not null` → 1.
- [ ] After William reconnects it and refreshes: the same count → 0, and its `last_synced_at` is today.

## Rollback

- The previous Worker version (`npx wrangler rollback` in `apps/api`); the column can stay, nothing else reads it.
