# Prod plan: plaid-webhooks

## Migrations, in order

- [x] None. (Dev branch `dev` was at 0004; brought to 0007 on 12-05 for the Sandbox run.)

## Config and infra

- [x] Terraform: the Access bypass application for `/api/plaid/webhook` (2 to add; no destroy, no replace). Applied 12-05.
- [x] `PLAID_WEBHOOK_URL` in the prod `vars` of `wrangler.jsonc` (not a secret; already in the change).
- [x] Plaid dashboard: nothing to set. Transactions webhooks are set per Item (Link token or `/item/webhook/update`).
      Deliveries show under Dashboard → Logs.

## Deploy order

1. Terraform plan, no-destroy check, apply (the bypass), so Plaid can reach the address.
2. Deploy the Worker with the route (`npm run deploy` in `apps/api`).
3. The 7 bank links, dry run first, then `--apply`. From `apps/api`, with infra.env sourced:
   `DATABASE_URL=$(terraform -chdir=../../infra output -raw database_url) PLAID_CLIENT_ID=<from apps/api/.env>
   PLAID_SECRET=$PLAID_SECRET_PRODUCTION PLAID_ENV=production TOKEN_ENCRYPTION_KEY=$TOKEN_ENCRYPTION_KEY_PRODUCTION
   PLAID_WEBHOOK_URL=https://app.moneythread.org/api/plaid/webhook PYTHONPATH=src uv run python scripts/set_item_webhooks.py`
   Expect "7 bank links", then "updated 7, failed 0". Done 12-05: 7 and 7, Worker `2a78701b`.

## Checks after

- [x] `curl -X POST https://app.moneythread.org/api/plaid/webhook` → 401 from the Worker, not Access's login page.
- [x] `curl -I https://app.moneythread.org/api/transactions` → Access's redirect, as before (302 to the Access login).
- [x] Workers Logs: 7 posts from Plaid right after the script, each answered 200 (signature verified with the production key).
- [ ] Within a day: a `plaid_webhook_synced`, and that bank's `last_synced_at` between cron runs.

## Rollback

- Remove the bypass application in Terraform: Plaid gets Access's redirect and gives up after 24 h; the cron carries on.
  The Items keep the address, which does nothing while the path is behind Access.

## Decisions for release

- None open.
