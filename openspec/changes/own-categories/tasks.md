# Tasks: own-categories

Each group ends with something William can try on localhost (prod-copy), proven by `apps/web/e2e/own-categories.e2e.ts`.

## 1. The table says when

- [x] 1.1 API: WHEN the bank gave `authorized_datetime` THEN the row's `time` is it; else `datetime`; else none
- [x] 1.2 API: WHEN the time is `00:00:00` UTC THEN none (`transactions/times.py`, computed where the row's JSON is built)
- [x] 1.3 Web: WHEN a row has a time THEN the date cell reads "Dec 5 · 9:12 AM" in the reader's zone; else "Dec 5"
- [x] 1.4 Web: WHEN `first_seen_at` is under 24 h ago THEN New; at 24 h or no `first_seen_at` THEN not
- [x] 1.5 Remove "new since last visit": `useLastVisit`, `newSince.ts`, `visits.py`, `/api/transactions/seen` and their
      tests. The `users.transactions_seen_at` column stays until the contract step (prod-plan.md)
- [x] 1.6 Playwright: a row stored now shows New and its time; an old row shows neither

## 2. The table shows what he chooses

- [x] 2.1 Web: a **Columns** button lists every column; WHEN one is turned off THEN it's hidden and stays hidden on reload
- [x] 2.2 Web: a "Paid on" column (`authorized_date`), off by default, beside the posted date
- [x] 2.3 Web: on a phone the button is gone and the three phone columns stay
- [x] 2.4 Playwright: turn Account off, reload, still off

## 3. Categories exist, filed by type

- [x] 3.1 Engine: the starter list from Plaid's CSV: 18 groups split as in design.md, each v2 code a category, each v1
      code mapped to its v2 pair, each primary a catch-all
- [x] 3.2 Engine: `resolve` order: hand pick, rule, Plaid code, primary's catch-all, Other
- [x] 3.3 Migration 0008: the four tables, `transactions.category_id`, `category_set_by` and `rule_clash`;
      `scripts/file_categories.py` seeds each user and files every row (dry run first, then `--apply`). `category_id`
      stays nullable: `ON DELETE SET NULL`, and a row stored before its first refile has none for a moment
- [x] 3.4 Sync: a new or changed row gets `category_id` through `resolve`
- [x] 3.5 API: `GET /api/categories` (types → groups → categories); rows carry `category {id, name, group, type, color, icon}`
- [x] 3.6 API: the Category filter and "hide own transfers" work on his categories (hide = Transfer type)
- [x] 3.7 Web: badge, sheet and filter show his categories; the filter lists types → groups
- [x] 3.8 Playwright: Google One shows "Other services" from the starter list; filter by Expenses → Services → Other services

## 4. One click fixes a row

- [x] 4.1 API: `PATCH /api/transactions/{id}` `{category_id}` → `set_by = 'you'`; another user's row or category → 404
- [x] 4.2 API: `{category_id: null}` hands the row back (`resolve` again)
- [x] 4.3 Sync: WHEN `set_by = 'you'` and Plaid re-sends the row THEN `category_id` stays
- [x] 4.4 Web: `CategoryPicker`, flat and rounded, no shadow, search, keyboard (arrows, Enter, Esc)
- [x] 4.5 Web: click the cell → picker in place → pick → the row changes at once; on failure it goes back and says so
- [x] 4.6 Web: the Category filter menu gets the same look
- [x] 4.7 Playwright: pick TV and movies on Google One, Refresh, still TV and movies (the starter list has no
      Subscriptions); "Let my rules decide" puts it back

## 5. He shapes the list

- [x] 5.1 API: create, rename, move, reorder and archive a category and a group; a name is unique in its group
- [x] 5.2 API: archiving keeps rows where they are; the picker no longer offers it
- [x] 5.3 Web: the Categories panel, opened from "Edit categories…" at the foot of the picker, and a Categories page in the side menu
- [x] 5.4 Playwright: add Income → Work → Second job; pick it on a row; archive it; the row keeps it
- [x] 5.5 API + Web (added in the build): delete a category nothing files into (no row, rule or Plaid code) and an
      empty group; anything else is 409 and stays archivable. Lets the suite leave prod-copy as it found it

## 6. Rules file rows for him

- [x] 6.1 Engine: a rule matches description or merchant, "contains" or "is", case ignored
- [x] 6.2 Engine: the first match in the list wins; WHEN more than one matches THEN the row is flagged with every match
- [x] 6.3 API: create, edit, reorder, delete; the answer first says how many rows will move
- [x] 6.3a API + Web: a flagged row shows "2 rules match"; the Rules list marks each rule in a clash
- [x] 6.4 Replay: a saved rule moves every row not picked by hand; deleting it hands them back to Plaid
- [x] 6.5 Sync: a new TapTap Send row arrives filed by the rule
- [x] 6.6 Web: after a pick, "Always file rows like this here?" pre-fills a rule; a Rules list in the panel
- [x] 6.7 Playwright: the root acceptance (proposal.md), with the four TapTap Send names

## 7. A short list, two layers (decision 7; reworks groups 3 and 5)

Nothing has shipped, so prod only ever gets the short list. Dev and prod-copy are re-filed.

- [x] 7.1 Engine: the short starter (17 under 3 types); every Plaid v1 and v2 code, detailed and primary, points to one
      of them; Other catches the rest. Tests: each code lands where the table in design.md says
- [x] 7.2 Schema: a category carries its `type`, `color`, `icon`; no groups table (seam question: rewrite 0008 or add 0009)
- [x] 7.3 API: `GET /api/categories` → `{types: [{type, categories: [...]}]}`; a row's `category` is `{id, name, type,
      color, icon}`; create, rename, reorder, archive, delete without groups; names unique per reader, across types (so "Other" is one category)
- [x] 7.4 Web: picker, filter, editor and badges without groups
- [x] 7.5 Data: dev and prod-copy re-filed onto the short list; prod-plan updated
- [x] 7.6 Playwright (desktop, this group only): Google One in Bills and subscriptions; TapTap Send in Family and gifts

## 8. Categories shows what he spent, by month (decision 8)

- [x] 8.1 API: `GET /api/categories/totals?month=2026-12&month=2026-11` → per type a total, per category `{id, total, count}`;
      settled money by posted date, as Home counts it; Transfers listed but out of the totals; no months = All
- [x] 8.2 Web: `MonthTags` (last 6 months + All; several add up), shared with Transactions
- [x] 8.3 Web: the Categories page is the totals table, biggest first; an amount links to Transactions with
      that category's settled rows and those months; "Edit categories" opens the editor and the Rules list
- [x] 8.4 Playwright (desktop): Dec + Nov tagged → Transport's amount → Transactions shows only Transport rows in
      those months, and their sum is the amount

## 9. Transactions' Dates are month tags (decision 9)

- [x] 9.1 API: `month=` (repeated) on `/api/transactions` and its facets, replacing `from`/`to`
- [x] 9.2 Web: Dates is `MonthTags`; the address keeps the months; "Clear filters" clears them
- [x] 9.3 Web: Account, Category and Type use shadcn's Dropdown Menu (`components/ui/dropdown-menu`, the base-ui build)
- [x] 9.4 Playwright (desktop): tag November → only November rows; reload keeps it

## 10. Home counts his categories (decision 6, revised)

- [x] 10.1 API: Home's spending card sums by his category (Transfers out), the same query as 8.1 for this month
- [x] 10.2 Web: the card shows his category names and colours; a test that Home and Categories show the same total

## 11. A category opens its own sheet (decision 11, revised)

Web only: the rows come from today's `/api/transactions`.

- [x] 11.1 Web: a category on the Categories page is a button; `?open=<id>` opens `CategorySheet`, a reload keeps it,
      Escape drops it
- [x] 11.2 Web: `CategoryRows`: a small table of its settled rows in the tagged months, newest first, all of them (the
      next page loading at its end), then "See all in Transactions"; loading, empty and failed states
- [x] 11.3 Playwright (desktop): Dec tagged → Transport's sheet → its table adds up to the page's amount; reload keeps it

## 12. The sheet's dashboard (decision 11)

- [x] 12.1 Policy: `summary_window` (6 bars ending at the latest tagged month; All → this month), `months_to_read`,
      `summarize` (only tagged months add up; average per row; a quiet month is $0)
- [x] 12.2 Store: `category_by_month` and `top_merchants` (settled, his rows only, top 5)
- [x] 12.3 API: `GET /api/categories/{id}/summary?month=…&today=…`; 404 for another reader's category; 422 for a bad month
- [x] 12.4 Web: figures (spent, rows, average, vs last month), `CategoryMonthsChart`, top merchants
- [x] 12.5 Playwright (desktop): the sheet's Spent and Rows equal the page's; the tagged month's bar is drawn

## 13. Rules live on Transactions (decision 12)

Web only: the rules API is unchanged.

- [x] 13.1 Web: `RulesSheet` with `RulesList` behind a Rules button on Transactions; out of `CategoriesEditor`
- [x] 13.2 Playwright (desktop): Rules → Add a rule → saved, the Rules list shows it; Edit categories has no rules list

## 14. An archived category takes no new rows (decision 14, 12-10)

A rule or Plaid code pointing at an archived category is passed over for the next match (next rule, Plaid's broader
code, then Other); a row already in it stays. Other can't be archived. No migration.

- [x] 14.1 `file_row(..., archived)`: passes over an archived target unless the row is in it already (6 unit tests)
- [x] 14.2 `refile` hands it the reader's archived ids; covers sync, rule changes, a hand-back and the backfill script
- [x] 14.3 Archiving the category the `OTHER` code points to is 409 (`editing.FallbackCategory`); live-API tests for
      both the hand-back and the 409
- [x] 14.4 Web: the editor says why Other stays ("Other catches rows nothing else fits, so it can’t be archived.")
- [x] 14.5 Playwright (desktop): Archive Other → that message, and Other is still in the list

## How the browser runs while building

Only the group being built, desktop only, failures only:
`npx playwright test e2e/own-categories.e2e.ts --project=desktop -g "Group 8" --reporter=dot`.
Phone cases run only where the phone looks different. The whole suite runs once, before the PR.
