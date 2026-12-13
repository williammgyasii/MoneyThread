# weekly-view: tasks

## 1. Pick a week in a tagged month (API + week tags)

- [x] 1.1 Engine `weeks_of(month)`: Monday–Sunday spans clipped to the month (Dec 2026 → 1–6, 7–13, 14–20, 21–27, 28–31)
- [x] 1.2 Engine `week_span(start)`: a clipped week from its first day; a start that isn't a week's first day is refused
- [x] 1.3 `GET /api/transactions?week=2026-12-07` keeps only Dec 7–13; a week outside the one month asked → 422
- [x] 1.4 Frontend `weeksOf` and labels; `week` kept in the address only with one month tagged and a matching start
- [x] 1.5 Frontend week tags under the month tags; picking one filters, picking again clears; changing months clears it

## 2. Week headers in the table

- [x] 2.1 `GET /api/transactions/weeks?month=…&<filters>`: per week, money in, money out and count, under every filter
- [x] 2.2 Exactly one month is required → 422 otherwise
- [x] 2.3 Frontend header rows before each week's first row, with its in and out; only sorted by date, one month, no search

## 3. A bar per week on the category sheet

- [x] 3.1 Category summary adds `weeks` (total and count per week) when exactly one month is asked; empty otherwise
- [x] 3.2 Frontend chart draws the weeks when one month is tagged, labelled Dec 1–6 …

## 4. Proven

- [x] 4.1 Playwright `weekly-view.e2e.ts` on the local stack (prod-copy): tags, headers add up, a week filters, sheet bars
- [x] 4.2 `prod-plan.md` (no migration, no config)
