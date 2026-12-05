## Context

Group 1 shipped the table on what we already stored. William asked (2026-12-04) for the rest in one pass:
filters, the side sheet, richer Plaid data, own-transfer matching, plus: more columns, a shorter description,
bank logos or colours, coloured categories, pending in its own colour, years on dates, and the balance before
and after each transaction. He likes the detail of Origin UI (now coss ui, coss.com/ui, on Base UI like us).

## The tree

```
Story: every transaction, sortable, searchable, filterable, openable
├── 1 Table: sort, search, infinite scroll, view in the address            (done)
├── 2 Richer data: what Plaid sends is kept; banks keep logo and colour
│   ├── migration 0005: transaction and bank_link columns
│   ├── to_transaction_record maps the new fields
│   ├── the upsert writes them
│   ├── sync re-pulls history once when a link's sync_version is behind
│   └── sync fetches a bank's logo and colour once, when the link has none
├── 3 Look: columns and colour
│   ├── dates carry the year unless it's this one
│   ├── category badge: colour and icon per primary category (lib/categories.ts)
│   ├── pending tag (amber); merchant logo, else an initial
│   ├── account cell: bank logo or brand-colour initial, name ••mask
│   ├── description truncates, full text on hover
│   └── Balance after (depository and credit accounts, settled rows)
├── 4 Filters: accounts, categories, money in/out, pending, dates, hide own transfers; in the address
├── 5 Side sheet: click a row → everything we know; ?t=<id> in the address; GET /api/transactions/{id}
└── 6 Own transfers: each side says where the money went or came from
```

## Seams

| Layer | API | Web |
|---|---|---|
| Entry | `transactions/routes.py`: `GET /api/transactions` (+ filter params), `GET /api/transactions/facets`, `GET /api/transactions/{id}` | `TransactionsPage`, `TransactionSheet`, `TransactionFilters` |
| Use case | `transactions/listing.py`: `load_transactions_page`, `load_transaction`, `load_facets` | `useTransactionsView` (address ↔ view) |
| Policy | `transactions/transfers.py` (own-transfer categories, the 3-day window); `banks/syncing.py` (`to_transaction_record`, `SYNC_VERSION`) | `lib/categories.ts` (colour, icon, label per category); `lib/dates.ts` (`formatDay` with year) |
| Resource | `transactions_store` (one query per page: rows, balance after, counterpart); `banks/plaid_client.get_institution` | `features/transactions/api.ts` |

Bank branding travels on `/ledger`'s bank links (a handful of rows), not on each transaction row: a row names its
`bank_link_id` and the page looks the branding up in the ledger the shell already loaded.

## Decisions (made while building; William may overrule)

1. **Balance after** = the account's current balance minus every settled transaction after this one, in
   chronological order (date, then time, then id). Plaid's `current` balance leaves pending out, so pending rows
   get none. Only depository and credit accounts: investment and loan balances move without transactions
   (markets, interest), so working back would mislead. Within one day the bank's order isn't known; rows that
   day are ordered by time when Plaid gives one, else by id.
2. **Re-pull once by version.** `bank_links.sync_version`; when below `SYNC_VERSION` the next sync starts from no
   cursor, so every transaction comes back as `added` and the upsert fills the new columns. No script, no manual
   prod step: prod fills itself on its next scheduled sync after deploy.
3. **Bank logo and colour** from `/institutions/get_by_id` with `include_optional_metadata`, fetched once per
   link (`branding_checked_at`), stored on `bank_links`. Plaid notes it doesn't own the logos; for a personal
   app that's fine. No logo → an initial on the brand colour, or a neutral one.
4. **Merchant logos** load from Plaid's CDN (`logo_url`), so the browser asks Plaid's CDN for each logo.
   Plaid already knows the merchant; noted, not hidden.
5. **Categories** are Plaid's PFC v1 primaries (what prod has: 17 seen). Colour and icon live in one web table;
   an unknown primary gets the neutral style and its words, so a v2 name still reads.
6. **Own transfers matched on read**: a row whose detailed category is an own transfer is paired with the
   nearest-dated row on another of the user's accounts with the opposite amount, within 3 days. Nothing stored,
   so nothing drifts. Two equal transfers in one week may both point at the same other side; acceptable for a
   label.
7. **Components**: shadcn's base-nova registry (what we use) for sheet, popover, checkbox, tooltip, avatar;
   the coss ui look (dot badges, logo avatars, dense label/value rows) through our own tokens. One design system.
8. **OpenSpec 1.12** (the Homebrew install Deliver Early also uses), not 2.3: 2.x changes where skills live, and
   upgrading the shared CLI is William's call.

## Every writer (find-every-writer)

- Transactions are created and updated in one place: `banks/sync_store._upsert_transactions`, fed by
  `banks/syncing.to_transaction_record`. Both gain the new fields. No other insert exists (src, scripts,
  migrations searched).
- Bank links are created in `bank_links_store.add` (linking) and updated in `sync_store` (cursor, synced time).
  Branding and sync_version are written by the sync only.

## Risks

- A re-pull costs one full `/transactions/sync` walk per bank (prod: 4,109 rows, a few pages). Plaid bills
  Transactions per Item per month, not per call.
- The balance-after window runs over the user's settled rows per page request (4k rows: milliseconds).
  `EXPLAIN ANALYZE` on prod-copy before release.
