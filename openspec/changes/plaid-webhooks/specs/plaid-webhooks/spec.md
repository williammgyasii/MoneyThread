## Purpose

Plaid tells MoneyThread when a linked bank has new transaction data, and MoneyThread syncs that bank right away
instead of waiting for the next scheduled sync.

## ADDED Requirements

### Requirement: Only Plaid's signed webhooks are accepted

The webhook address SHALL act only on a request whose `Plaid-Verification` JWT uses `ES256`, verifies with Plaid's
key for its `kid`, was issued at most 5 minutes ago, and carries the SHA-256 of the exact body received.

#### Scenario: A genuine webhook
- **WHEN** Plaid posts a webhook signed with its current key, issued a minute ago, with the matching body hash
- **THEN** it is accepted

#### Scenario: No signature
- **WHEN** a request has no `Plaid-Verification` header
- **THEN** it is answered 401 and nothing is synced

#### Scenario: Wrong algorithm
- **WHEN** the JWT header says any `alg` other than `ES256` (including `none` or `HS256`)
- **THEN** it is answered 401

#### Scenario: Signed by another key
- **WHEN** the JWT's signature doesn't verify with Plaid's key for its `kid`
- **THEN** it is answered 401

#### Scenario: Replayed
- **WHEN** the JWT was issued more than 5 minutes ago
- **THEN** it is answered 401

#### Scenario: Body changed
- **WHEN** the body's SHA-256 differs from `request_body_sha256`
- **THEN** it is answered 401

#### Scenario: Plaid's key can't be fetched
- **WHEN** `/webhook_verification_key/get` fails
- **THEN** it is answered 503, so Plaid retries

### Requirement: New transaction data syncs that bank

An accepted `TRANSACTIONS` / `SYNC_UPDATES_AVAILABLE` webhook SHALL run the full sync (transactions, balances,
liabilities, recurring, Plaid's checked time) for the bank link with that `item_id`, and only that one.

#### Scenario: New data for a linked bank
- **WHEN** an accepted `SYNC_UPDATES_AVAILABLE` names Chase's Item
- **THEN** Chase is synced, its `last_synced_at` moves, and no other bank is synced

#### Scenario: Sent twice
- **WHEN** the same webhook arrives twice
- **THEN** the second sync stores nothing new and no row's `updated_at` moves

#### Scenario: An Item we don't hold
- **WHEN** an accepted webhook names an `item_id` no bank link has
- **THEN** it is answered 200, logged, and nothing is synced

#### Scenario: The sync fails
- **WHEN** the bank's sync fails (Plaid error, database down)
- **THEN** the failure is logged with the bank link and Plaid's code, and the next scheduled sync tries again

### Requirement: Other webhooks are acknowledged

An accepted webhook of any other type or code SHALL be answered 200 and logged, with no other effect.

#### Scenario: Item error
- **WHEN** an accepted `ITEM` / `ERROR` webhook arrives
- **THEN** it is answered 200, logged with its code, and nothing is synced

### Requirement: Every bank link has the webhook address

New bank links SHALL be created with the webhook address, and existing ones SHALL be given it once.

#### Scenario: Linking a new bank
- **WHEN** a link token is created and a webhook address is configured
- **THEN** the token carries that address

#### Scenario: No address configured
- **WHEN** a link token is created on a laptop with no address set
- **THEN** the token carries none, as today

#### Scenario: The banks already linked
- **WHEN** the release step runs for the 7 prod bank links
- **THEN** each gets the address through `/item/webhook/update`, and Plaid answers with `WEBHOOK_UPDATE_ACKNOWLEDGED`

### Requirement: The address is reachable without signing in

The webhook address SHALL be reachable without Cloudflare Access; every other path on app.moneythread.org stays behind it.

#### Scenario: Plaid reaches the address
- **WHEN** Plaid posts to the webhook address with no Access session
- **THEN** the request reaches the Worker

#### Scenario: Everything else is still guarded
- **WHEN** a request with no Access session asks for `/api/transactions`
- **THEN** Access answers it, not the Worker
