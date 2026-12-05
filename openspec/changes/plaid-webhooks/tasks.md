# Tasks: plaid-webhooks

No screen changes in this change: Accounts already shows "Last synced" and "Plaid checked", which move when a
webhook syncs a bank. Each group is proven by its tests and, from group 3, the Sandbox run.

## 1. Only Plaid's signed webhooks are accepted

- [x] 1.1 WHEN the JWT header's `alg` isn't `ES256` (`none`, `HS256`) THEN `verify` rejects it
- [x] 1.2 WHEN the signature doesn't verify with the key THEN rejected
- [x] 1.3 WHEN `iat` is more than 5 minutes before now THEN rejected; 4 min 59 s is accepted
- [x] 1.4 WHEN the body's SHA-256 differs from `request_body_sha256` THEN rejected
- [x] 1.5 WHEN everything matches THEN the claims come back
- [x] 1.6 `get_webhook_verification_key(kid)` posts `/webhook_verification_key/get` and returns the JWK
- [x] 1.7 Route: no header → 401; bad signature → 401; key fetch fails → 503; good → 200

## 2. New transaction data syncs that bank

- [x] 2.1 Spike: background. The `workers` ASGI adapter answers as soon as FastAPI sends the response and hands the
      rest of the app's task to `wait_until` (`workers/asgi.py`, workers-py 1.17.9), so a `BackgroundTasks` sync runs
      after the answer. Recorded in design.md
- [x] 2.2 `bank_links_store.by_item_id` finds the link, or None
- [x] 2.3 WHEN `SYNC_UPDATES_AVAILABLE` names Chase's Item THEN only Chase syncs (full sync) and `last_synced_at` moves
- [x] 2.4 WHEN the Item is unknown THEN outcome `unknown_item`, nothing synced, answered 200
- [x] 2.5 WHEN the type is anything else (`ITEM`/`ERROR`, `WEBHOOK_UPDATE_ACKNOWLEDGED`) THEN `ignored`, logged, 200
- [x] 2.6 WHEN the sync fails THEN it is logged with the bank link and Plaid's code
- [x] 2.7 WHEN the same webhook arrives twice THEN no row's `updated_at` moves the second time
- [x] 2.8 A verified key is reused for the same `kid`, fetched again for a new one or an expired one

## 3. Every bank link has the webhook address

- [x] 3.1 WHEN `PLAID_WEBHOOK_URL` is set THEN the link token carries `webhook`; unset THEN none
- [x] 3.2 `update_item_webhook(access_token, url)` posts `/item/webhook/update`
- [x] 3.3 `scripts/set_item_webhooks.py`: lists every bank link, dry run by default, prints counts only (no names)
- [x] 3.4 Sandbox acceptance (`scripts/acceptance_webhooks.py`, 12-05): 7/7 passed. Unsigned and forged → 401;
      `/item/webhook/update` taken, `WEBHOOK_UPDATE_ACKNOWLEDGED` logged as ignored; `/sandbox/transactions/create`
      → Plaid's real `SYNC_UPDATES_AVAILABLE`, signed with Plaid's Sandbox key, verified → the row stored in 6 s
      with no Refresh; the test bank unlinked after

## 4. The address is reachable without signing in

- [x] 4.1 Terraform: Access application for `app.moneythread.org/api/plaid/webhook`, one `bypass` policy; plan shows
      2 to add, 0 to change, 0 to destroy (not applied: prod, at the release)
- [x] 4.2 Release check (12-05: 401 from the Worker; /api/transactions → Access 302): a POST with no session reaches the Worker (401 from us, not Access's login page);
      `/api/transactions` with no session still gets Access
- [x] 4.3 `wrangler.jsonc`: `PLAID_WEBHOOK_URL` = `https://app.moneythread.org/api/plaid/webhook` in the prod vars
- [x] 4.4 prod-plan.md: Terraform, deploy, run the script for the 7 banks, watch for `WEBHOOK_UPDATE_ACKNOWLEDGED`
