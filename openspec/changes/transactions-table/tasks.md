## 1. Table: sort, search, infinite scroll, view in the address

- [x] 1.1 API: `GET /api/transactions` pages by cursor, sorted, searched
- [x] 1.2 API: `/ledger` carries banks and accounts only
- [x] 1.3 Web: TanStack table, header sorting, debounced search, infinite scroll and Show more
- [x] 1.4 Web: sort and search in the address; unknown values fall back to newest first
- [x] 1.5 Web: Home's Recent card asks for its own five
- [x] 1.6 Web: after a new sort or search the old rows stay dimmed until the new ones arrive
- [x] 1.7 Playwright `transactions.e2e.ts` headless and watch

## 2. Richer data kept

- [x] 2.1 API: migration 0005 adds transaction columns (datetime, authorized_datetime, payment_channel, logo_url, website, merchant_entity_id, category_confidence, original_description, location, payment_meta, counterparties) and bank_link columns (logo, primary_color, url, branding_checked_at, sync_version)
- [x] 2.2 API: `to_transaction_record` maps the new fields; sync asks Plaid for the original description
- [x] 2.3 API: the upsert writes the new fields, in batches of 1,000 (Postgres caps a statement at 65,535 parameters); empty JSON is SQL NULL
- [x] 2.4 API: a link below `SYNC_VERSION` re-pulls from no cursor, then records the version
- [x] 2.5 API: a link with no branding fetches the bank's logo and colour once; a Plaid failure leaves the sync green
- [x] 2.6 API: rows carry `logo_url`, `payment_channel` and `bank {id, name, logo_url, primary_color}`; `/ledger` bank links carry `logo_url` and `primary_color`; `GET /api/bank-links/{id}/logo` serves the PNG
- [x] 2.7 Live: prod-copy migrated and re-pulled (7 of 7 banks on version 1, 6 with a logo, 4,111 rows with a channel)

## 3. Look: columns and colour

- [x] 3.1 Web: dates always carry the year (Nov 30, 2026), as William asked; Recent on Home keeps the short day
- [x] 3.2 Web: `lib/categories.ts` colour, icon and label per primary; unknown is neutral; Home's Spending ring uses the same colours
- [x] 3.3 Web: Category column with a coloured badge; Pending tag in amber
- [x] 3.4 Web: merchant logo or initial; description truncates with the full text on hover
- [x] 3.5 Web: Account column with the bank's logo or brand-colour initial
- [x] 3.6 API: `balance_after` for settled rows on depository and credit accounts
- [x] 3.7 Web: Balance after column

## 4. Filters

- [x] 4.1 API: filters for accounts, categories, direction, pending, from/to dates, hiding own transfers
- [x] 4.2 API: `GET /api/transactions/facets` lists categories present with counts
- [x] 4.3 Web: filter bar (popovers with checkboxes, date presets), chips to clear, all in the address
- [x] 4.4 Web: the count and the empty state speak for the filters

## 5. Side sheet

- [x] 5.1 API: `GET /api/transactions/{id}` with everything kept, balance before and after; 404 for another user's
- [x] 5.2 Web: clicking a row opens the sheet; `?t=<id>` in the address; Escape and Back close it
- [x] 5.3 Web: sheet sections: amount and status, merchant, dates and time, category with confidence, account and bank, balance before → after, channel and location, payment details, original description

## 6. Own transfers matched

- [x] 6.1 API: the counterpart, paired one to one (opposite amount, another own account, within 3 days, nearest first; settled only). Nearest-date alone gave 122 other sides to two rows on prod-copy; William chose pairing 12-04. Prod-copy: 692 rows paired, none twice
- [x] 6.2 Web: "To SoFi Savings ••8238" / "From …" under the description and in the sheet, with a link to open the other side

## 7. Prove it

- [x] 7.1 Playwright: filters, sheet, look (year, category badge, pending, balance after), transfers; headless 28 passed / 4 skipped, watch 15 passed / 1 skipped (12-04); see browser-findings.md
- [x] 7.2 `EXPLAIN ANALYZE` on prod-copy (12-04): page 11 ms, count 2 ms, transfer candidates 12 ms; all full scans of 4,111 rows, linear in history
