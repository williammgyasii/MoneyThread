# Design: plaid-webhooks

## Flow

```
Plaid ──POST /api/plaid/webhook──▶ Access (bypass for this path only) ──▶ Worker
  route: read raw body + Plaid-Verification header
    └─ webhooks.receive(plaid, cipher, database, body, header, now)          (banks/webhooks.py, Manager)
         ├─ key = plaid.get_webhook_verification_key(kid)                    (plaid_client, one reach; cached by kid)
         ├─ webhook_verification.verify(header, body, key, now) → claims     (pure: ES256, iat ≤ 5 min, body sha256)
         ├─ parse {webhook_type, webhook_code, item_id}
         ├─ TRANSACTIONS/SYNC_UPDATES_AVAILABLE:
         │    link = bank_links_store.by_item_id(item_id)                    (one reach)
         │    sync_bank_links(plaid, cipher, database, [link])               (the existing full sync, unchanged)
         └─ anything else: log, done
  answer: 200 accepted / ignored · 401 bad signature · 503 key unavailable
```

## Seams (for William's review)

| Requirement | Layer | Name | Signature |
|---|---|---|---|
| Verify | pure policy | `banks/webhook_verification.py` | `verify(jwt: str, body: bytes, key: dict, now: datetime) -> dict` raises `WebhookRejected(reason)`; `key_id(jwt) -> str` |
| Plaid's key | Plaid port + client | `Plaid.get_webhook_verification_key` | `(key_id: str) -> dict` (the JWK); `PlaidError` when Plaid fails |
| Act on it | use case | `banks/webhooks.py` | `receive(plaid, cipher, database, *, body: bytes, verification: str \| None, now) -> WebhookOutcome` (`synced` / `ignored` / `unknown_item`) |
| Find the bank | store | `bank_links_store.by_item_id` | `(connection, item_id: str) -> BankLink \| None` |
| Address on new links | Plaid client | `create_link_token(user_id, webhook: str \| None)` | settings `plaid_webhook_url` (`PLAID_WEBHOOK_URL`), none by default |
| Address on old links | Plaid client + script | `update_item_webhook(access_token, url)`; `scripts/set_item_webhooks.py` | run once at release, from the laptop with prod's secrets |
| Route | `banks/routes.py` | `POST /api/plaid/webhook` | no `get_current_user`; no lock check (prod-copy never gets one: its banks point at prod) |
| Access | `infra/access.tf` | a second Access application on `app.moneythread.org/api/plaid/webhook` with one `bypass` policy | the more specific path wins (Cloudflare "Application paths") |

Choices made, open to objection:

- **PyJWT + cryptography for ES256.** Both are already dependencies (Access JWT, token cipher), so nothing new ships to
  the Worker. `jwt.decode(..., algorithms=["ES256"])` refuses `none` and `HS256`; we also check the header first,
  as Plaid's steps say. Alternative passed over: hand-rolled ECDSA (more code to get wrong).
- **Key cached by `kid` in the process** (like `_users` in `deps.py`); Plaid rotates keys by `kid`, so a new `kid`
  fetches again. Plaid's docs say to re-fetch a key whose `expired_at` is set; we check that too.
- **401 for every rejection.** Plaid retries only 408/425/429/5xx, so a forger gets no retries and a real webhook is
  never rejected for a reason a retry would fix (except the key fetch, which is 503).
- **Background sync (task 2.1).** The `workers` ASGI adapter answers once FastAPI sends the response and passes the
  rest of the app's task to `wait_until` (30 s after the answer), so the route adds the sync as a `BackgroundTasks`.
  Wrangler logged the synced webhook at 4.4 s, which seems to include the background sync; either way it's inside
  Plaid's 10 s. A bank whose sync outlasts 30 s is cut off and caught by the cron.

## Seam changed while building (for William)

`receive(...)` became two functions in `banks/webhooks.py`, because the signature check must finish before the answer
(401/503) and the sync after it:

- `accept(plaid, *, body, verification, now) -> Webhook` raises `WebhookRejected` (401) or `PlaidError` (503).
- `act(plaid, cipher, database, webhook) -> WebhookOutcome` (`synced` / `failed` / `unknown_item` / `ignored`).
- Added `point_banks_at(plaid, cipher, links, webhook_url) -> AddressReport` for the release script, so the script
  only wires the environment.
- `platform/logs.log` replaces the cron's private `_log`, now shared with the webhook.

## Who writes the webhook address (find-every-writer)

Creators of a Plaid Item: `linking.link_bank` (via the Link token) is the only one. Writers of an Item's webhook:
the Link token (new) and `/item/webhook/update` (release script). Prod-copy and the laptop write neither. All obey.

## Tree

- Root: Sandbox `fire_webhook` → the laptop syncs that test bank; a forged call changes nothing.
  - 1 Verify (leaves: alg, key, iat, body hash, missing header, key fetch fails)
  - 2 Act (leaves: by_item_id, sync one bank, unknown item, other types, sync failure logged, duplicate harmless)
  - 3 Address (leaves: link token with/without, update_item_webhook, release script dry-run)
  - 4 Reachable (Access bypass in Terraform; other paths still guarded)

## Local testing

- Unit tests sign webhooks with a test ES256 key and serve its JWK from the fake Plaid.
- Acceptance: `env.dev` (Sandbox) + `cloudflared tunnel --url http://localhost:8787` (a throwaway trycloudflare.com
  address) as `PLAID_WEBHOOK_URL`; link a Sandbox bank (`user_transactions_dynamic`), fire `SYNC_UPDATES_AVAILABLE`.
- Real new transactions on the laptop: Refresh on prod-copy, as today. The real banks stay pointed at prod.
