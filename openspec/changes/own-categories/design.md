# Design: own-categories

## The tree

```
Root: William files TapTap Send as Family support once; past and future rows follow; a sync changes none of it
├── 1. The table says when                       time · New for 24 h
├── 2. The table shows what he chooses           Columns button · day you paid
├── 3. Categories exist, filed by type           tables · starter list · every row resolved
├── 4. One click fixes a row                      cell picker · hand pick survives sync
├── 5. He shapes the list                         Categories panel: add, rename, move, archive
├── 6. Rules file rows for him                    rule from the picker · rules list · replay
├── 7. A short list, two layers                   17 categories under 3 types · no groups
├── 8. Categories shows what he spent             totals by month · month tags · amount opens its rows
├── 9. Transactions' dates are month tags          month= on the list and the menus · shadcn menus
├── 10. Home counts his categories                same totals as Categories, this month
├── 11. A category opens its own sheet            ?open= · small table of its settled rows
├── 12. The sheet's dashboard                     summary API · figures, month bars, merchants, vs last month
└── 13. Rules live on Transactions                Rules sheet · out of Edit categories
```

## Data

```
categories        id, user_id, type ('income' | 'expense' | 'transfer'), name, color, icon,
                  position (within its type), archived_at; name unique per reader, across types
plaid_category_map  user_id, plaid_code (v1 or v2 detailed, or a primary for its catch-all), category_id
category_rules    id, user_id, field ('description' | 'merchant'), match ('contains' | 'is'), value,
                  category_id, position
transactions      + category_id (FK categories, not null after the backfill)
                  + category_set_by ('plaid' | 'rule' | 'you')
                  + rule_clash (uuid[]: every rule that matched, when more than one did; else null)
                  (category, category_detailed stay: Plaid's own words, never edited)
```

Why the pick is stored on the row rather than worked out on every read: the table, the filters, and later the
budget all filter and sum by category; a stored `category_id` with an index is one join. The cost is keeping it right,
which is the next section.

### The starter list (17, decision 7)

`categories/starter.py`, seeded per reader the first time anything reads or writes his categories (`ensure_starter`).
Two layers: type, then category. A row tries its detailed Plaid code, then its primary, so a category claims whole
primaries plus detailed exceptions; `OTHER` is the fallback. `tests/categories/test_starter.py` checks every v1 and v2
code lands in exactly one, and holds the code → category table.

| Type | Categories |
|---|---|
| Income | Paycheck, Other income |
| Expenses | Rent and utilities, Groceries, Eating out, Transport, Shopping, Bills and subscriptions, Health, Entertainment, Travel, Family and gifts, Fees, Debt payments, Other |
| Transfers | Between my accounts (`OWN_TRANSFERS`, crypto), Credit card payments |

## Every writer of a row's category (`find-every-writer`)

As built (12-05): one creator and four writers, and every writer except the hand pick goes through `refile`.
Re-checked after the short list (groups 7–10): none of them changed, and the totals and Home only read.

| Path | Writes | Obeys "hand pick wins"? |
|---|---|---|
| Sync (`banks/syncing.py`): `upsert`, then `refile` in its own transaction | new rows get `category_id`; `upsert` never writes it | Yes: `refile` skips `set_by = 'you'`. Test 4.3 |
| Hand pick (`PATCH /api/transactions/{id}`, `categories/picking.py`) | `category_id`, `set_by = 'you'`; `null` hands back and refiles | The writer itself. Tests 4.1, 4.2 |
| Rule create, edit, reorder, delete (`categories/ruling.py`) | `refile` in the same transaction | Yes, skips `'you'`. Test 6.4 |
| Filing script (`scripts/file_categories.py`) | `refile` for every user | Yes, same path |
| Category delete (`DELETE /api/categories/{id}`) | would `SET NULL` rows, so it is refused while any row, rule or Plaid code uses it | n/a |
| Archive a category | none: rows keep it | n/a |
| Categories page, Home's card (`totals_by_category`) | none: read only | n/a |

The categories themselves: two creators, `add_starter` (the 17, on conflict by name) and `add_category` (last in its
type); two writers, `change_category` (name, colour, icon, type) and `put_category_at` (position within its type);
one remover, `delete_category`, refused while anything uses it. A type change puts the category last in its new type.

`refile` takes a per-reader advisory lock (`pg_advisory_xact_lock`) and runs after the sync's own transaction, so a
webhook's sync and a Refresh never file the same reader at once, and two banks syncing never deadlock.

The row's own Plaid codes stay in `category` / `category_detailed` and are sent as `plaid_category` /
`plaid_category_detailed`; `category` in the row's JSON is now his category.

Readers that stay on Plaid's words in this change: cash flow and calendar (`OWN_TRANSFERS`), recurring. They move to
his categories in the calculations change. Home's spending card moved now (decision 6, revised): see Totals.

## Filing: one Engine, one caller

`categories/filing.py` (pure): `file_row(row, rules, plaid_map, fallback=…) -> Filing(category_id, set_by, rule_clash)`.
Only `refile` calls it, and the sync, the rules, a handed-back pick and the script all call `refile`, so the order
(you, rule, Plaid's detailed code, its primary's catch-all, Other) lives in one place.

A rule's preview runs the real change and `refile` inside a savepoint and rolls it back, so the count it shows is
the count the save moves.

## Totals: one query, two pages (decisions 8 and 10)

