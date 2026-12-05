## 1. The sync keeps only rows from the start day on

No screen of its own: the Transactions count and every chart simply hold less.

- [x] 1.1 API: migration 0007 adds `users.history_starts_on` (date, nullable)
- [x] 1.2 API: `users_store.history_starts_on`; null when not set
- [x] 1.3 API: `sync_store.apply_sync(keep_from=)` skips rows Plaid sends posted before it
- [x] 1.4 API: and deletes the bank's stored rows posted before it; other banks untouched; no date keeps everything
- [x] 1.5 API: `sync_bank_link` reads the reader's start day in the save's transaction and passes it

Every writer: `sync_store._upsert_transactions` is the only creator of transactions and now gets only kept rows;
`history_starts_on` has no writer in code (set by hand, prod-plan).

## 2. Prove it

- [x] 2.1 Live on prod-copy: migrate, set 2026-11-23, Refresh → 132 rows, 0 before Nov 23 (from 4,113)
- [x] 2.2 Playwright transactions and data-freshness suites on the smaller data (browser findings in data-freshness)
