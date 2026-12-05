## 1. Category badges

- [x] 1.1 Web: `CategoryBadge` is the shadcn `Badge` (outline) with the colour dot and label; table and sheet use it

## 2. First seen and changed

- [x] 2.1 API: migration 0006 adds `transactions.first_seen_at` (null for old rows, `now()` for new),
  `bank_links.plaid_checked_at`, `users.transactions_seen_at`
- [x] 2.2 API: the upsert leaves `first_seen_at` alone on conflict, and skips rows whose fields didn't change
  (so `updated_at` moves only on a change)
- [x] 2.3 API: rows carry `first_seen_at` (the New tag reads it); the detail adds `changed_at` (only the sheet reads it)
- [x] 2.4 Web: the sheet shows "Seen by MoneyThread …" (or "Not recorded": a date would differ per env, since
  prod migrates at release) and "Changed …" only when Plaid changed it after first sending it

## 3. New since the last visit

- [x] 3.1 API: `users_store.transactions_seen_at` / `record_transactions_visit`; `GET` and `POST /api/transactions/seen`
  (not on `/api/me`: `get_current_user` caches the user per process, so a marker on it would go stale)
- [x] 3.2 Web: Transactions reads the marker, posts the visit once, and tags rows first seen after the marker **New**

## 4. Bank freshness

- [x] 4.1 API: `/item/get` per bank in each sync; `plaid_checked_at` stored when sent; a failure leaves the sync green
- [x] 4.2 API: `/ledger` bank links carry `plaid_checked_at`
- [x] 4.3 Web: Accounts shows "Plaid checked 3 h ago" under each bank; the sheet's account section too

## 5. Prove it

- [x] 5.1 Live on prod-copy: migrate, sync twice, check first_seen stays and unchanged rows keep `updated_at`
- [x] 5.2 Playwright: badges, New tag, sheet times, Accounts freshness; headless and watch