`transactions_store.totals_by_category(connection, user_id, months)`: settled rows joined to his category, summed and
counted per category, biggest first by size. `months` are first days; `_in_months` turns them into
`date >= m and date < next m`, OR-ed, and the list, its menus' counts and the totals all use it (none: every month).

- `GET /api/categories/totals?month=2026-12&month=2026-11` (`categories/totals.py`) answers per type a signed total
  and `{id, total, count}` per category. Transfers are listed but the page keeps them out of spending and income.
- `GET /api/spending` (`home/spending.py`) reads the same query for this month's expense categories, top five plus
  the rest under no category. So Home and Categories always agree, and **refunds now net** (December's test data:
  -$32 out, +$7 refund, so the card says $25, where it said $32 on Plaid's money out). Cash flow still shows money out.
- `month=` replaced `from`/`to` on `/api/transactions` (nothing else sent them), and `/api/transactions/facets` takes it too.
- An amount links to `/transactions?category=<id>&pending=false&month=…`: settled only, as the totals are, so the rows
  shown add up to the amount.

Query cost (12-05): `EXPLAIN (ANALYZE, BUFFERS)` of the two-month totals on prod-copy (a copy of prod, 133 rows):
0.4 ms, one round trip, index scans on `pk_categories` and `pk_accounts`, a seq scan only on the 7-row
`bank_links`. Nothing to fix at this size; the date filter has no index, which matters at tens of thousands of rows.

## A category's sheet (decisions 11 and 12)

**The sheet (group 11), Web.** A category on the Categories page is a button; it sets `?open=<id>`, so a reload keeps
the sheet open and Escape drops it. `CategorySheet` (on `components/ui/sheet`) shows the name, the tagged months, and
`CategoryRows`: a small shadcn table (Date, Name, Amount) of
`useGetTransactionsInfiniteQuery({ categories: [id], months, pending: false })`, every row, the next page loading at
its end (`LoadMore`), then "See all in Transactions". No new API for the rows. (Built first in place with an
Accordion; William moved it to the sheet the same morning, and the Accordion was removed.)

**The dashboard (group 12).**

| Layer | Name | Job |
|---|---|---|
| Route | `GET /api/categories/{category_id}/summary?month=…&today=…` | 404 when the category isn't his; 422 for a bad month |
| Area (`categories/summary.py`) | `load_summary(database, user, category_id, months, today)` | one `database.run`: the category check, then two reads |
| Policy (pure, same file) | `summary_window`, `months_to_read`, `summarize` | which 6 bars; read the tagged months plus the bars once; add up only the tagged ones |
| Store (`transactions_store`) | `category_by_month`, `top_merchants(keep=5)` | settled rows only, `_in_months`, merchants grouped by `SHOWN_NAME` |

The total, count and average come from the same by-month read as the bars, so the sheet and the page agree. The
change sends both months' amounts; the web words it (`describeChange`: "Up $20.00 on Nov", "Nothing in Nov",
never a percentage). `months_back` and `reader_today` moved to `platform/months.py` so Categories doesn't reach into
Home. The month bars are their own lazy Recharts module (`features/categories/charts.tsx`); the tooltip look is shared
in `lib/chartStyle.ts`.

Query cost (prod-copy, 12-05, the reader with the most rows and their biggest category, every month): by month
0.12 ms, merchants 0.14 ms, both on `ix_transactions_category_id`.

**Rules (group 13), Web only.** `RulesSheet` on Transactions (a **Rules** button next to Columns) holds `RulesList`;
`CategoriesEditor` drops it. `importRules`: transactions → `categories/RulesList` is a new cross-feature entry.

## Web

- The picker is one component, `CategoryPicker`: a flat, rounded panel with no shadow, on the page's own surface
  colour with a hairline border. Search at the top, then types → categories with colour dots; "Let my rules decide"
  when he picked it, "Edit categories…" at the foot. Used by the cell and the sheet.
- The Categories page is the totals: `MonthTags` (shared, `components/MonthTags.tsx`: All plus the last six months;
  several add up; this month when the address names none, `month=all` for All), then a table per type. "Edit
  categories" opens `CategoriesPanel`, which holds `CategoriesEditor` and the Rules list; the picker opens the same panel.
- Transactions: `MonthTags` above the menus, in the address as `month=`; Account, Category and Type are shadcn's
  `DropdownMenu` (the base-ui build): checkbox items stay open on a tick, Type's choices are radio items.
- After a pick, `RuleOffer` offers "Always file rows like this here?" with the rule filled in from the row: the
  merchant "is" its name when the bank gave one, else the description "contains" it.
- Columns: TanStack's column visibility, saved in `localStorage`. Phones keep today's fixed three.
- New: `first_seen_at` within 24 h of now. `useLastVisit`, `newSince.ts` and the visits endpoint go (no second path).

## Sources

- Plaid, [/transactions/sync response](https://plaid.com/docs/api/products/transactions/): `datetime` and
  `authorized_datetime` only for some banks, may be `00:00:00`; `personal_finance_category.version`.
- Plaid, [PFC migration guide](https://plaid.com/docs/transactions/pfc-migration/): v2 since Dec 2025; we're on v1.
- Monarch, [Default Categories](https://help.monarch.com/hc/en-us/articles/360048883851-Default-Categories):
  type → group → category, transfers left out of budgets.
- Base UI, [Menu](https://base-ui.com/react/components/menu) (read 12-05): "Close on click"; a checkbox item stays
  open unless `closeOnClick`, which is why ticking several accounts doesn't close the menu.
