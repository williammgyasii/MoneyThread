# New transactions arrive when Plaid has them

**Story.** As William, I want MoneyThread to sync a bank as soon as Plaid says it has new transactions, so that what
I see and get advice on is minutes old, not up to six hours old.

**Acceptance.** In Sandbox, with the laptop reachable through a tunnel: `/sandbox/item/fire_webhook`
(`SYNC_UPDATES_AVAILABLE`) on a linked test bank makes MoneyThread run that bank's full sync within a minute
(its `last_synced_at` moves, new rows appear), and a forged or replayed call changes nothing.

## Cast

- **Chase posts a coffee at 9:12.** Plaid sees it on its 10:40 check and sends `SYNC_UPDATES_AVAILABLE` for Chase's
  Item. MoneyThread checks the signature, syncs only Chase (transactions, balances, liabilities, recurring, Plaid's
  checked time), and the coffee is on Transactions by 10:41.
- **Someone posts to the address by hand.** No `Plaid-Verification` header, or one signed by another key: refused
  with 401, nothing synced. Plaid treats that as permanent, so a forger gets no retries either.
- **A real webhook replayed an hour later.** The signature is good but `iat` is more than 5 minutes old: refused.
- **Plaid sends the same webhook twice** (a retry after a slow answer). The second sync finds nothing new; rows and
  `updated_at` stay as they are (the data-freshness upsert guard).
- **A webhook for an Item we unlinked.** No bank link has that `item_id`: answered 200 and logged, so Plaid stops
  retrying.
- **Plaid's key service is down.** We can't check the signature: answered 503, so Plaid retries (for up to 24 h).
- **The webhook is lost.** The 6-hour cron still syncs every bank, as today.

## Rules

- A webhook is trusted only after its JWT checks out: `alg` is `ES256`, the key from
  `/webhook_verification_key/get` (by `kid`) verifies it, `iat` is at most 5 minutes old, and `request_body_sha256`
  matches the body.
- `SYNC_UPDATES_AVAILABLE` runs the same full sync as Refresh, for that one bank only (William, 12-05: balances too).
- Other webhook types are acknowledged and logged, not acted on, in this change.
- The answer goes back within Plaid's 10 seconds; duplicates and out-of-order arrivals are harmless.
- The cron stays as the safety net.
- The webhook address is the only path on app.moneythread.org without Cloudflare Access; the signature check is its guard.
- Every bank link has the address: new links pass it to Link, the 7 existing ones get it once with `/item/webhook/update`.
- Locally, the real banks stay pointed at prod. The laptop gets real new rows with Refresh, and tests webhooks with
  Sandbox banks.

## Capabilities

- `plaid-webhooks` (new): receive, verify and act on Plaid's webhooks.

## Questions

- Can the Python Worker keep running after it answers (`ctx.waitUntil`, 30 s), so the sync doesn't hold Plaid's
  10 seconds? Spike in task 2.1; if not, the sync runs before the answer (one bank's full sync is a few seconds).
