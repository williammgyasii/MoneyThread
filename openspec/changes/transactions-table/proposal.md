## Why

**Story.** As William, I want every transaction in one table I can sort, search, filter and open, with who it
was, what kind it was and what it did to the balance, so that I can see where my money moves without opening
four bank apps.

The old page was a plain list of the newest 200 from `/ledger`: no sorting, no search, no detail, and the
4,109 rows on prod were mostly out of reach.

**Cast**

- **Uber, $5.40, yesterday, pending.** Shows amber "Pending", no balance after yet (the bank hasn't counted it).
- **"Payment Share Draft Check Received 27,975.22 INS SETTLEMENT".** A long bank description: the row shows
  the merchant or a trimmed name, the full text on hover and in the sheet.
- **$500 from SoFi Checking to SoFi Savings.** Two rows. Each says where the money went or came from
  ("To SoFi Savings ••8238"), and neither counts as spending.
- **Starbucks on Dec 2, 2025, sorted by amount.** The date reads "Dec 2, 2025" because it isn't this year.
- **Search "uber", filter "Transportation" and "Last 90 days".** The address keeps all three; a reload shows the same.
- **A bank with no logo.** Its account shows a coloured initial instead.

**Rules**

- The server sorts, searches, filters and pages; the browser never holds all rows.
- The view (sort, search, filters, the open transaction) lives in the address.
- Balance after is worked back from the account's current balance through settled transactions only; pending
  rows have none.
- Category colours and icons are one table in the web (`lib/categories.ts`), keyed by Plaid's primary category,
  with a neutral fallback for one we don't know.
- Own transfers are matched on read (same amount, opposite sign, another of my accounts, within 3 days);
  nothing is stored that could drift.

**Questions:** none open. Decided while building (William can overrule each): see design.md, "Decisions".

## What Changes

- `GET /api/transactions`: paged by cursor, sorted, searched, filtered; each row carries its bank, category,
  logo, balance after and transfer counterpart. `GET /api/transactions/{id}` for the sheet.
- `/api/ledger` no longer carries transactions (**BREAKING** for any old client; web and API ship together).
- Sync keeps more of what Plaid sends: time, channel, logo, website, location, payment details, counterparties,
  category confidence. Bank links keep the bank's logo and brand colour.
- The Transactions page: a TanStack table with infinite scroll, header sorting, debounced search, filters,
  coloured categories, bank logos, pending tags, balance after, and a side sheet per transaction.
- Home's Recent card asks for its own five.

## Capabilities

### New Capabilities

- `transactions-page`: listing, sorting, searching, filtering and opening transactions, in the API and the page.

### Modified Capabilities

None (no specs existed before this change).

## Impact

- API: `transactions`, `banks` (sync, institution metadata), `accounts` (ledger) areas; migration 0005.
- Web: `features/transactions`, `features/home` (Recent card), `lib/categories.ts`, new shadcn pieces
  (sheet, popover, checkbox, tooltip, avatar).
- Prod: migration, then a one-time re-sync and bank-metadata backfill (see prod-plan.md).
